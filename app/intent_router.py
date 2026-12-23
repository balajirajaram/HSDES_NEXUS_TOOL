"""Autonomous intent detection + capability router (read-only, superclass).

Evidence-based: intents are derived from what the artifacts actually contain, not
from the ticket title alone. The router filters out disabled / unavailable / unsafe
capabilities, prefers deterministic local evidence, executes the plan with per-skill
failure isolation, and returns a structured plan + merged results.

Gated by ``NEXUS_ENABLE_AUTONOMOUS_ROUTING`` (default OFF). It is NOT wired into the
legacy ``analyze()`` path; callers invoke ``route_and_execute`` explicitly.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from . import skill_adapters as sa
from . import process_worker
from .capability_registry import Capability, build_registry
from .config import Config

# Intent -> signature regexes over actual evidence text (case-insensitive).
_INTENT_SIGNATURES: Dict[str, re.Pattern] = {
    "PARSE_CRASHDUMP": re.compile(r"crashdump|core\s*dump|\bcrash\b", re.I),
    "DECODE_MCA": re.compile(r"\bmca\b|\bmce\b|machine\s*check|\bbank\b|mcacod|mscod", re.I),
    "DECODE_POST_CODE": re.compile(r"post\s*code|\bmrc\b|boot\s*stage|0x[0-9a-f]{2}\s*post", re.I),
    "ANALYZE_MEMORY_TRAINING": re.compile(r"memory\s+training|\bdimm\b|dram\s+training|memory\s+patrol|memory\s+controller", re.I),
    "ANALYZE_UPI_COHERENCY": re.compile(r"\bupi\b|\btor\b|coherency|multi[-\s]?socket|\bmesh\b|\bncu\b", re.I),
    "ANALYZE_CXL_PCIE": re.compile(r"\bcxl\b|\bpcie\b|\bpci-e\b|link\s*training", re.I),
    "ANALYZE_POWER_RESET": re.compile(r"\bpc6\b|power\s*management|\breset\b|\bacpi\b|residency", re.I),
    "ANALYZE_SECURITY_TDX": re.compile(r"\btdx\b|\bsgx\b|security|attestation", re.I),
    "ANALYZE_FIRMWARE_CPLD": re.compile(r"\bcpld\b|firmware|power\s*sequenc", re.I),
    "ANALYZE_MANAGEABILITY_BMC": re.compile(r"\bbmc\b|manageability|\bipmi\b|\bredfish\b", re.I),
    "FIND_FIRST_FAILURE": re.compile(r"kernel\s+panic|soft\s+lockup|hard\s+lockup|watchdog|first\s+(?:failure|error)|\bierr\b|\bcaterr\b", re.I),
    "CHECK_CONTRADICTIONS": re.compile(r"contradict|conflict(?:ing)?\s+evidence|but\s+(?:raw|machine|register)|whereas|inconsistent\s+(?:evidence|claim)", re.I),
    "FIND_SPEC_CONTEXT": re.compile(r"\bspec(?:ification)?\b|architecture|datasheet|handbook|design\s+doc|expected\s+behavior", re.I),
    "IDENTIFY_MISSING_EVIDENCE": re.compile(r"missing\s+(?:evidence|log|data|artifact)|evidence\s+is\s+missing|no\s+(?:machine\s+)?(?:log|register\s+dump)|not\s+(?:provided|attached|captured)|unavailable\s+(?:log|data)", re.I),
    "RECOMMEND_NEXT_COLLECTION": re.compile(r"next\s+(?:debug\s+)?(?:evidence|collection|data|log)|what\s+(?:should|to)\s+(?:we\s+)?collect|recommend\s+(?:next|collection)", re.I),
    "SEARCH_LARGE_LOG": re.compile(r".", re.I),  # always applicable when log text exists
}
_LARGE_LOG_MIN_LINES = 1000
_LARGE_LOG_MIN_CHARS = 100_000


@dataclass
class RoutePlan:
    detected_intents: List[str]
    selected: List[Dict[str, Any]] = field(default_factory=list)   # chosen capabilities
    skipped: List[Dict[str, Any]] = field(default_factory=list)    # with reason
    master_enabled: bool = False


@dataclass
class RouteResult:
    plan: RoutePlan
    results: List[Dict[str, Any]] = field(default_factory=list)
    merged_evidence: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    completion: str = "NOT_RUN"
    # Operational retrieval states (CACHE_HIT/MISS/EXPIRED/REQUEST_DEDUPLICATED/
    # CIRCUIT_OPEN/THROTTLED). Diagnostics only — never RCA evidence, never confidence.
    operational_states: List[str] = field(default_factory=list)


def detect_intents(ticket_meta: Optional[Dict[str, Any]], artifacts: Optional[List[str]],
                   evidence_text: str) -> List[str]:
    """Derive required intents from artifacts + actual evidence text."""
    intents: List[str] = []
    text = evidence_text or ""
    is_large_log = (len(text) >= _LARGE_LOG_MIN_CHARS
                    or text.count("\n") + 1 >= _LARGE_LOG_MIN_LINES)
    if artifacts:
        if any("crash" in str(a).lower() for a in artifacts):
            intents.append("PARSE_CRASHDUMP")
        intents.append("FETCH_ATTACHMENTS")
    for intent, pat in _INTENT_SIGNATURES.items():
        if intent == "SEARCH_LARGE_LOG":
            if text and is_large_log:
                intents.append(intent)
            continue
        if pat.search(text):
            intents.append(intent)
    guidance_fallback_domains = {
        "PARSE_CRASHDUMP", "DECODE_MCA", "DECODE_POST_CODE", "ANALYZE_MEMORY_TRAINING",
        "ANALYZE_UPI_COHERENCY", "ANALYZE_CXL_PCIE", "ANALYZE_POWER_RESET",
        "ANALYZE_SECURITY_TDX", "ANALYZE_FIRMWARE_CPLD", "ANALYZE_MANAGEABILITY_BMC",
        "FIND_FIRST_FAILURE", "IDENTIFY_MISSING_EVIDENCE",
    }
    if set(intents) & guidance_fallback_domains and "FIND_SPEC_CONTEXT" not in intents:
        intents.append("FIND_SPEC_CONTEXT")
    # de-dup preserving order
    seen, ordered = set(), []
    for i in intents:
        if i not in seen:
            seen.add(i)
            ordered.append(i)
    return ordered


# Evidence-strength ordering: deterministic local > bounded parser/search > guidance.
_TYPE_PRIORITY = {
    "DETERMINISTIC_DECODER": 0, "CRASH_PARSER": 1, "LOG_SEARCH": 2,
    "LIVE_COLLECTION": 3, "MCP_RETRIEVAL": 4, "DOMAIN_SKILL": 5,
    "KNOWLEDGE_GUIDANCE": 6, "REPORTING": 7, "QUALITY_AUDIT": 8, "OTHER": 9,
}


def plan_route(detected_intents: List[str],
               registry: Optional[List[Capability]] = None) -> RoutePlan:
    reg = registry if registry is not None else build_registry()
    master = Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING
    plan = RoutePlan(detected_intents=list(detected_intents), master_enabled=master)
    intents = set(detected_intents)
    for cap in reg:
        if not (set(cap.supported_intents) & intents):
            continue
        matched_intents = sorted(set(cap.supported_intents) & intents)
        entry = {"capability_id": cap.capability_id, "adapter": cap.adapter,
             "type": cap.capability_type, "evidence_class": cap.evidence_class,
             "selection_reason": "matched evidence intents: " + ", ".join(matched_intents)}
        if not master:
            plan.skipped.append({**entry, "reason": "MASTER_ROUTING_DISABLED"})
            continue
        if not cap.enabled:
            plan.skipped.append({**entry, "reason": "FLAG_DISABLED"})
            continue
        if not cap.available:
            plan.skipped.append({**entry, "reason": "UNAVAILABLE"})
            continue
        if cap.write_capability or cap.ssh_capability:
            plan.skipped.append({**entry, "reason": "UNSAFE_WRITE_OR_SSH_BLOCKED"})
            continue
        plan.selected.append(entry)
    plan.selected.sort(key=lambda e: _TYPE_PRIORITY.get(e["type"], 9))
    return plan


# Adapter dispatch: capability_id -> callable(context) -> SkillResult.
def _dispatch(adapter: str, context: Dict[str, Any]) -> sa.SkillResult:
    text = context.get("evidence_text", "")
    query = context.get("query", "mca bank")
    table: Dict[str, Callable[[], sa.SkillResult]] = {
        "targeted_log_search": lambda: sa.targeted_log_search(query, text),
        "external_crash_parser": lambda: sa.external_crash_parser(text, context.get("source_name", "crashdump")),
        "mca_specialist": lambda: sa.mca_specialist(text),
        "bios_post_decoder": lambda: sa.bios_post_decoder(context.get("post_code", "")),
        "acpi_specialist": lambda: sa.acpi_specialist(text),
        "axon_specialist": lambda: sa.axon_specialist(text),
        "cpld_specialist": lambda: sa.cpld_specialist(text),
        "security_specialist": lambda: sa.security_specialist(text),
        "manageability_specialist": lambda: sa.manageability_specialist(text),
        "pythonsv_readonly": lambda: sa.pythonsv_readonly(text),
        "handbook_guidance": lambda: sa.handbook_guidance(query),
    }
    fn = table.get(adapter)
    if fn is None:
        return sa.SkillResult(adapter, "n/a", sa.NOT_APPLICABLE)
    return fn()


def dispatch_serializable(adapter: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """Allowlisted process-worker entry point for one read-only skill adapter."""
    return _dispatch(adapter, context).to_dict()


def route_and_execute(ticket_meta: Optional[Dict[str, Any]], artifacts: Optional[List[str]],
                      evidence_text: str, *, context: Optional[Dict[str, Any]] = None) -> RouteResult:
    intents = detect_intents(ticket_meta, artifacts, evidence_text)
    plan = plan_route(intents)
    result = RouteResult(plan=plan)
    if not plan.master_enabled:
        result.completion = "ROUTING_DISABLED"
        return result
    ctx = {"evidence_text": evidence_text}
    if context:
        ctx.update(context)
    if not ctx.get("query"):
        ctx["query"] = str(evidence_text or "")[:1000]
    # Operational retrieval states are diagnostics only; they never enter evidence.
    for s in (context or {}).get("operational_states", []):
        result.operational_states.append(str(s))
    for entry in plan.selected:
        if Config.NEXUS_ENABLE_PROCESS_ISOLATION:
            worker = process_worker.run_bounded(
                "app.intent_router.dispatch_serializable", (entry["adapter"], ctx), None,
                Config.NEXUS_WORKER_WALL_CLOCK_S, f"capability:{entry['adapter']}")
            if worker.status == process_worker.SUCCESS and isinstance(worker.value, dict):
                adapter_result = worker.value
            else:
                status = "TIMEOUT" if worker.status == process_worker.PROCESS_TIMEOUT else "FAILED"
                adapter_result = {
                    "skill_name": entry["adapter"], "skill_version": "worker",
                    "execution_status": status, "evidence_records": [], "derived_findings": {},
                    "provenance": {"worker_stage": worker.stage}, "partial": False,
                    "warnings": [], "errors": [worker.error or worker.status],
                    "duration_ms": worker.duration_ms, "evidence_class": entry["evidence_class"]}
                result.warnings.append(f"{entry['adapter']}:{status}")
        else:
            try:
                adapter_result = _dispatch(entry["adapter"], ctx).to_dict()
            except Exception as exc:  # per-skill isolation — never crashes the route
                result.warnings.append(f"{entry['adapter']}:{type(exc).__name__}")
                continue
        result.results.append(adapter_result)
        # Only RCA-eligible classes may enter merged evidence.
        if (adapter_result.get("execution_status") in (sa.SUCCESS, sa.PARTIAL)
                and adapter_result.get("evidence_class") in sa.RCA_ELIGIBLE_CLASSES):
            for rec in adapter_result.get("evidence_records", []):
                merged = dict(rec)
                merged["evidence_class"] = adapter_result["evidence_class"]
                result.merged_evidence.append(merged)
    result.completion = "SUCCESS" if result.results else "NO_CAPABILITY_EXECUTED"
    return result
