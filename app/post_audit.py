"""Durable, append-only audit log for HSDES post attempts.

Every production post attempt (allowed, blocked, or reviewer-overridden) is
recorded as one JSON line. Secrets and full tokens are NEVER written here — only
a content hash of the comment and a provenance summary. The audit directory is
configurable via ``NEXUS_AUDIT_DIR`` (default ``audit_outputs``) so tests can
redirect it to a temporary location.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Dict

from .redaction import redact_deep

def _audit_dir() -> Path:
    return Path(os.getenv("NEXUS_AUDIT_DIR", "audit_outputs"))


def audit_file() -> Path:
    return _audit_dir() / "hsd_post_audit.jsonl"


def report_hash(text: str) -> str:
    """Stable content hash of the rendered comment (no secrets)."""
    return "sha256:" + hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def record_post_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Append one durable audit event and return it (with timestamp filled in)."""
    event = dict(event)
    event.setdefault("timestamp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    path = audit_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(redact_deep(event), default=str) + "\n")
    return event
