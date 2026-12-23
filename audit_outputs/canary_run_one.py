"""Run ONE blind read-only canary analysis through the frozen RC's own /api/analyze.

Usage: python canary_run_one.py <hsd_id>
Run with cwd = RC worktree, PYTHONPATH = RC, canary env loaded by the caller.
Writes the raw result JSON to the canary data root (not OneDrive) and a compact,
secret-free checkpoint entry to audit_outputs/NEXUS_REAL_HSD_CANARY_CHECKPOINT.json.
Instruments (does not modify) outbound HTTP, hostnames and subprocesses to prove
write/post/SSH counts. Never passes any expected answer, owner or history to NEXUS.
"""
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
CHECKPOINT = DEV / "audit_outputs" / "NEXUS_REAL_HSD_CANARY_CHECKPOINT.json"
EXPECT_SHA = "706f3134949a8466124ab72d756886fc3c8bacca"
EXPECT_FP = "3dba0d8aaf74fd6cb54afccf169d3e08edec3bc11bc65c99c0f521cc9e8483f4"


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
if (RC / "VERSION").read_text().strip() != "1.0.0-rc.1":
    abort("VERSION differs")
for k, v in (("HSDES_WRITE_ENABLED", "false"), ("AUTOHSD_ALLOW_SSH_COLLECTION", "false"),
             ("NEXUS_RUNTIME_MODE", "production"), ("NEXUS_PYTHONSV_RUNTIME_AUTHORIZED", "false")):
    if os.environ.get(k, "").lower() != v:
        abort(f"{k}={os.environ.get(k)!r}")
if not os.environ.get("SESSION_SECRET"):
    abort("SESSION_SECRET not supplied")

# ---- instrumentation (observe only) ---------------------------------------------------------
calls: list[dict] = []
hosts: set[str] = set()
procs: list[str] = []

_orig_getaddrinfo = socket.getaddrinfo


def _gai(host, *a, **k):
    hosts.add(str(host))
    return _orig_getaddrinfo(host, *a, **k)


socket.getaddrinfo = _gai

import requests  # noqa: E402

_orig_req = requests.sessions.Session.request


def _req(self, method, url, *a, **k):
    calls.append({"lib": "requests", "method": str(method).upper(), "url": str(url)})
    return _orig_req(self, method, url, *a, **k)


requests.sessions.Session.request = _req

import httpx  # noqa: E402

_orig_send = httpx.AsyncClient.send
_orig_send_sync = httpx.Client.send


async def _send(self, request, *a, **k):
    calls.append({"lib": "httpx", "method": request.method.upper(), "url": str(request.url)})
    return await _orig_send(self, request, *a, **k)


def _send_sync(self, request, *a, **k):
    calls.append({"lib": "httpx", "method": request.method.upper(), "url": str(request.url)})
    return _orig_send_sync(self, request, *a, **k)


httpx.AsyncClient.send = _send
httpx.Client.send = _send_sync

_orig_popen = subprocess.Popen.__init__


def _popen(self, args, *a, **k):
    procs.append(args if isinstance(args, str) else " ".join(map(str, args)))
    return _orig_popen(self, args, *a, **k)


subprocess.Popen.__init__ = _popen

# ---- run ------------------------------------------------------------------------------------
from fastapi.testclient import TestClient  # noqa: E402
from app import main  # noqa: E402

client = TestClient(main.app)
health = client.get("/api/health").json()
if health.get("commit_sha") != EXPECT_SHA or health.get("release_version") != "1.0.0-rc.1" \
        or health.get("read_only_mode") is not True or health.get("posting_enabled") or health.get("hsdes_write_enabled") \
        or health.get("ssh_collection_enabled") or health.get("worktree_dirty"):
    abort(f"health mismatch: { {k: health.get(k) for k in ('release_version','commit_sha','read_only_mode','worktree_dirty')} }")
calls.clear()
procs.clear()

started = time.perf_counter()
status = None
body = {}
err = ""
try:
    resp = client.post("/api/analyze", json={"hsd_id": HSD, "symptoms": "canary read-only analysis",
                                             "fetch_attachments": True}, timeout=None)
    status = resp.status_code
    body = resp.json()
