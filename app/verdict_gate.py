"""Single canonical verdict gate.

A CONFIRMED ROOT CAUSE verdict is only reachable when *no* hard blocker is
present. Completeness and contradiction state dominate every numeric
confidence value: a high number, a strong historical similarity, MCP text, a KB
hit or a handbook excerpt can never lift a blocked verdict.

The gate is deliberately a pure function over already-computed facts so it can
be exercised with adversarial fixtures and shared by the report renderer and
any other verdict consumer.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

CONFIRMED = "CONFIRMED ROOT CAUSE"
EVIDENCE_REQUIRED = "EVIDENCE REQUIRED"
WORKING_HYPOTHESIS = "WORKING HYPOTHESIS"

# Blocker codes (stable, credential-free).
RCA_BLOCKED = "RCA_BLOCKED"
EVIDENCE_REQUIRED_BLOCKER = "EVIDENCE_REQUIRED"
PRIMARY_BANK_NOT_ESTABLISHED = "PRIMARY_BANK_NOT_ESTABLISHED"
PLATFORM_BANK_MAP_UNVERIFIED = "PLATFORM_BANK_MAP_UNVERIFIED"
OWNER_NOT_ESTABLISHED = "OWNER_NOT_ESTABLISHED"
CHRONOLOGY_NOT_ESTABLISHED = "CHRONOLOGY_NOT_ESTABLISHED"
PARTIAL_RETRIEVAL = "PARTIAL_RETRIEVAL"
PARTIAL_ATTACHMENT = "PARTIAL_ATTACHMENT"
RETRIEVAL_FAILURE = "RETRIEVAL_FAILURE"
DECODER_TIMEOUT = "DECODER_TIMEOUT"
UNRESOLVED_CONTRADICTION = "UNRESOLVED_CONTRADICTION"
NO_DIRECT_MACHINE_EVIDENCE = "NO_DIRECT_MACHINE_EVIDENCE"
UNSAFE_EVIDENCE_PROVENANCE = "UNSAFE_EVIDENCE_PROVENANCE"

# Blockers that mean the evidence needed to decide is absent or unreadable; the
# honest verdict is EVIDENCE REQUIRED rather than a hypothesis.
_EVIDENCE_ABSENT_PREFIXES: Tuple[str, ...] = (
    RCA_BLOCKED, EVIDENCE_REQUIRED_BLOCKER, NO_DIRECT_MACHINE_EVIDENCE,
    DECODER_TIMEOUT, RETRIEVAL_FAILURE, PARTIAL_RETRIEVAL, PARTIAL_ATTACHMENT,
)

_FAILED_STATES = {"DOWNLOAD_FAILED", "TLS_FAILURE", "TLS_TRUST_NOT_CONFIGURED",
                  "ENUMERATION_FAILED", "AUTH_REQUIRED"}


def retrieval_blockers(artifact_retrieval: Optional[Iterable[Dict[str, Any]]]) -> List[str]:
    """Blockers derived from the retrieval records (partial attachments and
    retrieval failures). Never inspects content, only retrieval state."""
    blockers: List[str] = []
    for item in (artifact_retrieval or []):
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "UNKNOWN")
        state = str(item.get("state") or item.get("status") or "")
        category = str(item.get("failure_category") or "")
        partials = [p for p in (item.get("partial_attachments") or []) if isinstance(p, dict)]
        if item.get("partial") is True or partials:
            names = [str(p.get("attachment") or p.get("name") or "") for p in partials]
            code = PARTIAL_ATTACHMENT if (names or source == "HSDES attachments") else PARTIAL_RETRIEVAL
            blockers.append(code + (":" + ",".join(n for n in names if n) if any(names) else ""))
        elif item.get("retrieval_complete") is False and not item.get("failed_attachments"):
            blockers.append(PARTIAL_RETRIEVAL + f":{source}")
        if item.get("failed_attachments"):
            blockers.append(f"{RETRIEVAL_FAILURE}:{source}:ATTACHMENT_DOWNLOAD_FAILED")
        if state in _FAILED_STATES or category in _FAILED_STATES:
            blockers.append(f"{RETRIEVAL_FAILURE}:{source}:{category or state}")
    return list(dict.fromkeys(blockers))


def collect_blockers(*,
                     evidence_blocked: bool = False,
                     primary_bank_state: str = "",
                     bank_map_unverified: bool = False,
                     owner_established: bool = True,
                     chronology_established: bool = True,
                     ownership_conflict: bool = False,
                     textual_conflict: bool = False,
                     decoder_ambiguity: bool = False,
                     provenance_unknown: bool = False,
                     contradictions: Sequence[Any] = (),
                     artifact_retrieval: Optional[Iterable[Dict[str, Any]]] = None,
                     decoder_state: Optional[Dict[str, Any]] = None,
                     direct_machine_evidence: bool = True) -> List[str]:
    """Return every hard blocker that forbids a CONFIRMED verdict."""
    out: List[str] = []
    if evidence_blocked:
        out.append(EVIDENCE_REQUIRED_BLOCKER)
    if str(primary_bank_state or "").upper() == PRIMARY_BANK_NOT_ESTABLISHED:
        out.append(PRIMARY_BANK_NOT_ESTABLISHED)
    if bank_map_unverified:
        out.append(PLATFORM_BANK_MAP_UNVERIFIED)
    if not owner_established:
        out.append(OWNER_NOT_ESTABLISHED)
    if not chronology_established:
        out.append(CHRONOLOGY_NOT_ESTABLISHED)
    if ownership_conflict or textual_conflict or decoder_ambiguity or contradictions:
        out.append(UNRESOLVED_CONTRADICTION)
    if provenance_unknown:
        out.append(UNSAFE_EVIDENCE_PROVENANCE)
    out.extend(retrieval_blockers(artifact_retrieval))
    status = str((decoder_state or {}).get("status") or "")
    if decoder_state and status and status != "SUCCESS":
        out.append(DECODER_TIMEOUT)
    if not direct_machine_evidence:
        out.append(NO_DIRECT_MACHINE_EVIDENCE)
    return list(dict.fromkeys(out))


def apply_gate(proposed: str, blockers: Sequence[str]) -> Dict[str, Any]:
    """Apply the gate to a proposed verdict.

    Only CONFIRMED is gated: any hard blocker downgrades it. Other verdict types
    are already non-final and pass through unchanged.
    """
    blockers = list(blockers or [])
    if proposed != CONFIRMED or not blockers:
        return {"verdict": proposed, "blockers": blockers,
                "downgraded": False, "gate": "BLOCKED" if blockers else "PASS"}
    absent = any(b.split(":", 1)[0] in _EVIDENCE_ABSENT_PREFIXES for b in blockers)
    return {"verdict": EVIDENCE_REQUIRED if absent else WORKING_HYPOTHESIS,
            "blockers": blockers, "downgraded": True, "gate": "BLOCKED"}


def blocker_summary(blockers: Sequence[str], limit: int = 6) -> str:
    items = list(blockers or [])
    text = "; ".join(items[:limit])
    return text + (f"; +{len(items) - limit} more" if len(items) > limit else "")
