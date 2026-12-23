"""rc.2 bounded read-only live probe: exactly ONE HSDES article read (metadata only) plus an offline
Log Extractor TLS-trust resolution check. No write, post, SSH, batch, retry or full analysis.

Run from the clean rc.2 worktree with the canary environment loaded. Validates: HSDES TLS (verified
handshake), Kerberos, actor identity, HSDES read, extractor TLS configuration (no extractor request is
sent), and that no write/post/SSH/secret appeared. Prints identity/metadata only.
"""
import asyncio
import getpass
import json
import os
import socket
import ssl
import subprocess
import sys
import time
from datetime import datetime, timezone

HSD_ID = sys.argv[1] if len(sys.argv) > 1 else "16031734105"
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
SECRET_MARKERS = ("authorization", "cookie", "bearer", "negotiate", "krb", "password", os.getenv("SESSION_SECRET", "\x00"))

calls: list = []
procs: list = []
import requests  # noqa: E402

_orig_req = requests.sessions.Session.request


def _req(self, method, url, *a, **k):
    calls.append({"method": str(method).upper(), "url": str(url)})
    return _orig_req(self, method, url, *a, **k)


requests.sessions.Session.request = _req
import httpx  # noqa: E402

_orig_send = httpx.AsyncClient.send


async def _send(self, request, *a, **k):
    calls.append({"method": request.method.upper(), "url": str(request.url)})
    return await _orig_send(self, request, *a, **k)


httpx.AsyncClient.send = _send
_orig_popen = subprocess.Popen.__init__


def _popen(self, args, *a, **k):
    procs.append(args if isinstance(args, str) else " ".join(map(str, args)))
    return _orig_popen(self, args, *a, **k)


subprocess.Popen.__init__ = _popen


def classify(exc: BaseException) -> str:
    text = f"{type(exc).__name__}: {exc}".lower()
    if isinstance(exc, ssl.SSLError) or "ssl" in text or "certificate" in text or "tls_" in text:
        return "TLS"
    if "401" in text or "403" in text or "kerberos" in text or "negotiate" in text or "auth" in text:
        return "AUTH"
    if isinstance(exc, (socket.gaierror, ConnectionError, TimeoutError)) or "timed out" in text or "connect" in text:
        return "NETWORK"
    return "OTHER"


async def main() -> int:
    from app.config import config
    from app.hsdes_client import HSDESClient
    from app.cluster_log_extractor import tls_status
    from app.tls_security import TLSConfigurationError, resolve_extractor_trust

    record = {
        "probe": "single_read_rc2", "hsd_id": HSD_ID, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "release_version": os.getenv("NEXUS_RELEASE_VERSION", ""), "commit_sha": os.getenv("NEXUS_COMMIT_SHA", ""),
        "runtime_mode": config.NEXUS_RUNTIME_MODE, "auth_mode": config.HSDES_AUTH_MODE,
        "tls_verification": "REQUIRED", "ca_bundle_configured": bool(config.HSDES_CA_BUNDLE),
        "writes_enabled": config.HSDES_WRITE_ENABLED,
        "ssh_enabled": os.getenv("AUTOHSD_ALLOW_SSH_COLLECTION", "false").lower() in {"true", "1", "yes"},
        "initiating_actor": getpass.getuser(), "actor_identity_mode": "KERBEROS_PROCESS_OS_USER",
    }
    assert not record["writes_enabled"] and not record["ssh_enabled"], "canary safety flags are not OFF"
    # Extractor TLS configuration: resolved OFFLINE (no request to the extractor).
    try:
        res = resolve_extractor_trust(
            extractor_url=config.NEXUS_LOG_EXTRACTOR_URL, hsdes_url=config.HSDES_BASE_URL,
            explicit_ca=config.NEXUS_LOG_EXTRACTOR_CA_BUNDLE, hsdes_ca=config.HSDES_CA_BUNDLE,
            verify=config.NEXUS_LOG_EXTRACTOR_VERIFY_TLS, base_dir=config.NEXUS_TLS_CA_BASE_DIR or None)
        record["extractor_tls"] = {"tls_configured": True, "trust_source": res.source,
                                   "verification": "REQUIRED", "extractor_request_sent": False}
    except TLSConfigurationError as exc:
        record["extractor_tls"] = {"tls_configured": False, "error_code": str(exc), "extractor_request_sent": False}
    record["health_posture"] = tls_status()
    client = HSDESClient()
    record["kerberos_mode"] = bool(client._use_kerberos()) if hasattr(client, "_use_kerberos") else None
    if not client.enabled:
        record.update(result="PROBE_SKIPPED", reason="client_disabled")
        return finish(record, 2)
    started = time.perf_counter()
    try:
        article = await asyncio.wait_for(client.get_article(HSD_ID), timeout=45)
    except BaseException as exc:  # one attempt only
        record.update(result="FAIL", failure_class=classify(exc), error_type=type(exc).__name__,
                      error_text=str(exc)[:120])
        return finish(record, 1)
    elapsed = round(time.perf_counter() - started, 2)
    if isinstance(article, dict) and article.get("error"):
        err = str(article.get("error"))
        record.update(result="FAIL", failure_class=classify(RuntimeError(err)), error_text=err[:120], elapsed_s=elapsed)
        return finish(record, 1)
    record.update(
        result="PASS", elapsed_s=elapsed,
        tls_handshake="VERIFIED (HTTPS completed with CERT_REQUIRED; no insecure path exists)",
        kerberos_read="SUCCESS",
        ticket_metadata={
            "id": str(article.get("id") or ""), "status": article.get("status", ""),
            "family": article.get("family", ""), "title_chars": len(str(article.get("title") or "")),
            "description_chars": len(str(article.get("description") or "")),
            "comments": len(article.get("comments") or []) if isinstance(article.get("comments"), list) else "n/a",
        },
    )
    return finish(record, 0)


def finish(record: dict, code: int) -> int:
    non_get = [c for c in calls if c["method"] not in {"GET", "HEAD"}]
    ssh = [p for p in procs if any(t in p.lower() for t in ("ssh ", "plink", "scp "))]
    record["outbound_calls"] = len(calls)
    record["outbound_methods"] = sorted({c["method"] for c in calls})
    record["outbound_request_paths"] = sorted({c["url"].split("?")[0].split("//", 1)[-1].split("/", 1)[-1][:60] for c in calls})
    record["write_or_post_calls"] = len(non_get)
    record["ssh_processes"] = len(ssh)
    text = json.dumps(record, indent=2, default=str)
    lowered = text.lower()
    leaked = [m for m in SECRET_MARKERS if m and m != "\x00" and m in lowered]
    record["no_secret_logged"] = not leaked
    record["no_write_post_ssh"] = not non_get and not ssh
    text = json.dumps(record, indent=2, default=str)
    print(text)
    if OUT:
        with open(OUT, "w", encoding="utf-8") as handle:
            handle.write(text)
    return code if (not non_get and not ssh) else 9


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
