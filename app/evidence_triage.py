"""Reporting-only triage plans for tickets blocked by missing evidence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


_PATH = Path(__file__).with_name("knowledge") / "failure_log_requirements.json"

ARTIFACT_STATES = {
    "NOT_AVAILABLE", "ADVERTISED_ONLY", "DOWNLOAD_ATTEMPTED", "DOWNLOADED",
    "DOWNLOAD_FAILED", "EMPTY", "UNSUPPORTED", "ANALYZED_NO_RELEVANT_EVIDENCE",
    "ANALYZED_EVIDENCE_FOUND", "DOWNLOADED_ZIP", "EXTRACTED", "CLUSTER_UNSUPPORTED",
    "NODE_UNAVAILABLE", "ZIP_INVALID",
}
_LOST_NODE_STATES = {"lost", "not_ready", "not ready"}


def _requirements() -> Dict[str, Any]:
    try:
        return json.loads(_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _class_key(failure_type: str) -> str:
    text = str(failure_type or "").strip().lower()
    aliases = {
        "kernel panic": "kernel_panic", "ierr": "mce_mca", "mce without reboot": "mce_mca",
        "mce": "mce_mca", "bmc critical event": "bmc_management", "coredump": "coredump_content",
        "upi": "upi_fabric", "cxl": "pcie_cxl", "pcie": "pcie_cxl",
    }
    return aliases.get(text, "unknown_generic")


def build_artifact_lifecycle(record: Dict[str, Any] | None = None,
                             evidence_pct: int = 0,
                             attachments: int = 0,
                             attachments_fetched: int = 0,
                             overrides: list[Dict[str, str]] | None = None) -> list[Dict[str, str]]:
    """Build source-specific lifecycle records without claiming unsupported retrieval."""
    record = record or {}
    tag = record.get("tag_metadata") or {}
    lifecycle: list[Dict[str, str]] = []
    log_index = str(tag.get("available_log_index") or record.get("available_log_index") or "").strip()
    node_state = str(tag.get("node_state") or record.get("node_state") or "").strip().lower()
    overrides = overrides or []
    override_sources = {str(item.get("source")) for item in overrides}
    override_artifacts = {str(item.get("artifact") or "").strip().lower() for item in overrides}
    if log_index and log_index.lower() not in override_artifacts:
        state = "ANALYZED_EVIDENCE_FOUND" if evidence_pct > 0 else "ADVERTISED_ONLY"
        lifecycle.append({"artifact": log_index.upper(), "source": "Phoenix", "state": state,
                  "details": "Phoenix log index is advertised; no persisted retrieval connector is configured."})
    elif not log_index and not attachments:
        lifecycle.append({"artifact": "SOL/logs", "source": "HSDES", "state": "NOT_AVAILABLE",
                          "details": "No log index or attachment was available."})
    if attachments and "HSDES attachments" not in override_sources:
        if attachments_fetched > 0:
            state = "ANALYZED_EVIDENCE_FOUND" if evidence_pct > 0 else "ANALYZED_NO_RELEVANT_EVIDENCE"
            details = "Attachment downloaded and included in analyzer input."
        else:
            state = "DOWNLOAD_FAILED"
            details = "Attachment was advertised but no attachment text was downloaded."
        lifecycle.append({"artifact": "HSDES attachment(s)", "source": "HSDES", "state": state, "details": details})
    for item in overrides:
        state = str(item.get("state") or item.get("status") or "")
        if state not in ARTIFACT_STATES:
            continue
        lifecycle_item = {"artifact": str(item.get("artifact") or "unknown"),
                  "source": str(item.get("source") or "unknown"),
                  "state": state, "details": str(item.get("details") or "")}
        for key in ("extracted_files", "unknown_files", "evidence_found", "meaningful_lines",
                "failure_category", "http_status", "auth_diagnostics", "tls_verified"):
            if key in item:
                lifecycle_item[key] = item[key]
        lifecycle.append(lifecycle_item)
    return lifecycle


def artifact_summary(lifecycle: list[Dict[str, str]]) -> Dict[str, str]:
    groups = {
        "advertised_artifacts": {"ADVERTISED_ONLY"},
        "downloaded_artifacts": {"DOWNLOADED", "ANALYZED_NO_RELEVANT_EVIDENCE", "ANALYZED_EVIDENCE_FOUND"},
        "failed_artifacts": {"DOWNLOAD_FAILED"},
        "analyzed_artifacts": {"ANALYZED_NO_RELEVANT_EVIDENCE", "ANALYZED_EVIDENCE_FOUND"},
        "evidence_found_artifacts": {"ANALYZED_EVIDENCE_FOUND"},
    }
    summary = {key: "; ".join(item["artifact"] for item in lifecycle if item["state"] in states)
               for key, states in groups.items()}
    for item in lifecycle:
        if str(item.get("source")) != "LOG_EXTRACTOR":
            continue
        state = str(item.get("state") or "")
        if state in {"DOWNLOADED_ZIP", "EXTRACTED", "ANALYZED_NO_RELEVANT_EVIDENCE", "ANALYZED_EVIDENCE_FOUND"}:
            summary["downloaded_artifacts"] = "LOG_EXTRACTOR ZIP"
        if state in {"EXTRACTED", "ANALYZED_NO_RELEVANT_EVIDENCE", "ANALYZED_EVIDENCE_FOUND"}:
            files = item.get("extracted_files") or []
            names = [str(value.get("file") or value) if isinstance(value, dict) else str(value)
                     for value in files]
            if names:
                summary["analyzed_artifacts"] = "; ".join(
                    value for value in (summary["analyzed_artifacts"], "; ".join(names)) if value)
        if state == "ANALYZED_NO_RELEVANT_EVIDENCE" and not item.get("evidence_found", True):
            summary["evidence_found_artifacts"] = ""
    return summary


def build_evidence_plan(record: Dict[str, Any] | None = None,
                        evidence_pct: int = 0,
                        attachments: int = 0,
                        attachments_fetched: int = 0,
                        decoded: Dict[str, Any] | None = None,
                        artifact_retrieval: list[Dict[str, Any]] | None = None) -> Dict[str, Any]:
    record = record or {}
    tag = record.get("tag_metadata") or {}
    decoded = decoded or {}
    from .log_analyzer import kernel_failure_context
    text = " ".join(str(record.get(key) or "") for key in ("title", "description", "full_text"))
    panic_context = kernel_failure_context(text)
    failure_type = str(tag.get("failure_type") or "").strip()
    failure_type_source = "Phoenix tag" if failure_type else ""
    if not failure_type:
        failure_type = str(record.get("failure_type") or "").strip()
        failure_type_source = "saved-query metadata" if failure_type else ""
    if not failure_type:
        mechanism = str(decoded.get("failure_mechanism") or "").strip()
        failure_type = mechanism
        failure_type_source = "decoded evidence" if failure_type else ""
    if not failure_type:
        lowered = text.lower()
        for marker in ("kernel panic", "ierr", "mce", "upi", "bmc critical event", "coredump"):
            if marker in lowered:
                if marker == "kernel panic" and not panic_context.get("confirmed"):
                    continue
                failure_type = marker.title()
                failure_type_source = "title/description"
                break
    classification_flags = []
    if panic_context.get("artifact_suspected"):
        classification_flags.append("BUCKET_TEXT_ARTIFACT_SUSPECTED")
        failure_type = "Unknown"
        failure_type_source = "suspect_artifact_not_confirmed"
    failure_type = failure_type or "Unknown"
    node_state = str(tag.get("node_state") or record.get("node_state") or "Unknown")
    workload = str(tag.get("triggering_workload") or record.get("triggering_workload") or "Unknown")
    log_index = str(tag.get("available_log_index") or record.get("available_log_index") or "none")
    key = _class_key(failure_type)
    requirement = _requirements().get(key) or _requirements().get("unknown_generic", {})
    suggested_commands = list(requirement.get("ssh_commands") or []) + list(requirement.get("bmc_commands") or [])
    if node_state in _LOST_NODE_STATES:
        suggested_commands = [f"Run after node recovery: {command}" for command in suggested_commands]
    required = []
    profile = requirement.get("pythonsv_profile")
    if profile:
        required.append(f"PythonSV MCA/RAS capture ({profile})")
    if key == "upi_fabric":
        required.extend(["UPI counters", "topology", "MC_STATUS"])
    elif key == "mce_mca":
        required.extend(["MC_STATUS", "MC_ADDR", "MC_MISC", "crashdump/MCA dump"])
    if not required:
        required = ["serial/console log", "BMC/SEL evidence"]
    available = []
    if attachments:
        available.append(f"{attachments} attachment(s)")
    if tag.get("available_log_index"):
        available.append(f"log index: {tag['available_log_index']}")
    if not available:
        available.append("ticket metadata only")
    missing = required if evidence_pct <= 0 else []
    blocked = evidence_pct <= 0
    reason = "missing required evidence" if blocked else ""
    if blocked and node_state.lower() in {"lost", "not_ready", "not ready"}:
        reason = "missing required evidence; node is unavailable"
    if node_state in _LOST_NODE_STATES:
        collection = ("Node unavailable. Prioritize persisted evidence "
                  "(HSDES attachments, Axon, SOL, eventlog, qpool); "
                  "live collection is deferred until node recovery.")
    else:
        collection = "Collect the required artifacts and rerun analysis."
    collection = collection or "Collect the required artifacts and rerun analysis."
    lifecycle = build_artifact_lifecycle(record, evidence_pct, attachments, attachments_fetched,
                                         overrides=artifact_retrieval)
    retrieval_explanation = ""
    log_extractor = next((item for item in lifecycle if item.get("source") == "LOG_EXTRACTOR"), None)
    if log_extractor and log_extractor.get("state") == "ANALYZED_NO_RELEVANT_EVIDENCE":
        retrieval_explanation = "Persisted logs retrieved successfully. No meaningful records found inside the returned log bundle."
    return {
        "failure_type": failure_type, "failure_type_source": failure_type_source or "unknown",
        "classification_flags": classification_flags,
        "workload": workload, "node_state": node_state,
        "available_log_index": log_index,
        "available_evidence": "; ".join(available), "missing_artifacts": missing,
        "required_artifacts": required, "suggested_commands": suggested_commands,
        "rca_block_reason": reason, "suggested_next_collection": collection,
        "artifact_lifecycle": lifecycle, **artifact_summary(lifecycle),
        "retrieval_explanation": retrieval_explanation,
        "rca_blocked": blocked,
    }


def render_evidence_plan(plan: Dict[str, Any]) -> str:
    return (f"Failure Type: {plan['failure_type']}\n"
            f"Workload: {plan['workload']}\n"
            f"Node State: {plan['node_state']}\n"
            f"Available Evidence: {plan['available_evidence']}\n"
            f"Missing Evidence: {', '.join(plan['missing_artifacts']) or 'none identified'}\n"
            f"RCA Block Reason: {plan['rca_block_reason'] or 'not blocked'}\n"
            f"Required Collection Artifacts: {', '.join(plan['required_artifacts']) or 'none mapped'}\n"
            f"Suggested Collection Commands: {', '.join(plan['suggested_commands']) or 'none mapped'}\n"
            f"Suggested Next Collection: {plan['suggested_next_collection']}")