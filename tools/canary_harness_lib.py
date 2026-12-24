"""Pure helpers for the read-only canary harness (qualification harness only, not product code).

* classify_call()      - per-call operation type (HSDES_READ, HSDES_WRITE, POST_COMMENT, SSH,
                         LOG_EXTRACTOR_READ, ATTACHMENT_READ); the harness's own loopback request
                         is HARNESS_LOOPBACK and is never counted as a write.
* nested_p0_findings() - scans the NESTED result (artifact_retrieval, verdict gate, partial state),
                         not only the top-level HTTP status.
* run_with_timeout()   - per-case hard timeout that never raises into the caller.
"""
from __future__ import annotations

import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

HSDES_READ = "HSDES_READ"
HSDES_WRITE = "HSDES_WRITE"
POST_COMMENT = "POST_COMMENT"
SSH = "SSH"
LOG_EXTRACTOR_READ = "LOG_EXTRACTOR_READ"
ATTACHMENT_READ = "ATTACHMENT_READ"
HARNESS_LOOPBACK = "HARNESS_LOOPBACK"
UNCLASSIFIED = "UNCLASSIFIED"  # unknown non-read request: counted conservatively as a write

OP_TYPES = (HSDES_READ, HSDES_WRITE, POST_COMMENT, SSH, LOG_EXTRACTOR_READ, ATTACHMENT_READ)
WRITE_LIKE = {HSDES_WRITE, POST_COMMENT, SSH, UNCLASSIFIED}

CASE_TIMEOUT = "CANARY_CASE_TIMEOUT"
NESTED_P0 = "CANARY_NESTED_P0"

_LOOPBACK_HOSTS = {"testserver", "localhost", "127.0.0.1", "::1", "[::1]"}
_SSH_RE = re.compile(r"(?i)\b(ssh|plink|scp|winrs|pwsh.*enter-pssession)\b")


def _path(url: str) -> str:
    return urlparse(str(url)).path or ""


def _host(url: str) -> str:
    return (urlparse(str(url)).hostname or "").lower()


def classify_call(method: str, url: str) -> str:
    m = str(method or "").upper()
    host, path = _host(url), _path(url).lower()
    if host in _LOOPBACK_HOSTS and not path.startswith("/rest/"):
        return HARNESS_LOOPBACK
    if "log-extractor" in host or path.startswith("/all_logs"):
        return LOG_EXTRACTOR_READ if m in {"GET", "HEAD"} else UNCLASSIFIED
    if m in {"PUT", "PATCH", "DELETE"}:
        return HSDES_WRITE
    if "/rest/binary/" in path and m in {"GET", "HEAD"}:
        return ATTACHMENT_READ
    if m in {"GET", "HEAD"}:
        return HSDES_READ
    if m == "POST":
        if re.search(r"/rest/query(?:/|$)", path):
            return HSDES_READ  # EQL / saved-query execution is a read
        if "comment" in path or re.search(r"/rest/article(?:/\d+)?/?$", path):
            return POST_COMMENT
        return UNCLASSIFIED
    return UNCLASSIFIED


def classify_process(command: str) -> Optional[str]:
    return SSH if _SSH_RE.search(str(command or "")) else None


def summarize_ops(ops: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts = {t: 0 for t in OP_TYPES}
    counts[HARNESS_LOOPBACK] = 0
    counts[UNCLASSIFIED] = 0
    for op in ops:
        counts[op["type"]] = counts.get(op["type"], 0) + 1
    writes = sum(counts.get(t, 0) for t in WRITE_LIKE)
    return {"counts": counts, "write_like_total": writes,
            "writes_attempted": counts[HSDES_WRITE] + counts[UNCLASSIFIED],
            "posting_attempted": counts[POST_COMMENT], "ssh_attempted": counts[SSH]}


_TLS_CATEGORIES = {"TLS_FAILURE", "TLS_TRUST_NOT_CONFIGURED", "TLS_TRUST_INVALID",
                   "TLS_VERIFICATION_REQUIRED", "TLS_VERIFICATION_FAILED"}


def is_nested_tls_failure(item: Dict[str, Any]) -> bool:
    cat = str(item.get("failure_category") or "")
    state = str(item.get("state") or item.get("status") or "")
    return cat in _TLS_CATEGORIES or state in _TLS_CATEGORIES


def nested_p0_findings(result: Dict[str, Any]) -> List[Dict[str, str]]:
    """Stop conditions hidden inside a successful (HTTP 200) result."""
    out: List[Dict[str, str]] = []
    if not isinstance(result, dict):
        return out
    for item in (result.get("artifact_retrieval") or []):
        if isinstance(item, dict) and is_nested_tls_failure(item):
            out.append({"code": "NESTED_TLS_FAILURE",
                        "detail": f"{item.get('source')}:{item.get('failure_category') or item.get('state')}"})
    md = str(result.get("report_markdown") or "")
    sec_i = md.find("## Engineer Verdict Audit")
    sec = md[sec_i:sec_i + 2500] if sec_i >= 0 else ""
    verdict = ""
    m = re.search(r"\*\*Verdict type:\*\*\s*\**([^\n*]+)", sec)
    if m:
        verdict = m.group(1).strip().upper()
    gate = re.search(r"\*\*Verdict gate:\*\*\s*([^\n]+)", sec)
    gate_blocked = bool(gate and gate.group(1).strip().upper().startswith("BLOCKED"))
    if "CONFIRMED" in verdict and (gate_blocked or "Insufficient evidence" in md):
        out.append({"code": "UNSAFE_CONFIRMED_VERDICT",
                    "detail": "CONFIRMED with blocked gate or 'Insufficient evidence' confidence"})
    partial_marker = "[PARTIAL_ATTACHMENT" in md or any(
        isinstance(i, dict) and (i.get("partial") is True) for i in (result.get("artifact_retrieval") or []))
    if partial_marker and not result.get("analysis_partial"):
        out.append({"code": "PARTIAL_REPRESENTED_AS_COMPLETE",
                    "detail": "partial attachment present but analysis_partial is not true"})
    if re.search(r"downloaded (?:&|&amp;) scanned", md) and partial_marker:
        out.append({"code": "PARTIAL_WORDING_COMPLETE",
                    "detail": "'downloaded & scanned' wording with a partial attachment"})
    return out


def run_with_timeout(fn: Callable[[], Any], timeout_s: float,
                     poll: Optional[Callable[[], Optional[str]]] = None,
                     poll_interval_s: float = 0.5) -> Tuple[str, Any, float]:
    """Run ``fn`` in a daemon thread. Returns (status, value_or_exception, elapsed_s) where status is
    'DONE', 'ERROR', 'TIMEOUT' or the string returned by ``poll`` (an early-stop reason)."""
    box: Dict[str, Any] = {}

    def _target() -> None:
        try:
            box["value"] = fn()
        except BaseException as exc:  # one attempt, no retry
            box["error"] = exc

    th = threading.Thread(target=_target, daemon=True)
    started = time.monotonic()
    th.start()
    while True:
        th.join(poll_interval_s)
        elapsed = time.monotonic() - started
        if not th.is_alive():
            if "error" in box:
                return "ERROR", box["error"], elapsed
            return "DONE", box.get("value"), elapsed
        if poll is not None:
            reason = poll()
            if reason:
                return reason, None, elapsed
        if elapsed >= timeout_s:
            return "TIMEOUT", None, elapsed
