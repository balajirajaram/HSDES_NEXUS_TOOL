"""Cross-ticket fix-validation reasoning.

When a validation test written for a fix fails, the real question is not "what is
broken" but: did the fix fail (still the original mechanism), was the fix simply
not present in the build, or is this a *different* failure the fix never covered?
This module encodes that four-way call the way a debug engineer reasons it, from
the original mechanism, whether the fix was present, and the current run's decoded
failure mechanism.

Pure / deterministic; no LLM.
"""

from typing import Any, Dict, List, Optional

# Fabric verdicts (from fabric_scope) mapped to a stable mechanism identity so an
# original bug and a new failure can be compared like-for-like.
_MECHANISM = {
    "UPI_CREDIT_STARVATION": "upi_credit_starvation",
    "COHERENCE_FABRIC_CONGESTION": "cha_tor_congestion",
    "MACHINE_CHECK_PRESENT": "machine_check",
    "FABRIC_HEALTHY": "healthy",
    "INSUFFICIENT": "unknown",
}

VERDICTS = (
    "FIX_INEFFECTIVE",     # same mechanism recurred, fix was present
    "FIX_NOT_APPLIED",     # same mechanism, fix absent from the failing build
    "NEW_DIFFERENT_ISSUE",  # a different mechanism than the original bug
    "TEST_CASE_DEFECT",    # no real hardware failure reproduced
    "INSUFFICIENT_EVIDENCE",
)


def classify_fix_validation(
    original_mechanism: str,
    failure_fabric: Optional[Dict[str, Any]],
    fix_present: Optional[bool],
    reproduced: Optional[bool] = True,
) -> Dict[str, Any]:
    """Return the four-way fix-validation verdict with grounded reasoning.

    - ``original_mechanism``: mechanism identity of the original bug (a fabric
      verdict like 'UPI_CREDIT_STARVATION' or its mechanism id).
    - ``failure_fabric``: fabric_scope.assess() output of the failing run.
    - ``fix_present``: True/False/None — was the fix confirmed in the failing build?
    - ``reproduced``: did a real hardware failure occur (vs a test-harness issue)?
    """
    orig = _MECHANISM.get(original_mechanism, original_mechanism)
    fab = failure_fabric or {}
    cur_verdict = fab.get("verdict") or "INSUFFICIENT"
    cur = _MECHANISM.get(cur_verdict, "unknown")

    reasons: List[str] = []

    if reproduced is False:
        return {
            "verdict": "TEST_CASE_DEFECT",
            "confidence": "medium",
            "reasons": ["No real hardware failure reproduced — the test setup/"
                        "assertion is the likely fault, not the fix or the bug."],
            "original_mechanism": orig, "current_mechanism": cur,
        }

    if cur == "unknown":
        return {
            "verdict": "INSUFFICIENT_EVIDENCE",
            "confidence": "low",
            "reasons": ["Current failure mechanism could not be decoded — cannot "
                        "distinguish fix-ineffective vs new issue. Capture the "
                        "discriminating registers (e.g. baseline with fix off)."],
            "original_mechanism": orig, "current_mechanism": cur,
        }

    same_mechanism = (cur == orig)

    if same_mechanism:
        if fix_present is False:
            verdict = "FIX_NOT_APPLIED"
            reasons.append(
                f"Same mechanism as the original ({orig}) and the fix is NOT "
                "present in the failing build — the test failed because the fix "
                "was never exercised.")
            conf = "high"
        else:
            verdict = "FIX_INEFFECTIVE"
            reasons.append(
                f"Same mechanism as the original ({orig}) recurs"
                + (" with the fix confirmed present" if fix_present else "")
                + " — the fix did not resolve the original failure.")
            conf = "high" if fix_present else "medium"
    else:
        verdict = "NEW_DIFFERENT_ISSUE"
        reasons.append(
            f"Current failure is `{cur}`, not the original `{orig}` — a different "
            "mechanism the fix never targeted.")
        if fix_present:
            reasons.append(
                "Fix confirmed present, so 'fix not applied' is ruled out; the "
                "original mechanism is absent, so 'fix ineffective' is ruled out.")
        conf = "high" if fix_present is not None else "medium"

    # Ground it in the current fabric read.
    for line in fab.get("narrative", [])[:3]:
        reasons.append(line)

    return {
        "verdict": verdict, "confidence": conf, "reasons": reasons,
        "original_mechanism": orig, "current_mechanism": cur,
        "fix_present": fix_present,
    }


def render_fix_validation(fv: Optional[Dict[str, Any]]) -> List[str]:
    """Markdown lines for the fix-validation verdict (engineer voice)."""
    if not fv:
        return []
    L: List[str] = ["## Fix-Validation Verdict", ""]
    L.append(f"**{fv['verdict']}** (confidence: {fv['confidence']})")
    L.append("")
    L.append(f"- Original mechanism: `{fv['original_mechanism']}`")
    L.append(f"- This run's mechanism: `{fv['current_mechanism']}`")
    if fv.get("fix_present") is not None:
        L.append(f"- Fix present in build: {fv['fix_present']}")
    L.append("")
    for r in fv.get("reasons", []):
        L.append(f"- {r}")
    L.append("")
    return L
