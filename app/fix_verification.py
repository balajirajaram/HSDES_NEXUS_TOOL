"""Rule-based fix-validation investigation over already analyzed HSD results.

This module never changes the normal verdict, confidence, gates, or scoring. It
only builds a separate ``fix_verification`` result from per-ticket analyzer
outputs and the existing comment miner.
"""

import re
from typing import Any, Dict, List, Optional

from .comment_analyzer import analyze_comments

CLASSIFICATIONS = (
    "FIX_INEFFECTIVE",
    "FIX_NOT_APPLIED",
    "NEW_DIFFERENT_ISSUE",
    "TEST_CASE_DEFECT",
    "INSUFFICIENT_EVIDENCE",
)


def _text(result: Dict[str, Any]) -> str:
    target = result.get("target") or {}
    return " ".join(str(target.get(k) or "") for k in ("title", "full_text", "description"))


def _signature(result: Dict[str, Any]) -> Dict[str, str]:
    """Build a comparable signature from already-decoded analyzer output."""
    lf = result.get("log_findings") or {}
    decoded = lf.get("decoded") or {}
    evidence = decoded.get("evidence") or {}
    mca = evidence.get("mc_status") or {}
    fabric = lf.get("fabric") or {}
    if fabric.get("verdict"):
        mechanism = str(fabric.get("verdict"))
    elif mca:
        mechanism = "MACHINE_CHECK_PRESENT"
    else:
        mechanism = "UNKNOWN"
    bank = str(mca.get("bank") or "")
    mcacod = str(mca.get("mcacod") or "")
    mscod = str(mca.get("mscod") or "")
    owning_ip = str(mca.get("bank_unit") or "")
    ierr = decoded.get("ierr_table") or []
    if ierr and not owning_ip:
        owning_ip = str(ierr[0].get("source_unit") or "")
    return {
        "mechanism": mechanism,
        "bank": bank,
        "mcacod": mcacod,
        "mscod": mscod,
        "owning_ip": owning_ip,
    }


def _signature_line(result: Dict[str, Any], signature: Dict[str, str]) -> str:
    target = result.get("target") or {}
    bits = [signature.get("mechanism") or "undecoded"]
    codes = " / ".join(x for x in (signature.get("bank"), signature.get("mcacod"), signature.get("mscod")) if x)
    if codes:
        bits.append(codes)
    if signature.get("owning_ip"):
        bits.append(signature["owning_ip"])
    return f"{target.get('title') or 'no title'} ({'; '.join(bits)})"


def _platform(result: Dict[str, Any]) -> str:
    return str(result.get("family") or result.get("platform") or (result.get("target") or {}).get("family") or "unknown")


def _node(result: Dict[str, Any]) -> str:
    target = result.get("target") or {}
    text = _text(result)
    for key in ("node", "hostname", "host"):
        if target.get(key):
            return str(target[key])
    m = re.search(r"\b(?:node|host|system)\s*[:=]\s*([A-Za-z0-9._-]+)", text, re.I)
    return m.group(1) if m else "not stated"


def _repro(result: Dict[str, Any]) -> str:
    text = _text(result)
    return re.sub(r"\s+", " ", text).strip()[:240] or "not stated"


def _signature_equal(left: Dict[str, str], right: Dict[str, str]) -> bool:
    keys = ("mechanism", "bank", "mcacod", "mscod", "owning_ip")
    return all(left.get(k, "").lower() == right.get(k, "").lower() for k in keys)


def _fix_build_tokens(fix: Dict[str, Any]) -> List[str]:
    text = _text(fix)
    return sorted(set(re.findall(r"\b(?:P\d+|RC\s*[0-9.]+|0x[0-9A-Fa-f]+|\d{4,}[A-Za-z][A-Za-z0-9._-]*)\b", text)))


def _fix_present(current: Dict[str, Any], fix: Dict[str, Any]) -> Optional[bool]:
    """Confirm the fix build/version only when an exact token is available."""
    tokens = _fix_build_tokens(fix)
    if not tokens:
        return None
    current_text = _text(current) + " " + str((current.get("log_findings") or {}).get("combined_log") or "")
    return all(token.lower() in current_text.lower() for token in tokens)


def _setup_problem(current: Dict[str, Any]) -> bool:
    text = _text(current)
    return bool(re.search(r"setup|configuration|environment|wrong\s+(?:build|image|knob)|test\s+(?:setup|harness)|not\s+booted|invalid\s+test", text, re.I))


def _comment_bundle(results: List[tuple[str, Dict[str, Any]]]) -> List[Dict[str, str]]:
    combined: List[Dict[str, str]] = []
    for ticket_id, result in results:
        comments = ((result.get("target") or {}).get("comments_structured") or [])
        for comment in comments:
            item = dict(comment)
            item["author"] = f"HSD {ticket_id} / {item.get('author') or item.get('user') or 'unknown'}"
            combined.append(item)
    return combined


