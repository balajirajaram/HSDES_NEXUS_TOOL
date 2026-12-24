"""Partial-attachment bookkeeping shared by the HSDES client, analyzer and report.

A capped or otherwise incomplete attachment download is a bounded read, never a
complete one. The marker emitted into the extracted text carries the retrieved
and reported sizes so the state survives into the combined evidence text, and the
parsed form drives ``partial`` / ``retrieval_complete`` flags downstream.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

PARTIAL_ATTACHMENT = "PARTIAL_ATTACHMENT"
NO_MATCH_IN_RETRIEVED_WINDOW = "NO_MATCH_IN_RETRIEVED_WINDOW"

REASON_FILE_CAP = "transfer capped before end of file"
REASON_MEMBER_CAP = "archive member capped before end of member"
REASON_TEXT_CAP = "text extraction capped before end of file"
REASON_TOTAL_BUDGET = "total ingestion budget reached"

_MARKER_RE = re.compile(
    r"###\s*attachment\s+(?P<name>[^\n\[]*?)\s*"
    r"\[PARTIAL_ATTACHMENT:\s*(?P<reason>[^;\]]*?)"
    r"(?:;\s*bytes_retrieved=(?P<got>\d+))?"
    r"(?:;\s*reported_size=(?P<size>\d+))?\s*\]")


def marker(reason: str, bytes_retrieved: Optional[int] = None,
           reported_size: Optional[int] = None) -> str:
    parts = [f"[{PARTIAL_ATTACHMENT}: {reason}"]
    if bytes_retrieved is not None:
        parts.append(f"bytes_retrieved={int(bytes_retrieved)}")
    if reported_size is not None:
        parts.append(f"reported_size={int(reported_size)}")
    return "; ".join(parts) + "]"


def parse_partial_markers(text: str) -> List[Dict[str, Any]]:
    """Return one record per partial-attachment marker found in extracted text."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for m in _MARKER_RE.finditer(text or ""):
        name = m.group("name").strip()
        key = (name, m.group("reason").strip())
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "attachment": name,
            "partial": True,
            "reason": m.group("reason").strip(),
            "bytes_retrieved": int(m.group("got")) if m.group("got") else None,
            "reported_size": int(m.group("size")) if m.group("size") else None,
        })
    return out


def coverage_for(attachments_total: int, partials: List[Dict[str, Any]],
                 failed: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Summarise attachment coverage for the retrieval record and the report."""
    failed = list(failed or [])
    names = {p.get("attachment") for p in partials}
    complete = max(0, int(attachments_total) - len(names) - len(failed))
    return {
        "partial": bool(partials),
        "retrieval_complete": not partials and not failed,
        "partial_attachments": list(partials),
        "failed_attachments": failed,
        "attachments_total": int(attachments_total),
        "attachments_complete": complete,
        "coverage_limit": (
            "Content beyond the retrieved window was NOT analysed; absence of a "
            "signature is " + NO_MATCH_IN_RETRIEVED_WINDOW + ", not proof the error is absent."
            if partials else ""),
    }
