"""Reusable-skill adapters (two-day sprint) — READ-ONLY, evidence-gated, fail-closed.

Every adapter: defaults OFF (feature flag), fails closed when disabled/unavailable,
returns a uniform ``SkillResult`` with provenance, and NEVER emits a numeric RCA
confidence or an owner. Adapter output is classified for the evidence gate; only
``DIRECT_MACHINE_EVIDENCE`` / ``DERIVED_FROM_MACHINE_EVIDENCE`` may ever participate
in RCA evaluation — guidance may not. These adapters are intentionally NOT wired
into ``analyze()`` in this release candidate, so the existing path is unchanged.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .config import Config

# Execution states (uniform contract).
SUCCESS = "SUCCESS"
PARTIAL = "PARTIAL"
NOT_APPLICABLE = "NOT_APPLICABLE"
NOT_CONFIGURED = "NOT_CONFIGURED"
ACCESS_UNAVAILABLE = "ACCESS_UNAVAILABLE"
TIMEOUT = "TIMEOUT"
FAILED = "FAILED"
UNSAFE_DISABLED = "UNSAFE_DISABLED"

# Evidence classification (for the existing NEXUS evidence gate).
DIRECT_MACHINE_EVIDENCE = "DIRECT_MACHINE_EVIDENCE"
DERIVED_FROM_MACHINE_EVIDENCE = "DERIVED_FROM_MACHINE_EVIDENCE"
CONFIGURATION_EVIDENCE = "CONFIGURATION_EVIDENCE"
SPECIFICATION_CONTEXT = "SPECIFICATION_CONTEXT"
DOMAIN_GUIDANCE = "DOMAIN_GUIDANCE"
HISTORICAL_GUIDANCE = "HISTORICAL_GUIDANCE"
AUTOMATED_HYPOTHESIS = "AUTOMATED_HYPOTHESIS"
UNKNOWN = "UNKNOWN"

# Evidence classes that may ever contribute to a stronger RCA conclusion.
RCA_ELIGIBLE_CLASSES = frozenset({
    DIRECT_MACHINE_EVIDENCE, DERIVED_FROM_MACHINE_EVIDENCE, CONFIGURATION_EVIDENCE})

_MAX_SEARCH_LINES = 200_000  # bounded; never loads unbounded context
# Redact from a secret indicator to end-of-line so the value cannot leak.
_SECRET_RE = re.compile(r"(?i)(?:authorization|bearer|password|passwd|set-cookie|kerberos|api[_-]?key|-----BEGIN).*")


@dataclass
class SkillResult:
    skill_name: str
    skill_version: str
    execution_status: str
    evidence_records: List[Dict[str, Any]] = field(default_factory=list)
    derived_findings: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, Any] = field(default_factory=dict)
    partial: bool = False
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    duration_ms: int = 0
    # Classification only — adapters NEVER carry a numeric RCA confidence.
    evidence_class: str = UNKNOWN

    def to_dict(self) -> Dict[str, Any]:
        return {k: getattr(self, k) for k in (
            "skill_name", "skill_version", "execution_status", "evidence_records",
            "derived_findings", "provenance", "partial", "warnings", "errors",
            "duration_ms", "evidence_class")}


def _scrub(text: str) -> str:
    """Redact anything that looks like a secret before it enters a result."""
    return _SECRET_RE.sub("[REDACTED]", text or "")


def adapter_status() -> Dict[str, Any]:
    """Startup/status report: configured + enabled + available (no credentials)."""
    try:
        from .bugscout_bridge import feature_status
        avail = feature_status().get("available", {})
    except Exception:
        avail = {}
    return {
        "targeted_log_search": {"enabled": Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH,
                                 "available": True, "version": "nexus-inmem-1"},
        "external_crash_parser": {"enabled": Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER,
                                  "available": bool(avail.get("crashdump")), "version": "bugscout.crashdump_router"},
        "bios_post_decoder": {"enabled": Config.NEXUS_ENABLE_BIOS_POST_DECODER,
                              "available": False, "version": "DAIV:ACCESS_UNAVAILABLE"},
    }


def targeted_log_search(query: str, text: str, *, enabled: Optional[bool] = None,
                        max_hits: int = 50) -> SkillResult:
    """Bounded, read-only, in-memory targeted search with source line locators.
    No filesystem/cache side effects. No-match on a partial window reports
    NO_MATCH_IN_RETRIEVED_WINDOW (never "no error exists")."""
    t0 = time.perf_counter()
    on = Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH if enabled is None else enabled
    res = SkillResult("targeted_log_search", "nexus-inmem-1", NOT_CONFIGURED,
                      evidence_class=DERIVED_FROM_MACHINE_EVIDENCE)
    if not on:
        return res
    try:
        pat = re.compile(query, re.I)
    except re.error as exc:
        res.execution_status = FAILED
        res.errors.append(f"bad query: {type(exc).__name__}")
        return res
    hits, scanned, truncated = [], 0, False
    for i, line in enumerate(text.splitlines(), 1):
        scanned += 1
        if scanned > _MAX_SEARCH_LINES:
            truncated = True
            break
        if pat.search(line):
            hits.append({"source_file": "provided_text", "source_line": i,
                         "raw_signature": _scrub(line.strip()[:400]),
                         "decoded_meaning": "query match", "parser": "targeted_log_search",
                         "parser_version": "nexus-inmem-1", "confidence_type": DERIVED_FROM_MACHINE_EVIDENCE,
                         "limitations": "match only; not root cause"})
            if len(hits) >= max_hits:
                truncated = True
                break
    res.duration_ms = int((time.perf_counter() - t0) * 1000)
    res.provenance = {"query": _scrub(query), "lines_scanned": scanned, "truncated": truncated}
    res.partial = truncated
    res.evidence_records = hits
    if hits:
        res.execution_status = PARTIAL if truncated else SUCCESS
    else:
        res.execution_status = SUCCESS
        res.warnings.append("NO_MATCH_IN_RETRIEVED_WINDOW")
    return res


def external_crash_parser(text: str, source_name: str = "crashdump",
                          *, enabled: Optional[bool] = None) -> SkillResult:
    """Corroborating structural crashdump/MCA parse (local BugScout crashdump_router).
    Extracts bank/status/signature with provenance. It does NOT decode MCACOD/MSCOD
    (NEXUS's own decoder is richer) and NEVER infers an owner."""
    t0 = time.perf_counter()
    on = Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER if enabled is None else enabled
    res = SkillResult("external_crash_parser", "bugscout.crashdump_router", NOT_CONFIGURED,
                      evidence_class=DERIVED_FROM_MACHINE_EVIDENCE)
    if not on:
        return res
    try:
        import sys
        from pathlib import Path
        src = str(Path(__file__).resolve().parents[1] / "option-d-copilot" / "src")
        if src not in sys.path:
            sys.path.insert(0, src)
        import crashdump_router as cr  # type: ignore
    except Exception:
        res.execution_status = ACCESS_UNAVAILABLE
        res.errors.append("local crashdump_router not importable")
        return res
    try:
        summary = cr.parse_crashdump_text(text or "", source_name)
    except Exception as exc:  # malformed input must not crash NEXUS
        res.execution_status = FAILED
        res.errors.append(f"{type(exc).__name__}")
        res.duration_ms = int((time.perf_counter() - t0) * 1000)
        return res
    pb = getattr(summary, "primary_bank", None)
    bank = getattr(pb, "bank_id", None) if pb else None
    status = getattr(pb, "status", "") if pb else ""
    raw = getattr(summary, "raw_signature", "") or ""
    res.duration_ms = int((time.perf_counter() - t0) * 1000)
    res.provenance = {"source_file": source_name, "parser": "bugscout.crashdump_router"}
    res.derived_findings = {"bank": bank, "status": _scrub(str(status)),
                            "error_type": getattr(summary, "error_type", ""),
                            "platform": getattr(summary, "platform", "")}
    if bank is not None or status:
        res.evidence_records.append({
            "source_file": source_name, "source_line": None,
            "raw_signature": _scrub(str(raw)[:400]),
            "decoded_meaning": f"bank={bank} status={_scrub(str(status))[:60]}",
            "parser": "bugscout.crashdump_router", "parser_version": "local",
            "confidence_type": DERIVED_FROM_MACHINE_EVIDENCE,
            "limitations": "structural parse only; no MCACOD/MSCOD; no owner inference"})
        res.execution_status = SUCCESS
    else:
        res.execution_status = PARTIAL
        res.partial = True
        res.warnings.append("NO_MATCH_IN_RETRIEVED_WINDOW")
    return res


def bios_post_decoder(code: str, *, enabled: Optional[bool] = None) -> SkillResult:
    """DAIV bios-post-code-decoder is external and not accessible from this
    environment; NEXUS already decodes POST internally. Held: ACCESS_UNAVAILABLE."""
    on = Config.NEXUS_ENABLE_BIOS_POST_DECODER if enabled is None else enabled
    res = SkillResult("bios_post_decoder", "DAIV:ACCESS_UNAVAILABLE", NOT_CONFIGURED,
                      evidence_class=DOMAIN_GUIDANCE)
    if not on:
        return res
    res.execution_status = ACCESS_UNAVAILABLE
    res.warnings.append("DAIV bios-post-code-decoder not accessible; use NEXUS internal POST decode")
    return res


def mca_specialist(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    """Run the existing native VAL-gated MCA parser as an isolated capability."""
    on = Config.NEXUS_ENABLE_MCA_SPECIALIST if enabled is None else enabled
    res = SkillResult("mca_specialist", "native:app.decoders.mca_decoder", NOT_CONFIGURED,
                      evidence_class=DERIVED_FROM_MACHINE_EVIDENCE)
    if not on:
        return res
    started = time.perf_counter()
    try:
        from .log_triage import _decoders
        decoder_bundle = _decoders()
        decoder = (decoder_bundle or {}).get("mca")
        if decoder is None:
            raise RuntimeError("native MCA decoder unavailable")
        parsed = decoder.parse_log(text or "")
    except Exception as exc:
        res.execution_status = FAILED
        res.errors.append(type(exc).__name__)
        res.duration_ms = int((time.perf_counter() - started) * 1000)
        return res
    lines = (text or "").splitlines()
    for item in parsed:
        bank = item.get("bank")
        status = item.get("status")
        if bank is None or status is None or not decoder._status_is_valid_mca(status):
            continue
        raw = str(item.get("context") or status)
        source_line = next((index for index, line in enumerate(lines, 1) if raw.strip() and raw.strip() in line), None)
        mcacod = item.get("mcacod")
        mscod = item.get("mscod")
        matches = item.get("matches") or []
        meanings = [str(match.get("description") or match.get("name") or "")
                    for match in matches if isinstance(match, dict)]
        res.evidence_records.append({
            "source_file": "provided_text", "source_line": source_line,
            "raw_signature": _scrub(raw[:400]), "bank": bank,
            "status": status,
            "mcacod": f"0x{mcacod:04X}" if isinstance(mcacod, int) else mcacod,
            "mscod": f"0x{mscod:04X}" if isinstance(mscod, int) else mscod,
            "decoded_meaning": "; ".join(value for value in meanings if value) or "valid MCA status decoded",
            "parser": "app.decoders.mca_decoder", "parser_version": "native",
            "confidence_type": DERIVED_FROM_MACHINE_EVIDENCE,
            "limitations": "decode only; does not assign owner or establish root cause"})
    res.duration_ms = int((time.perf_counter() - started) * 1000)
    res.provenance = {"source_file": "provided_text", "parser": "app.decoders.mca_decoder",
                      "records": len(res.evidence_records)}
    if res.evidence_records:
        res.execution_status = SUCCESS
    else:
        res.execution_status = PARTIAL
        res.partial = True
        res.warnings.append("NO_VALID_MCA_RECORD_IN_RETRIEVED_WINDOW")
    return res


def _flagged_external(name: str, flag: bool, klass: str) -> SkillResult:
    res = SkillResult(name, "external:ACCESS_UNAVAILABLE", NOT_CONFIGURED, evidence_class=klass)
    if not flag:
        return res
    res.execution_status = ACCESS_UNAVAILABLE
    res.warnings.append(f"{name} source not accessible from this environment")
    return res


def acpi_specialist(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    on = Config.NEXUS_ENABLE_ACPI_SPECIALIST if enabled is None else enabled
    return _flagged_external("acpi_specialist", on, CONFIGURATION_EVIDENCE)


def axon_specialist(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    on = Config.NEXUS_ENABLE_AXON_SPECIALIST if enabled is None else enabled
    res = _flagged_external("axon_specialist", on, DERIVED_FROM_MACHINE_EVIDENCE)
    if on:
        res.warnings[-1] = "axon tooling/credentials not configured; Axon failure does not fail NEXUS"
    return res


def cpld_specialist(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    on = Config.NEXUS_ENABLE_CPLD_SPECIALIST if enabled is None else enabled
    return _flagged_external("cpld_specialist", on, DOMAIN_GUIDANCE)


def security_specialist(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    on = Config.NEXUS_ENABLE_SECURITY_SPECIALIST if enabled is None else enabled
    return _flagged_external("security_specialist", on, DOMAIN_GUIDANCE)


def manageability_specialist(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    on = Config.NEXUS_ENABLE_MANAGEABILITY_SPECIALIST if enabled is None else enabled
    return _flagged_external("manageability_specialist", on, DOMAIN_GUIDANCE)


def pythonsv_readonly(text: str, *, enabled: Optional[bool] = None) -> SkillResult:
    """Read-only PythonSV register collection. Requires BOTH the flag AND explicit
    runtime authorization, and never performs SSH or register writes. Default OFF."""
    on = Config.NEXUS_ENABLE_PYTHONSV_READONLY if enabled is None else enabled
    res = SkillResult("pythonsv_readonly", "external:not-configured", NOT_CONFIGURED,
                      evidence_class=DIRECT_MACHINE_EVIDENCE)
    if not on:
        return res
    if not Config.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED:
        res.execution_status = UNSAFE_DISABLED
        res.warnings.append("PythonSV requires explicit runtime authorization; not authorized")
        return res
    # Even when authorized, live collection tooling is not configured here.
    res.execution_status = NOT_CONFIGURED
    res.warnings.append("PythonSV read-only collection tooling not configured in this environment")
    return res


def handbook_guidance(query: str, *, enabled: Optional[bool] = None, top_k: int = 3) -> SkillResult:
    """Domain handbook retrieval via local BugScout bridge. Classified strictly as
    DOMAIN_GUIDANCE — it can NEVER establish current-HSD RCA or an owner."""
    t0 = time.perf_counter()
    on = Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE if enabled is None else enabled
    res = SkillResult("handbook_guidance", "bugscout.handbook_rag", NOT_CONFIGURED,
                      evidence_class=DOMAIN_GUIDANCE)
    if not on:
        return res
    try:
        from .bugscout_bridge import handbook_search
        hits = handbook_search(query, top_k=top_k) or []
    except Exception as exc:
        res.execution_status = ACCESS_UNAVAILABLE
        res.errors.append(f"{type(exc).__name__}")
        return res
    res.duration_ms = int((time.perf_counter() - t0) * 1000)
    res.derived_findings = {"guidance_passages": len(hits)}
    res.provenance = {"query": _scrub(query), "source": "handbook_rag", "note": "guidance only; not RCA evidence"}
    res.execution_status = SUCCESS if hits else PARTIAL
    if not hits:
        res.warnings.append("NO_MATCH_IN_RETRIEVED_WINDOW")
    return res
