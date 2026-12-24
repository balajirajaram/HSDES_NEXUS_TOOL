"""Reporting-only evidence separation for the HSD investigation standard."""

from __future__ import annotations

from typing import Any, Dict, List


def render_evidence_structure(target: Dict[str, Any], log_findings: Dict[str, Any],
                              comment_findings: Dict[str, Any]) -> str:
    """Render explicit evidence classes without changing analysis decisions."""
    decoded = (log_findings or {}).get("decoded") or {}
    evidence = decoded.get("evidence") or {}
    mcs = evidence.get("mc_status") or {}
    timeline = (log_findings or {}).get("timeline") or []
    observed: List[str] = []
    documented: List[str] = []
    assumptions: List[str] = []
    hypotheses: List[str] = []
    if mcs.get("status"):
        observed.append(f"MCA bank {mcs.get('bank', '?')} ({mcs.get('bank_unit', 'unknown')}) status `{mcs['status']}`.")
    if timeline:
        first = timeline[0]
        observed.append(f"Timestamped log sequence begins with {first.get('label', 'an event')}"
                        + (f" at `{first['ts']}`." if first.get("ts") else "."))
    if target.get("title"):
        documented.append("Ticket title and description state the reported symptom.")
    if comment_findings and comment_findings.get("root_cause"):
        hypotheses.append("Comment-thread root-cause statement is a human claim pending independent confirmation.")
    if not evidence.get("mc_addr"):
        assumptions.append("Origin attribution is incomplete because MC_ADDR/source-path evidence was not captured.")
    if not observed:
        observed.append("No raw MCA/register evidence was captured in the supplied artifacts.")
    if not documented:
        documented.append("No explicit product requirement or specification excerpt was available in the supplied artifacts.")
    if not hypotheses:
        hypotheses.append("The leading RCA remains a working hypothesis derived from the report evidence.")
    if not assumptions:
        assumptions.append("No additional report-level assumption was identified.")
    groups = (("Observed Facts", observed), ("Documented Behavior", documented),
              ("Assumptions", assumptions), ("Hypotheses", hypotheses))
    lines = ["## Evidence Classification"]
    for label, values in groups:
        lines.append(f"- **{label}:**")
        lines.extend(f"  - {value}" for value in values)
    return "\n".join(lines)


def render_divergence_and_claim_confidence(log_findings: Dict[str, Any]) -> str:
    """Describe earliest demonstrated divergence and claim confidence qualitatively."""
    decoded = (log_findings or {}).get("decoded") or {}
    evidence = decoded.get("evidence") or {}
    mcs = evidence.get("mc_status") or {}
    timeline = (log_findings or {}).get("timeline") or []
    injection = (log_findings or {}).get("injection") or {}
    first = next((event for event in timeline if event.get("severity") in ("error", "fatal")), None)
    lines = ["## Expected vs Actual Behavior"]
    if injection.get("injection_detected"):
        lines.append("- **Expected:** injected error follows the configured RAS recovery behavior.")
        lines.append("- **Actual:** see Error Injection & RAS Recovery Analysis for the observed recovery result.")
    else:
        lines.append("- **Expected:** workload and platform complete without an uncontained machine check, reset, or hang.")
        lines.append("- **Actual:** " + (f"{mcs.get('bank_unit', 'A machine-check')} reported `{mcs.get('status')}`."
                                        if mcs.get("status") else "No decoded machine evidence captured."))
    lines.append("\n## Earliest Demonstrated Divergence")
    if first:
        lines.append(f"- **Earliest demonstrated divergence:** {first.get('label')}"
                     + (f" at `{first['ts']}`" if first.get("ts") else "")
                     + ". This is the earliest matching event in supplied evidence, not an asserted hardware origin.")
    else:
        lines.append("- No timestamped divergence was captured; the final symptom must not be treated as the initiating event.")
    lines.append("\n## Claim Confidence")
    locality = "HIGH" if mcs.get("status") and mcs.get("bank_unit") else "LOW"
    trigger = "MEDIUM" if first else "LOW"
    mechanism = "MEDIUM" if mcs.get("decode") else "LOW"
    linkage = "LOW" if not evidence.get("mc_addr") else "MEDIUM"
    lines.extend([
        f"- **Failure locality:** {locality} — based on decoded reporting evidence.",
        f"- **Trigger:** {trigger} — based on the supplied chronological evidence.",
        f"- **Mechanism:** {mechanism} — based on decode, not a confirmed origin claim.",
        f"- **Causal linkage:** {linkage} — requires same-occurrence first-fault/source-path evidence.",
    ])
    return "\n".join(lines)