def build_fix_verification(current_id: str, original_id: str, fix_id: str,
                           current: Dict[str, Any], original: Dict[str, Any],
                           fix: Dict[str, Any]) -> Dict[str, Any]:
    """Build the isolated fix-verification assessment or a blocking error."""
    required = (("original", original_id, original), ("fix", fix_id, fix), ("current", current_id, current))
    failures = []
    for label, ticket_id, result in required:
        target = result.get("target") or {}
        if not ticket_id:
            failures.append(f"{label} ticket ID was not provided")
        elif target.get("error"):
            failures.append(f"HSD {ticket_id} ({label}): {target['error']}")
    if failures:
        return {"active": True, "blocked": True, "error": "Fix-Verification Mode stopped: " + "; ".join(failures),
                "classification": None, "missing_tickets": failures}

    original_sig = _signature(original)
    current_sig = _signature(current)
    fix_present = _fix_present(current, fix)
    has_current_evidence = current_sig["mechanism"] != "UNKNOWN"
    same = (original_sig["mechanism"] != "UNKNOWN"
            and current_sig["mechanism"] != "UNKNOWN"
            and _signature_equal(original_sig, current_sig))
    if same and fix_present is True:
        classification = "FIX_INEFFECTIVE"
        basis = ("Rule fired: current decoded signature matches the original across "
                 "mechanism/bank/MCACOD/MSCOD/owning IP, and the fix build/version "
                 "tokens are present in the current environment.")
    elif fix_present is False:
        classification = "FIX_NOT_APPLIED"
        basis = ("Rule fired: the fix ticket's exact build/version tokens were not "
                 "found in the current ticket/log evidence.")
    elif has_current_evidence and not same:
        classification = "NEW_DIFFERENT_ISSUE"
        basis = ("Rule fired: current decoded signature differs from the original: "
                 f"original={original_sig}; current={current_sig}.")
    elif not has_current_evidence and _setup_problem(current):
        classification = "TEST_CASE_DEFECT"
        basis = "Rule fired: current ticket has no valid decoded evidence and contains setup/environment-problem evidence."
    else:
        classification = "INSUFFICIENT_EVIDENCE"
        basis = ("Rule fired: the available decoded fields do not establish signature "
                 "equality/difference and fix presence is not confirmed.")

    tried = (current.get("comment_findings") or {}).get("tried") or []
    combined_comments = _comment_bundle([(original_id, original), (fix_id, fix), (current_id, current)])
    combined = analyze_comments(combined_comments) if combined_comments else None
    action = {
        "FIX_INEFFECTIVE": "Reopen the fix investigation against the same mechanism and verify the fix on the failing build.",
        "FIX_NOT_APPLIED": "Verify and install the fix target build/version before treating the test as a fix failure.",
        "NEW_DIFFERENT_ISSUE": "Keep the fix ticket closed for this mechanism and investigate the current signature as a separate issue.",
        "TEST_CASE_DEFECT": "Correct the test setup/environment and rerun before judging the fix.",
        "INSUFFICIENT_EVIDENCE": "Collect valid decoded evidence and exact build/version provenance before classifying.",
    }[classification]
    comparison = []
    for label, ticket_id, result, sig in (("Original Issue", original_id, original, original_sig),
                                          ("Fix", fix_id, fix, _signature(fix)),
                                          ("This Ticket", current_id, current, current_sig)):
        comparison.append({"ticket": label, "hsd_id": ticket_id,
                           "failure_signature": _signature_line(result, sig),
                           "platform": _platform(result), "bank_mcacod_mscod": " / ".join(x for x in (sig["bank"], sig["mcacod"], sig["mscod"]) if x) or "not decoded",
                           "node": _node(result), "reproduction_conditions": _repro(result)})
    return {"active": True, "blocked": False, "classification": classification,
            "basis": basis, "recommended_next_action": action,
            "original_issue_id": original_id, "fix_id": fix_id, "current_id": current_id,
            "original_signature": original_sig, "current_signature": current_sig,
            "fix_present": fix_present, "comparison": comparison,
            "tried": tried, "combined_comment_findings": combined,
            "combined_comments_count": len(combined_comments)}


def render_fix_verification(assessment: Dict[str, Any]) -> List[str]:
    if not assessment.get("active"):
        return []
    lines = ["## Fix-Verification Assessment", ""]
    if assessment.get("blocked"):
        lines += [f"**{assessment.get('error', 'Fix-Verification Mode stopped.')}**", ""]
        return lines
    rows = assessment.get("comparison") or []
    lines += [f"Original Issue: **{assessment['original_issue_id']}** -- {rows[0]['failure_signature']}",
              f"Fix: **{assessment['fix_id']}** -- {rows[1]['failure_signature']}",
              f"This Ticket: **{assessment['current_id']}** -- {rows[2]['failure_signature']}", "",
              "### Comparison Table", "",
              "| Ticket | Failure signature | Platform | Bank/MCACOD-MSCOD | Node | Reproduction conditions |",
              "|--------|-------------------|----------|-------------------|------|------------------------|"]
    for row in rows:
        lines.append("| " + " | ".join(str(row[k]).replace("|", "/") for k in ("ticket", "failure_signature", "platform", "bank_mcacod_mscod", "node", "reproduction_conditions")) + " |")
    lines += ["", f"**Classification:** `{assessment['classification']}`", "",
              f"**Basis for classification:** {assessment['basis']}", "",
              f"**Recommended Next Action:** {assessment['recommended_next_action']}", ""]
    if assessment.get("tried"):
        lines += ["### Already Attempted (current ticket)", ""]
        lines += [f"{i}. {item}" for i, item in enumerate(assessment["tried"], 1)]
        lines.append("")
    if assessment.get("combined_comment_findings"):
        lines += [f"Combined comment thread: {assessment['combined_comments_count']} comment(s) mined; comment claims remain Tier-3 and do not contribute confidence.", ""]
    return lines
