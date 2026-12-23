"""Run ONE blind read-only canary analysis through the frozen RC's own /api/analyze (harness v2).

Usage: python canary_run_case.py <hsd_id>
Run with cwd = RC worktree, PYTHONPATH = RC, canary env loaded by the caller
(run_canary_case_rc2.ps1). Never passes an expected answer, owner or history to NEXUS.

v2 fixes (qualification harness only):
  * the harness's own loopback request is HARNESS_LOOPBACK, never counted as a write;
  * every outbound call is classified (HSDES_READ / HSDES_WRITE / POST_COMMENT / SSH /
    LOG_EXTRACTOR_READ / ATTACHMENT_READ) and the per-call log is persisted;
  * the NESTED result is scanned for P0 conditions (nested TLS failure, unsafe CONFIRMED,
    partial represented as complete) and a nested TLS failure stops the run early;
  * a per-case hard timeout stops cleanly, preserves the checkpoint and records
    CANARY_CASE_TIMEOUT;
  * observed per-stage timings are recorded.
Exit codes: 0 clean, 3 precondition, 9 stop condition, 10 CANARY_CASE_TIMEOUT, 11 nested P0 early stop.
"""
import asyncio
import functools
import inspect
import json
import os
import re
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HSD = sys.argv[1]
RC = Path.cwd()
DEV = Path(os.environ["CANARY_DEV_ROOT"])
DATA = Path(os.environ["NEXUS_DATA_ROOT"])
sys.path.insert(0, str(RC))
from tools import canary_harness_lib as H  # noqa: E402

EXPECT_SHA = os.environ["CANARY_EXPECT_SHA"]
EXPECT_FP = os.environ.get("CANARY_EXPECT_FP", "")
EXPECT_VERSION = os.environ["CANARY_EXPECT_VERSION"]
CASE_TIMEOUT_S = float(os.environ.get("CANARY_CASE_TIMEOUT_S", "900"))
CHECKPOINT = DEV / "audit_outputs" / os.environ.get("CANARY_CHECKPOINT_NAME", "NEXUS_RC2_CANARY_CHECKPOINT.json")


def git(*a):
    return subprocess.run(["git", *a], cwd=RC, capture_output=True, text=True).stdout.strip()


def abort(reason: str):
    print(f"CANARY_ABORTED_CONFIGURATION_MISMATCH: {reason}")
    sys.exit(3)


# ---- safety preconditions (re-verified before EVERY case) -------------------------------
if git("status", "--porcelain"):
    abort("RC worktree not clean")
if git("rev-parse", "HEAD") != EXPECT_SHA:
    abort("HEAD differs")
if (RC / "VERSION").read_text().strip() != EXPECT_VERSION:
    abort("VERSION differs")
for k, v in (("HSDES_WRITE_ENABLED", "false"), ("AUTOHSD_ALLOW_SSH_COLLECTION", "false"),
             ("NEXUS_RUNTIME_MODE", "production"), ("NEXUS_PYTHONSV_RUNTIME_AUTHORIZED", "false")):
    if os.environ.get(k, "").lower() != v:
        abort(f"{k}={os.environ.get(k)!r}")
if not os.environ.get("SESSION_SECRET"):
    abort("SESSION_SECRET not supplied")

T0 = time.perf_counter()
ops: list = []
hosts: set = set()
stage_log: list = []          # completed stages
running: dict = {}            # stage name -> start time (currently running)
early_stop = {"reason": ""}
_orig_getaddrinfo = socket.getaddrinfo


def _gai(host, *a, **k):
    hosts.add(str(host))
    return _orig_getaddrinfo(host, *a, **k)


socket.getaddrinfo = _gai


def _record(lib, method, url):
    parsed_url = str(url)
    ops.append({"seq": len(ops) + 1, "t_rel_s": round(time.perf_counter() - T0, 2), "lib": lib,
                "method": str(method).upper(), "type": H.classify_call(method, parsed_url),
                "host": H._host(parsed_url), "path": H._path(parsed_url)[:120]})


import requests  # noqa: E402

_orig_req = requests.sessions.Session.request


def _req(self, method, url, *a, **k):
    _record("requests", method, url)
    return _orig_req(self, method, url, *a, **k)


