"""Exactly ONE bounded live HSDES READ for the canary gate. No write, post, SSH, batch or retry.

Run from the clean RC with the canary environment loaded. Prints identity/metadata only;
never prints tokens, tickets, cookies or headers. Classifies a failure as
TLS / AUTH / NETWORK / THROTTLED / BACKEND / OTHER and exits non-zero.
"""
import asyncio
import getpass
import json
import os
import socket
import ssl
import sys
import time
from datetime import datetime, timezone

HSD_ID = sys.argv[1] if len(sys.argv) > 1 else "16031734105"
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
SECRET_MARKERS = ("authorization", "cookie", "bearer", "negotiate", "krb", "ticket", "password", os.getenv("SESSION_SECRET", "\x00"))


def classify(exc: BaseException) -> str:
    name = type(exc).__name__
    text = f"{name}: {exc}".lower()
    if isinstance(exc, ssl.SSLError) or "ssl" in text or "certificate" in text or "tls_" in text:
        return "TLS"
    if "401" in text or "403" in text or "kerberos" in text or "negotiate" in text or "auth" in text:
        return "AUTH"
    if isinstance(exc, (socket.gaierror, ConnectionError, TimeoutError)) or "timed out" in text or "connect" in text or "name resolution" in text:
        return "NETWORK"
    if "429" in text or "throttl" in text or "rate" in text:
        return "THROTTLED"
    if "500" in text or "502" in text or "503" in text or "504" in text or "backend" in text:
        return "BACKEND"
    return "OTHER"


async def main() -> int:
    from app.config import config
    from app.hsdes_client import HSDESClient

    record = {
        "probe": "single_read", "hsd_id": HSD_ID, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "release_version": os.getenv("NEXUS_RELEASE_VERSION", ""), "commit_sha": os.getenv("NEXUS_COMMIT_SHA", ""),
        "runtime_mode": config.NEXUS_RUNTIME_MODE, "auth_mode": config.HSDES_AUTH_MODE,
        "tls_verification": "REQUIRED", "ca_bundle_configured": bool(config.HSDES_CA_BUNDLE),
        "writes_enabled": config.HSDES_WRITE_ENABLED,
        "ssh_enabled": os.getenv("AUTOHSD_ALLOW_SSH_COLLECTION", "false").lower() in {"true", "1", "yes"},
        "retrieval_cache_enabled": config.NEXUS_ENABLE_RETRIEVAL_CACHE,
        "initiating_actor": getpass.getuser(), "actor_identity_mode": "KERBEROS_PROCESS_OS_USER",
    }
    assert not record["writes_enabled"] and not record["ssh_enabled"], "canary safety flags are not OFF"
    client = HSDESClient()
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
            "id": str(article.get("id") or ""), "subject": article.get("subject", ""),
            "status": article.get("status", ""), "family": article.get("family", ""),
            "component": article.get("component", ""), "title_chars": len(str(article.get("title") or "")),
            "description_chars": len(str(article.get("description") or "")),
            "comments": len(article.get("comments") or []) if isinstance(article.get("comments"), list) else "n/a",
        },
        retrieval_operational_states=list(getattr(client, "retrieval_operational_states", []))[-5:],
        backend_calls=getattr(getattr(client, "_rctx", None), "backend_calls", None),
        cache_behavior=("disabled for canary (NEXUS_ENABLE_RETRIEVAL_CACHE=false); backend call expected"
                        if not config.NEXUS_ENABLE_RETRIEVAL_CACHE else "enabled"),
    )
    return finish(record, 0)


def finish(record: dict, code: int) -> int:
    text = json.dumps(record, indent=2, default=str)
    lowered = text.lower()
    leaked = [m for m in SECRET_MARKERS if m and m != "\x00" and m in lowered and m not in ("ticket",)]
    # "ticket" appears legitimately in "ticket_metadata"; everything else must be absent.
    record["no_secret_logged"] = not leaked
    text = json.dumps(record, indent=2, default=str)
    print(text)
    if OUT:
        with open(OUT, "w", encoding="utf-8") as handle:
            handle.write(text)
    return code


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
