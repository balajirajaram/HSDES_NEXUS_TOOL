"""Bulk autonomous learning orchestrator (read-only, checkpointed, resumable).

Pipeline (feature-flagged, default OFF):

  discover -> checkpoint -> safe retrieval -> autonomous router ->
  evidence reconstruction -> historical comparison (kept SEPARATE) ->
  self-qualification -> separate knowledge namespaces -> resume

Invariants:
- No HSDES writes, no SSH, no posting. Uses only the read-only analyze() path.
- Classes are MACHINE-ASSIGNED, never called human-validated.
- Knowledge namespaces are never merged; direct machine evidence has precedence.
- Retrieval failure / throttling is never relabeled as "no evidence"; it is INCOMPLETE.
- On sustained backend throttling the batch pauses (BATCH_PAUSED_BACKEND_THROTTLING),
  checkpointing completed HSDs so a resume skips them.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from .config import config
from . import retrieval_resilience as rr
from .redaction import redact_deep

# Self-qualification classes are isolated output namespaces, never trusted RCA.
AUTO_VERIFIED_MACHINE_PATTERN = "AUTO_VERIFIED_MACHINE_PATTERN"
AUTO_VERIFIED_CONFIGURATION_PATTERN = "AUTO_VERIFIED_CONFIGURATION_PATTERN"
STRONGLY_SUPPORTED_GUIDANCE = "STRONGLY_SUPPORTED_GUIDANCE"
HISTORICAL_GUIDANCE_ONLY = "HISTORICAL_GUIDANCE_ONLY"
CONFLICT_RECORD = "CONFLICT_RECORD"
RCA_BLOCKED_LEARNING = "RCA_BLOCKED_LEARNING"
DOMAIN_KNOWLEDGE = "DOMAIN_KNOWLEDGE"
INCOMPLETE_RETRIEVAL = "INCOMPLETE_RETRIEVAL"

# Compatibility aliases for callers using the earlier seven-class names.
AUTO_VERIFIED = AUTO_VERIFIED_MACHINE_PATTERN
PROVISIONAL_GUIDANCE = STRONGLY_SUPPORTED_GUIDANCE
HISTORICAL_CLAIM = HISTORICAL_GUIDANCE_ONLY
CONFLICT = CONFLICT_RECORD
RCA_BLOCKED = RCA_BLOCKED_LEARNING
INCOMPLETE = INCOMPLETE_RETRIEVAL

KNOWLEDGE_CLASSES = (
    AUTO_VERIFIED_MACHINE_PATTERN, AUTO_VERIFIED_CONFIGURATION_PATTERN,
    STRONGLY_SUPPORTED_GUIDANCE, HISTORICAL_GUIDANCE_ONLY, CONFLICT_RECORD,
    RCA_BLOCKED_LEARNING, DOMAIN_KNOWLEDGE, INCOMPLETE_RETRIEVAL)

# Separate namespace file per class — never merged.
_NAMESPACE_FILE = {c: f"{c.lower()}.jsonl" for c in KNOWLEDGE_CLASSES}

BATCH_PAUSED_BACKEND_THROTTLING = "BATCH_PAUSED_BACKEND_THROTTLING"

AnalyzeFn = Callable[[str], Awaitable[Dict[str, Any]]]


@dataclass
class HSDOutcome:
    hsd_id: str
    status: str                 # DONE / SKIPPED_COMPLETED / PAUSED / ERROR
    knowledge_class: str
    content_hash: str
    has_machine_evidence: bool
    historical_present: bool
    agrees_with_history: Optional[bool]
    notes: str = ""
    timestamp: float = field(default_factory=time.time)


# ---- Discovery ----
def discover_hsds(source: Dict[str, Any]) -> List[str]:
    """Discover HSD IDs from ids / list / csv (offline), or query_ids (via client)."""
    ids: List[str] = []
    for x in source.get("ids", []) or []:
        ids.append(str(x))
    raw_list = source.get("list")
    if raw_list:
        ids.extend(s.strip() for s in str(raw_list).replace("\n", ",").split(",") if s.strip())
    csv_path = source.get("csv")
    if csv_path and Path(csv_path).exists():
        col = source.get("column", "hsd_id")
        with open(csv_path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                v = (row.get(col) or "").strip()
                if v:
                    ids.append(v)
    seen, out = set(), []
    for x in ids:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


async def discover_from_query(client: Any, query_ids: List[str], limit: int = 100) -> List[str]:
    """Resolve saved-query ids to HSD ids via the resilient read-only client."""
    ids: List[str] = []
    for qid in query_ids:
        try:
            ids.extend(await client.get_query_results(qid, limit))
        except Exception:
            continue
    seen, out = set(), []
    for x in (str(i) for i in ids):
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# ---- Checkpoint ledger (resumable) ----
class CheckpointLedger:
    _FIELDS = ["hsd_id", "status", "knowledge_class", "content_hash",
               "has_machine_evidence", "historical_present", "agrees_with_history",
               "notes", "timestamp", "partial", "retrieval_state"]

    def __init__(self, path: str):
        self.path = Path(path)
        self.rows: Dict[str, Dict[str, Any]] = {}
        if self.path.exists():
            with open(self.path, newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    self.rows[row["hsd_id"]] = row

    def completed_ids(self) -> set:
        return {h for h, r in self.rows.items()
            if r.get("status") in ("DONE", "SKIPPED_COMPLETED", "SKIPPED_UNCHANGED")}

    def record(self, outcome: HSDOutcome) -> None:
        self.rows[outcome.hsd_id] = {k: getattr(outcome, k, "") for k in self._FIELDS}
        self._flush()

    def _flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=self._FIELDS)
            w.writeheader()
            for r in self.rows.values():
                w.writerow(r)


# ---- Evidence reconstruction (from the read-only analyze result) ----
def _content_hash(result: Dict[str, Any]) -> str:
    tgt = result.get("target") or {}
    blob = json.dumps({"t": tgt.get("title"), "d": tgt.get("full_text") or tgt.get("description")},
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8", "replace")).hexdigest()[:16]


def reconstruct_evidence(result: Dict[str, Any]) -> Dict[str, Any]:
    """Collect only RCA-eligible machine evidence + separately-held guidance."""
    candidate_evidence: List[Dict[str, Any]] = []
    direct: List[Dict[str, Any]] = []
    guidance: List[Dict[str, Any]] = []
    plan = result.get("autonomous_capability_plan") or {}
    for rec in plan.get("merged_evidence", []) or []:
        candidate_evidence.append(rec)
    for skill in plan.get("results", []) or []:
        if not isinstance(skill, dict) or skill.get("execution_status") not in {"SUCCESS", "PARTIAL"}:
            continue
        if skill.get("evidence_class") not in {"DOMAIN_GUIDANCE", "SPECIFICATION_CONTEXT",
                                                "HISTORICAL_GUIDANCE"}:
            continue
        provenance = skill.get("provenance") or {}
        guidance.append({"source": provenance.get("source") or skill.get("skill_name"),
                         "evidence_class": skill.get("evidence_class"),
                         "passages": (skill.get("derived_findings") or {}).get("guidance_passages", 0)})
    decoded = ((result.get("log_findings") or {}).get("decoded")) or {}
    decoded_evidence = decoded.get("evidence") if isinstance(decoded, dict) else {}
    decoded_evidence = decoded_evidence if isinstance(decoded_evidence, dict) else {}
    mc_status = decoded_evidence.get("mc_status") or {}
    if isinstance(mc_status, dict) and mc_status.get("bank") is not None and (
            mc_status.get("status") or mc_status.get("mcacod") or mc_status.get("mscod")):
        direct.append({"source": "native_mca_decoder", "bank": mc_status.get("bank"),
                       "status": mc_status.get("status"), "mcacod": mc_status.get("mcacod"),
                       "mscod": mc_status.get("mscod"),
                       "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"})
    mca = decoded.get("mca") if isinstance(decoded, dict) else None
    if isinstance(mca, dict) and mca.get("bank") is not None and (
            mca.get("status") or mca.get("mcacod") or mca.get("mscod")):
        direct.append({"source": "native_mca_decoder", **mca,
                       "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"})
    fabric = (result.get("log_findings") or {}).get("fabric") or {}
    fabric_verdict = str(fabric.get("verdict") or "") if isinstance(fabric, dict) else ""
    if fabric_verdict and fabric_verdict not in {"INSUFFICIENT", "FABRIC_HEALTHY"}:
        direct.append({"source": "native_fabric_decoder", "decoded_meaning": fabric_verdict,
                       "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"})
    # Text matches and router search hits are candidates, not verified mechanisms.
    has_machine = bool(direct)
    return {"direct_evidence": direct, "candidate_evidence": candidate_evidence,
            "guidance": guidance,
            "has_machine": has_machine}


def compare_historical(result: Dict[str, Any], reconstructed: Dict[str, Any]) -> Dict[str, Any]:
    """Compare the reconstructed signal against the ticket's HISTORICAL claim.
    Kept strictly separate: history is never merged into reconstructed evidence."""
    tgt = result.get("target") or {}
    historical_mechanism = str(tgt.get("historical_root_cause") or tgt.get("root_cause") or "").strip()
    hist_resolution = str(tgt.get("resolution") or "").strip()
    historical_present = bool(historical_mechanism or hist_resolution)
    agrees: Optional[bool] = None
    # Ticket ownership is assignment metadata, not a historical RCA claim.
    if reconstructed["has_machine"] and historical_mechanism:
        sigtext = json.dumps(reconstructed["direct_evidence"], default=str).lower()
        claim_terms = {term for term in re.findall(r"[a-z0-9_]+", historical_mechanism.lower())
                       if len(term) > 3}
        evidence_terms = set(re.findall(r"[a-z0-9_]+", sigtext))
        if claim_terms and evidence_terms:
            agrees = bool(claim_terms & evidence_terms)
    return {"historical_mechanism": historical_mechanism,
            "historical_resolution": hist_resolution,
            "historical_present": historical_present, "agrees": agrees}


def qualify(result: Dict[str, Any], reconstructed: Dict[str, Any],
            comparison: Dict[str, Any], retrieval_ok: bool) -> str:
    """Self-qualification into exactly one machine-assigned knowledge class."""
    if not retrieval_ok or (result.get("target") or {}).get("error") or result.get("analysis_partial"):
        return INCOMPLETE
    machine = reconstructed["has_machine"]
    historical = comparison["historical_present"]
    guidance_sources = {str(item.get("source")) for item in reconstructed["guidance"]
                        if item.get("source")}
    spec_context = bool(result.get("mcp_sources") or result.get("sources"))
    if machine and historical and comparison["agrees"] is False:
        return CONFLICT
    if machine:
        return AUTO_VERIFIED
    if historical:
        return HISTORICAL_CLAIM
    if len(guidance_sources) >= 2:
        return PROVISIONAL_GUIDANCE
    if guidance_sources or spec_context:
        return DOMAIN_KNOWLEDGE
    return RCA_BLOCKED


# ---- Knowledge stores (separate namespaces, never merged) ----
def _append_namespace(store_dir: Path, knowledge_class: str, record: Dict[str, Any]) -> None:
    namespace_dir = store_dir / "knowledge"
    namespace_dir.mkdir(parents=True, exist_ok=True)
    path = namespace_dir / _NAMESPACE_FILE[knowledge_class]
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(redact_deep(record), default=str) + "\n")


# ---- Per-HSD processing ----
async def process_hsd(hsd_id: str, analyze_fn: AnalyzeFn,
                      store_dir: Path) -> HSDOutcome:
    try:
        result = await analyze_fn(hsd_id)
    except Exception as exc:
        return HSDOutcome(hsd_id, "ERROR", INCOMPLETE, "", False, False, None,
                          notes=f"{type(exc).__name__}")
    retrieval_ok = not bool((result.get("target") or {}).get("error"))
    reconstructed = reconstruct_evidence(result)
    comparison = compare_historical(result, reconstructed)
    klass = qualify(result, reconstructed, comparison, retrieval_ok)
    chash = _content_hash(result)
    outcome = HSDOutcome(
        hsd_id=hsd_id, status="DONE", knowledge_class=klass, content_hash=chash,
        has_machine_evidence=reconstructed["has_machine"],
        historical_present=comparison["historical_present"],
        agrees_with_history=comparison["agrees"])
    # Store record into ONLY its namespace. Direct evidence stays separate from
    # the historical claim — both captured, never merged into one truth field.
    _append_namespace(store_dir, klass, {
        "hsd_id": hsd_id, "knowledge_class": klass, "content_hash": chash,
        "reconstructed_evidence": reconstructed["direct_evidence"],
        "historical_claim": {"root_cause": comparison["historical_mechanism"],
                             "resolution": comparison["historical_resolution"]},
        "agrees_with_history": comparison["agrees"],
        "note": "machine-assigned; not human-validated"})
    return outcome


# ---- Orchestrator ----
async def run_bulk(source: Dict[str, Any], *, analyze_fn: Optional[AnalyzeFn] = None,
                   ledger_path: Optional[str] = None, store_dir: Optional[str] = None,
                   limit: int = 100,
                   circuit: Optional[rr.CircuitBreaker] = None) -> Dict[str, Any]:
    """Run the bulk learning pipeline. Offline-testable via ``analyze_fn``.

    Honors the feature flag: when NEXUS_ENABLE_BULK_LEARNING is off and no explicit
    ``analyze_fn`` is injected, it refuses to run live (returns DISABLED).
    """
    if analyze_fn is None:
        if not config.NEXUS_ENABLE_BULK_LEARNING:
            return {"status": "DISABLED", "processed": 0, "results": []}
        from .analyzer import analyze as _analyze

        async def analyze_fn(hid: str) -> Dict[str, Any]:  # type: ignore
            return await _analyze(str(hid), "")

    base = Path(store_dir or config.NEXUS_BULK_LEARNING_DIR)
    ledger = CheckpointLedger(ledger_path or str(base / "checkpoint_ledger.csv"))
    completed = ledger.completed_ids()
    ids = discover_hsds(source)[:limit]

    cb = circuit or rr.CircuitBreaker(
        failure_threshold=config.NEXUS_CIRCUIT_FAILURE_THRESHOLD,
        cooldown_s=config.NEXUS_CIRCUIT_COOLDOWN_S)

    counts = {c: 0 for c in KNOWLEDGE_CLASSES}
    processed, skipped, status = 0, 0, "COMPLETED"
    for hid in ids:
        if hid in completed:
            skipped += 1
            continue
        if rr.batch_should_pause(cb):
            status = BATCH_PAUSED_BACKEND_THROTTLING
            break
        outcome = await process_hsd(hid, analyze_fn, base)
        if outcome.status == "ERROR":
            cb.record_failure(rr.SERVER_ERROR)
        else:
            cb.record_success()
        ledger.record(outcome)
        counts[outcome.knowledge_class] = counts.get(outcome.knowledge_class, 0) + 1
        processed += 1

    return {"status": status, "requested": len(ids), "processed": processed,
            "skipped_completed": skipped, "class_counts": counts,
            "ledger": str(ledger.path), "store_dir": str(base)}