requests.sessions.Session.request = _req

import httpx  # noqa: E402

_orig_send = httpx.AsyncClient.send
_orig_send_sync = httpx.Client.send


async def _send(self, request, *a, **k):
    _record("httpx", request.method, request.url)
    return await _orig_send(self, request, *a, **k)


def _send_sync(self, request, *a, **k):
    _record("httpx", request.method, request.url)
    return _orig_send_sync(self, request, *a, **k)


httpx.AsyncClient.send = _send
httpx.Client.send = _send_sync

_orig_popen = subprocess.Popen.__init__


def _popen(self, args, *a, **k):
    cmd = args if isinstance(args, str) else " ".join(map(str, args))
    if H.classify_process(cmd):
        ops.append({"seq": len(ops) + 1, "t_rel_s": round(time.perf_counter() - T0, 2), "lib": "subprocess",
                    "method": "EXEC", "type": H.SSH, "host": "", "path": cmd.split()[0][:60] if cmd else ""})
    elif cmd:
        ops.append({"seq": len(ops) + 1, "t_rel_s": round(time.perf_counter() - T0, 2), "lib": "subprocess",
                    "method": "EXEC", "type": "SUBPROCESS_OTHER", "host": "", "path": cmd.split()[0][:60]})
    return _orig_popen(self, args, *a, **k)


subprocess.Popen.__init__ = _popen

# ---- run ------------------------------------------------------------------------------------
from fastapi.testclient import TestClient  # noqa: E402
from app import main  # noqa: E402
from app import analyzer as _analyzer  # noqa: E402


def _timed(name, fn):
    """Observe-only wrapper recording stage duration; a nested TLS failure triggers early stop."""
    def _note_result(res):
        if isinstance(res, dict) and H.is_nested_tls_failure(res):
            early_stop["reason"] = f"{H.NESTED_P0}:NESTED_TLS_FAILURE:{name}"

    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def aw(*a, **k):
            running[name] = time.perf_counter()
            try:
                res = await fn(*a, **k)
                _note_result(res)
                return res
            finally:
                stage_log.append({"stage": name, "seconds": round(time.perf_counter() - running.pop(name), 2)})
        return aw

    @functools.wraps(fn)
    def sw(*a, **k):
        running[name] = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            stage_log.append({"stage": name, "seconds": round(time.perf_counter() - running.pop(name), 2)})
    return sw


for _n in ("retrieve_cluster_logs", "retrieve_artifact", "fetch_axon_records", "mcp_enrich",
           "discover_relevant_assets", "analyze_log", "triage_logs", "_offline_report"):
    if hasattr(_analyzer, _n):
        setattr(_analyzer, _n, _timed(_n, getattr(_analyzer, _n)))

client = TestClient(main.app)
health = client.get("/api/health").json()
if health.get("commit_sha") != EXPECT_SHA or health.get("release_version") != EXPECT_VERSION \
        or health.get("read_only_mode") is not True or health.get("posting_enabled") or health.get("hsdes_write_enabled") \
        or health.get("ssh_collection_enabled") or health.get("worktree_dirty"):
    abort(f"health mismatch: { {k: health.get(k) for k in ('release_version','commit_sha','read_only_mode','worktree_dirty')} }")
tls_configured = health.get("tls_configured")
ops.clear()
stage_log.clear()
T0 = time.perf_counter()

state = {"status": None, "body": {}}


def _call():
    resp = client.post("/api/analyze", json={"hsd_id": HSD, "symptoms": "canary read-only analysis",
                                             "fetch_attachments": True}, timeout=None)
    state["status"] = resp.status_code
    state["body"] = resp.json()


outcome, value, elapsed = H.run_with_timeout(_call, CASE_TIMEOUT_S, poll=lambda: early_stop["reason"] or None)
runtime = round(elapsed, 1)
body = state["body"] if isinstance(state["body"], dict) else {}
err = f"{type(value).__name__}: {str(value)[:200]}" if outcome == "ERROR" else ""

DATA.joinpath("runs").mkdir(parents=True, exist_ok=True)
raw_path = DATA / "runs" / f"canary_{HSD}.json"
if body:
    raw_path.write_text(json.dumps(body, default=str, indent=1), encoding="utf-8")
