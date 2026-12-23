"""Unified NEXUS capability registry (read-only, superclass finalization).

Describes every debug capability NEXUS can route to, its availability, safety
profile, feature flag and evidence class. The registry is data-only: building it
performs NO network, SSH or write operations. ``export_registry_json`` writes a
snapshot to ``audit_outputs/NEXUS_CAPABILITY_REGISTRY.json``.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from .config import Config

# Capability types.
DETERMINISTIC_DECODER = "DETERMINISTIC_DECODER"
LOG_SEARCH = "LOG_SEARCH"
CRASH_PARSER = "CRASH_PARSER"
DOMAIN_SKILL = "DOMAIN_SKILL"
MCP_RETRIEVAL = "MCP_RETRIEVAL"
KNOWLEDGE_GUIDANCE = "KNOWLEDGE_GUIDANCE"
LIVE_COLLECTION = "LIVE_COLLECTION"
REPORTING = "REPORTING"
QUALITY_AUDIT = "QUALITY_AUDIT"
OTHER = "OTHER"


@dataclass
class Capability:
    capability_id: str
    name: str
    source: str
    repository: str
    path: str
    version_or_commit: str
    capability_type: str
    supported_intents: List[str]
    supported_domains: List[str]
    supported_artifacts: List[str]
    required_inputs: List[str]
    optional_inputs: List[str] = field(default_factory=list)
    produced_fields: List[str] = field(default_factory=list)
    evidence_class: str = "UNKNOWN"
    provenance_support: bool = True
    network_required: bool = False
    credentials_required: bool = False
    mcp_required: bool = False
    write_capability: bool = False
    ssh_capability: bool = False
    timeout_s: int = 30
    retry_policy: str = "none"
    failure_behavior: str = "fail_closed_isolated"
    feature_flag: str = ""
    enabled: bool = False
    available: bool = False
    priority: str = "P1"
    trust_level: str = "SCAFFOLD"
    adapter: str = ""
    tests: str = "tests/test_skill_adapters.py"


def _bugscout_available() -> Dict[str, Any]:
    try:
        from .bugscout_bridge import feature_status
        return feature_status().get("available", {})
    except Exception:
        return {}


def build_registry() -> List[Capability]:
    avail = _bugscout_available()
    caps: List[Capability] = [
        Capability(
            capability_id="cap.targeted_log_search", name="Targeted log search",
            source="NEXUS", repository="in-repo", path="app/skill_adapters.py:targeted_log_search",
            version_or_commit="nexus-inmem-1", capability_type=LOG_SEARCH,
            supported_intents=["SEARCH_LARGE_LOG"],
            supported_domains=["ALL"], supported_artifacts=["log", "text"],
            required_inputs=["query", "text"], produced_fields=["source_line", "raw_signature"],
            evidence_class="DERIVED_FROM_MACHINE_EVIDENCE",
            feature_flag="NEXUS_ENABLE_TARGETED_LOG_SEARCH",
            enabled=Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH, available=True,
            priority="P0", trust_level="TESTED", adapter="targeted_log_search"),
        Capability(
            capability_id="cap.external_crash_parser", name="Crashdump/MCA structural parser",
            source="BugScout", repository="option-d-copilot/src", path="crashdump_router.parse_crashdump_text",
            version_or_commit="local", capability_type=CRASH_PARSER,
            supported_intents=["PARSE_CRASHDUMP", "DECODE_BANK"],
            supported_domains=["MCA"], supported_artifacts=["crashdump", "text"],
            required_inputs=["text"], produced_fields=["bank", "status", "error_type", "platform"],
            evidence_class="DERIVED_FROM_MACHINE_EVIDENCE",
            feature_flag="NEXUS_ENABLE_EXTERNAL_CRASH_PARSER",
            enabled=Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER, available=bool(avail.get("crashdump")),
            priority="P0", trust_level="TESTED", adapter="external_crash_parser"),
        Capability(
            capability_id="cap.mca_specialist", name="MCA bank/MCACOD/MSCOD decoder (native)",
            source="NEXUS", repository="in-repo", path="app/mca_decoder.py",
            version_or_commit="native", capability_type=DETERMINISTIC_DECODER,
            supported_intents=["DECODE_MCA", "DECODE_MCACOD", "DECODE_MSCOD", "DECODE_BANK"],
            supported_domains=["MCA", "RAS"], supported_artifacts=["log", "text", "crashdump"],
            required_inputs=["text"], produced_fields=["bank", "MCACOD", "MSCOD", "status", "reporting_ip"],
            evidence_class="DERIVED_FROM_MACHINE_EVIDENCE",
            feature_flag="NEXUS_ENABLE_MCA_SPECIALIST",
            enabled=Config.NEXUS_ENABLE_MCA_SPECIALIST, available=True,
            priority="P0", trust_level="NEXUS_NATIVE_STRONGER", adapter="mca_specialist"),
        Capability(
            capability_id="cap.bios_post_decoder", name="BIOS POST code decoder",
            source="DAIV", repository="github:intel-sandbox/DAIV_SKILLS", path="bios-post-code-decoder",
            version_or_commit="ACCESS_UNAVAILABLE", capability_type=DETERMINISTIC_DECODER,
            supported_intents=["DECODE_POST_CODE", "ANALYZE_MEMORY_TRAINING"],
            supported_domains=["BIOS", "MRC"], supported_artifacts=["post_code", "log"],
            required_inputs=["code"], produced_fields=["raw_code", "boot_stage"],
            evidence_class="CONFIGURATION_EVIDENCE", network_required=True,
            feature_flag="NEXUS_ENABLE_BIOS_POST_DECODER",
            enabled=Config.NEXUS_ENABLE_BIOS_POST_DECODER, available=False,
            priority="P0", trust_level="ACCESS_UNAVAILABLE", adapter="bios_post_decoder"),
        Capability(
            capability_id="cap.acpi_specialist", name="ACPI/power/reset specialist",
            source="DAIV", repository="github:intel-sandbox/DAIV_SKILLS", path="acpi",
            version_or_commit="ACCESS_UNAVAILABLE", capability_type=DOMAIN_SKILL,
            supported_intents=["ANALYZE_POWER_RESET"],
            supported_domains=["POWER", "ACPI", "RESET"], supported_artifacts=["acpi", "log"],
            required_inputs=["text"], evidence_class="CONFIGURATION_EVIDENCE", network_required=True,
            feature_flag="NEXUS_ENABLE_ACPI_SPECIALIST", enabled=Config.NEXUS_ENABLE_ACPI_SPECIALIST,
            available=False, priority="P1", trust_level="ACCESS_UNAVAILABLE", adapter="acpi_specialist"),
        Capability(
            capability_id="cap.pythonsv_readonly", name="PythonSV read-only register collection",
            source="AIDD", repository="external", path="pythonsv",
            version_or_commit="not-configured", capability_type=LIVE_COLLECTION,
            supported_intents=["DECODE_MCA", "ANALYZE_UPI_COHERENCY", "ANALYZE_CXL_PCIE"],
            supported_domains=["RAS", "UPI", "CXL", "MEMORY"], supported_artifacts=["register"],
            required_inputs=["text"], evidence_class="DIRECT_MACHINE_EVIDENCE",
            network_required=True, credentials_required=True,
            feature_flag="NEXUS_ENABLE_PYTHONSV_READONLY", enabled=Config.NEXUS_ENABLE_PYTHONSV_READONLY,
            available=False, priority="P1", trust_level="REQUIRES_RUNTIME_AUTH", adapter="pythonsv_readonly"),
        Capability(
            capability_id="cap.axon_specialist", name="Axon platform-state analysis",
            source="DAIV", repository="external", path="axon",
            version_or_commit="not-configured", capability_type=LIVE_COLLECTION,
            supported_intents=["DECODE_MCA", "FIND_FIRST_FAILURE"],
            supported_domains=["RAS"], supported_artifacts=["register"],
            required_inputs=["text"], evidence_class="DERIVED_FROM_MACHINE_EVIDENCE",
            network_required=True, credentials_required=True,
            feature_flag="NEXUS_ENABLE_AXON_SPECIALIST", enabled=Config.NEXUS_ENABLE_AXON_SPECIALIST,
            available=False, priority="P1", trust_level="ACCESS_UNAVAILABLE", adapter="axon_specialist"),
        Capability(
            capability_id="cap.cpld_specialist", name="CPLD/firmware triage specialist",
            source="PSE", repository="external", path="cpld-debug",
            version_or_commit="ACCESS_UNAVAILABLE", capability_type=DOMAIN_SKILL,
            supported_intents=["ANALYZE_FIRMWARE_CPLD"],
            supported_domains=["FIRMWARE", "CPLD"], supported_artifacts=["firmware_log"],
            required_inputs=["text"], evidence_class="DOMAIN_GUIDANCE", network_required=True,
            feature_flag="NEXUS_ENABLE_CPLD_SPECIALIST", enabled=Config.NEXUS_ENABLE_CPLD_SPECIALIST,
            available=False, priority="P2", trust_level="ACCESS_UNAVAILABLE", adapter="cpld_specialist"),
        Capability(
            capability_id="cap.security_specialist", name="Security/TDX specialist",
            source="PSE", repository="external", path="core-security",
            version_or_commit="ACCESS_UNAVAILABLE", capability_type=DOMAIN_SKILL,
            supported_intents=["ANALYZE_SECURITY_TDX"],
            supported_domains=["SECURITY", "TDX"], supported_artifacts=["log"],
            required_inputs=["text"], evidence_class="DOMAIN_GUIDANCE", network_required=True,
            feature_flag="NEXUS_ENABLE_SECURITY_SPECIALIST", enabled=Config.NEXUS_ENABLE_SECURITY_SPECIALIST,
            available=False, priority="P3", trust_level="ACCESS_UNAVAILABLE", adapter="security_specialist"),
        Capability(
            capability_id="cap.manageability_specialist", name="Manageability/BMC specialist",
            source="PSE", repository="external", path="manageability",
            version_or_commit="ACCESS_UNAVAILABLE", capability_type=DOMAIN_SKILL,
            supported_intents=["ANALYZE_MANAGEABILITY_BMC"],
            supported_domains=["BMC", "MANAGEABILITY"], supported_artifacts=["log"],
            required_inputs=["text"], evidence_class="DOMAIN_GUIDANCE", network_required=True,
            feature_flag="NEXUS_ENABLE_MANAGEABILITY_SPECIALIST",
            enabled=Config.NEXUS_ENABLE_MANAGEABILITY_SPECIALIST, available=False,
            priority="P2", trust_level="ACCESS_UNAVAILABLE", adapter="manageability_specialist"),
        Capability(
            capability_id="cap.handbook_guidance", name="Silicon handbook domain guidance",
            source="BugScout", repository="option-d-copilot/src", path="handbook_rag.HandbookRAG",
            version_or_commit="local", capability_type=KNOWLEDGE_GUIDANCE,
            supported_intents=["FIND_SPEC_CONTEXT", "RECOMMEND_NEXT_COLLECTION"],
            supported_domains=["ALL"], supported_artifacts=["query"],
            required_inputs=["query"], evidence_class="DOMAIN_GUIDANCE",
            feature_flag="NEXUS_ENABLE_HANDBOOK_GUIDANCE", enabled=Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE,
            available=bool(avail.get("handbook_rag")), priority="P1",
            trust_level="GUIDANCE_ONLY", adapter="handbook_guidance"),
    ]
    return caps


def export_registry_json(path: str) -> Dict[str, Any]:
    caps = build_registry()
    payload = {
        "registry_version": "superclass-1",
        "master_flag": "NEXUS_ENABLE_AUTONOMOUS_ROUTING",
        "master_enabled": Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING,
        "capabilities": [asdict(c) for c in caps],
        "counts": {
            "total": len(caps),
            "available": sum(1 for c in caps if c.available),
            "enabled": sum(1 for c in caps if c.enabled),
        },
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