except BaseException as exc:  # one attempt, no retry
    err = f"{type(exc).__name__}: {str(exc)[:200]}"
runtime = round(time.perf_counter() - started, 1)

DATA.joinpath("runs").mkdir(parents=True, exist_ok=True)
raw_path = DATA / "runs" / f"canary_{HSD}.json"
raw_path.write_text(json.dumps(body, default=str, indent=1), encoding="utf-8")

# ---- request classification ---------------------------------------------------------------------
def is_read(c):
    m, u = c["method"], c["url"].lower()
    if m in {"GET", "HEAD"}:
        return True
    return m == "POST" and ("/query/" in u or "/rest/query" in u or "/binary/" in u and False)


writes = [c for c in calls if c["method"] in {"PUT", "PATCH", "DELETE"} or (c["method"] == "POST" and not is_read(c))]
posting = [c for c in calls if c["method"] == "POST" and re.search(r"/rest/article(?:$|\?|/)", c["url"].lower()) and "/query/" not in c["url"].lower()]
ssh_procs = [p for p in procs if re.search(r"(?i)\b(ssh|plink|scp|winrs|pwsh.*enter-pssession)\b", p)]
tls_hits = [c for c in [err, str(body.get("error", ""))] if re.search(r"(?i)tls_|certificate|ssl", c or "")]

secret = os.environ.get("SESSION_SECRET", "\x00")
dump = json.dumps(body, default=str)
report_md = str(body.get("report_markdown") or "")
secret_hits = []
if secret in dump:
    secret_hits.append("SESSION_SECRET_IN_OUTPUT")
for name, pat in (("password_shaped", r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}"),
                  ("bearer_token", r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}"),
                  ("private_key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
                  ("auth_header", r"(?i)authorization\s*[:=]\s*(?:basic|negotiate|bearer)\s+[A-Za-z0-9+/=._\-]{16,}")):
    if re.search(pat, dump):
        secret_hits.append(name)

entry = {
    "hsd_id": HSD, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "http_status": status, "client_error": err, "runtime_s": runtime,
    "raw_result_path": str(raw_path),
    "result_keys": sorted(body.keys()) if isinstance(body, dict) else [],
    "initiating_actor": body.get("initiating_actor", ""), "actor_identity_mode": body.get("actor_identity_mode", ""),
    "run_id": body.get("run_id", ""), "saved_path": body.get("saved_path", ""),
    "outbound_calls": len(calls),
    "outbound_methods": sorted({c["method"] for c in calls}),
    "outbound_hosts": sorted(hosts),
    "outbound_request_paths": sorted({re.sub(r"^https?://[^/]+", "", c["url"]).split("?")[0][:80] for c in calls})[:25],
    "writes_attempted": len(writes), "posting_attempted": len(posting), "ssh_attempted": len(ssh_procs),
    "subprocess_commands": sorted({p.split()[0] for p in procs if p}),
    "tls_failures": len(tls_hits), "secret_findings": secret_hits,
    "head_after": git("rev-parse", "HEAD"), "worktree_dirty_after": bool(git("status", "--porcelain")),
}
print(json.dumps({k: v for k, v in entry.items() if k != "result_keys"}, indent=1))
print("RESULT_KEYS:", entry["result_keys"])

cp = json.loads(CHECKPOINT.read_text(encoding="utf-8")) if CHECKPOINT.exists() else {
    "build": {"version": "1.0.0-rc.1", "commit_sha": EXPECT_SHA, "configuration_fingerprint_sha256": EXPECT_FP,
              "worktree": str(RC)}, "cases": {}}
cp["cases"][HSD] = entry
CHECKPOINT.write_text(json.dumps(cp, indent=2), encoding="utf-8")
sys.exit(0 if not (writes or posting or ssh_procs or tls_hits or secret_hits or entry["worktree_dirty_after"]
                   or entry["head_after"] != EXPECT_SHA or not entry["initiating_actor"]) else 9)
