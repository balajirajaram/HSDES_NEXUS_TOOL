"""JSON-driven, reporting-only falsification checks for RCA hypotheses."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional


_RULES_PATH = Path(__file__).with_name("knowledge") / "falsification_rules.json"


def load_rules() -> Dict[str, Dict[str, str]]:
    """Load the versioned falsification registry without importing analyzer code."""
    with _RULES_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def _norm_ip(value: Any) -> str:
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())


def infer_hypothesis_class(leading_hypothesis: str, context: Dict[str, Any]) -> Optional[str]:
    """Choose only a rule evidenced by the supplied, already-decoded report context."""
    explicit = context.get("hypothesis_class")
    if explicit:
        return str(explicit)
    injection = context.get("injection") or {}
    cross_run = context.get("cross_run") or {}
    first_error = context.get("first_error") or {}
    reporting_ip = context.get("reporting_ip") or ""
    leading = str(leading_hypothesis or "").lower()
    if injection.get("injection_detected"):
        return "injected_error_is_the_failure"
    if first_error.get("source_unit") and reporting_ip:
        return "reporting_bank_is_origin"
    if cross_run.get("persistence_desc") or "reseat" in leading or "contact" in leading:
        return "seating_or_contact_issue"
    if "spontaneous" in leading:
        return "spontaneous_hardware_failure"
    if "component" in leading or "fault in" in leading:
        return "single_component_defect"
    return None


def evaluate_falsification(leading_hypothesis: str, context: Dict[str, Any]) -> Dict[str, str]:
    """Evaluate a leading hypothesis without affecting analysis confidence or verdicts."""
    rule_class = infer_hypothesis_class(leading_hypothesis, context)
    rule = load_rules().get(rule_class or "")
    if not rule:
        return {
            "hypothesis_class": rule_class or "unknown",
            "status": "UNTESTED",
            "prediction": "no falsification rule defined for this hypothesis class",
            "disproof": "no falsification rule defined for this hypothesis class",
            "command": "",
        }

    injection = context.get("injection") or {}
    correlation = context.get("injection_correlation") or {}
    cross_run = context.get("cross_run") or {}
    first_error = context.get("first_error") or {}
    reporting_ip = context.get("reporting_ip") or ""
    text = str(context.get("text") or "").lower()
    status = "UNTESTED"
    observation = "The predicted evidence was not captured."

    if rule_class == "reporting_bank_is_origin":
        source = first_error.get("source_unit") or ""
        if source and reporting_ip:
            if _norm_ip(source) == _norm_ip(reporting_ip):
                status = "CONFIRMED_PRESENT"
                observation = f"First-error source {source} matches reporting bank {reporting_ip}."
            else:
                status = "FALSIFIED"
                observation = f"First-error source {source} differs from reporting bank {reporting_ip}."
    elif rule_class == "injected_error_is_the_failure":
        correlation_state = str(correlation.get("state") or correlation.get("verdict") or "").upper()
        if cross_run.get("repeat_channel_desc"):
            status = "FALSIFIED"
            observation = "The same channel failed at different addresses across runs."
        elif correlation_state == "MATCHES_EXPECTED":
            status = "CONFIRMED_PRESENT"
            observation = "The per-run failing address matches the injected address."
        elif correlation_state in {"SPONTANEOUS_ERROR_SEPARATE_FROM_INJECTION", "MISMATCH"}:
            status = "FALSIFIED"
            observation = "The failing address does not match the injected address in the same run."
    elif rule_class == "seating_or_contact_issue":
        if cross_run.get("persistence_desc"):
            status = "FALSIFIED"
            observation = "The failure recurred after the documented reseat/intervention."
        elif "reseat" in text and "failed" not in text:
            status = "CONFIRMED_PRESENT"
            observation = "A documented reseat was followed by no recorded recurrence."
    elif rule_class == "single_component_defect":
        if "failure follows ppin" in text or "tracked across swaps" in text:
            status = "CONFIRMED_PRESENT"
            observation = "Swap evidence shows the failure follows the component."
        elif "stays with the slot" in text or "stays with the socket" in text:
            status = "FALSIFIED"
            observation = "Swap evidence shows the failure stays with the slot/socket."
    elif rule_class == "spontaneous_hardware_failure":
        if injection.get("injection_detected") or "apei einj" in text or "fisher" in text:
            status = "FALSIFIED"
            observation = "Deliberate error-injection markers are present."
        elif context.get("lines_scanned"):
            status = "CONFIRMED_PRESENT"
            observation = "No deliberate error-injection markers were found in scanned evidence."

    return {
        "hypothesis_class": rule_class,
        "status": status,
        "prediction": rule["prediction"],
        "disproof": rule["disproof"],
        "command": rule["command"],
        "observation": observation,
    }


def render_falsification_test(leading_hypothesis: str, context: Dict[str, Any]) -> str:
    """Render the falsification section for the richer report format."""
    result = evaluate_falsification(leading_hypothesis, context)
    lines = ["## Falsification Test"]
    if result["prediction"].startswith("no falsification rule"):
        lines.append("- no falsification rule defined for this hypothesis class")
        return "\n".join(lines)
    lines.extend([
        f"- **Hypothesis class:** `{result['hypothesis_class']}`",
        f"- **FALSIFYING PREDICTION:** If {leading_hypothesis}, we would expect to observe {result['prediction']}.",
        f"- **TEST STATUS:** **{result['status']}** — {result['observation']}",
        f"- **WHAT WOULD DISPROVE IT:** {result['disproof']}.",
    ])
    if result["status"] == "UNTESTED":
        lines.append(f"- **Command to obtain it:** `{result['command']}`")
    return "\n".join(lines)