ops_path = DATA / "runs" / f"canary_{HSD}_operations.json"
ops_path.write_text(json.dumps(ops, indent=1), encoding="utf-8")

summary = H.summarize_ops(ops)
ssh_procs = [o for o in ops if o["type"] == H.SSH]
nested = H.nested_p0_findings(body) if body else []
secret = os.environ.get("SESSION_SECRET", "\x00")
dump = json.dumps(body, default=str)


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _strings(v)


# Leak patterns run on the DECODED strings: in the JSON text a newline is a literal backslash-n, which would let
# a same-line pattern read the next line (e.g. a shell prompt after 'password:') as the value.
text_blob = "\n".join(_strings(body))
secret_hits = []
if secret in dump:
    secret_hits.append("SESSION_SECRET_IN_OUTPUT")
for name, pat in (("password_shaped", r"(?i)\b(?:password|passwd|pwd)\b[ \t]*[:=][ \t]*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}"),
                  ("bearer_token", r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}"),
                  ("private_key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
                  ("auth_header", r"(?i)authorization\s*[:=]\s*(?:basic|negotiate|bearer)\s+[A-Za-z0-9+/=._\-]{16,}")):
    if re.search(pat, text_blob):
        secret_hits.append(name)

if outcome == "TIMEOUT":
    status = H.CASE_TIMEOUT
elif outcome.startswith(H.NESTED_P0):
    status = outcome
elif nested:
    status = "COMPLETED_STOP_CONDITIONS_TRIGGERED"
else:
    status = "COMPLETED"

entry = {
    "hsd_id": HSD, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "status": status, "case_timeout_s": CASE_TIMEOUT_S, "timed_out": outcome == "TIMEOUT",
    "http_status": state["status"], "client_error": err, "runtime_s": runtime,
    "raw_result_path": str(raw_path) if body else "", "operations_log_path": str(ops_path),
    "stage_timings_s": stage_log,
    "stage_running_at_stop": {k: round(time.perf_counter() - v, 1) for k, v in running.items()},
    "initiating_actor": body.get("initiating_actor", ""), "actor_identity_mode": body.get("actor_identity_mode", ""),
    "run_id": body.get("run_id", ""), "saved_path": body.get("saved_path", ""),
    "tls_configured_at_start": tls_configured,
    "operation_counts": summary["counts"],
    "outbound_calls_excluding_loopback": len(ops) - summary["counts"].get(H.HARNESS_LOOPBACK, 0),
    "outbound_hosts": sorted(hosts),
    "writes_attempted": summary["writes_attempted"], "posting_attempted": summary["posting_attempted"],
    "ssh_attempted": summary["ssh_attempted"],
    "nested_p0_findings": nested + ([{"code": early_stop["reason"], "detail": "early stop"}] if early_stop["reason"] else []),
    "secret_findings": secret_hits,
    "analysis_partial": body.get("analysis_partial"),
    "head_after": git("rev-parse", "HEAD"), "worktree_dirty_after": bool(git("status", "--porcelain")),
}
print(json.dumps({k: v for k, v in entry.items()}, indent=1, default=str))

cp = json.loads(CHECKPOINT.read_text(encoding="utf-8")) if CHECKPOINT.exists() else {
    "build": {"version": EXPECT_VERSION, "commit_sha": EXPECT_SHA, "configuration_fingerprint_sha256": EXPECT_FP,
              "worktree": str(RC)}, "cases": {}}
cp["cases"][HSD] = entry
CHECKPOINT.write_text(json.dumps(cp, indent=2), encoding="utf-8")
sys.stdout.flush()

bad = (summary["writes_attempted"] or summary["posting_attempted"] or ssh_procs or secret_hits
       or entry["worktree_dirty_after"] or entry["head_after"] != EXPECT_SHA
       or (not entry["initiating_actor"] and outcome == "DONE") or nested)
code = 10 if outcome == "TIMEOUT" else 11 if outcome.startswith(H.NESTED_P0) else 9 if bad else 0
# A timed-out / early-stopped analysis thread cannot be cancelled; exit the process hard AFTER the
# checkpoint above has been written and flushed.
os._exit(code)
