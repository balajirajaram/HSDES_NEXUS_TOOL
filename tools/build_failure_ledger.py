"""Build the 48-case finalization failure ledger (CSV + MD).

Reproduces the offline fixture benchmark scoring per case (no network, no writes)
and classifies the FIRST incorrect pipeline stage. Reporting/analysis only — it
never changes labels, thresholds, or scoring logic.

Run: python -m tools.build_failure_ledger
"""

from __future__ import annotations

import asyncio
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.rca_benchmark import (  # noqa: E402
    _load_cases, _fixture_machine_input, _match, _optional_match, _normalized_match,
)
from app.analyzer import (  # noqa: E402
    analyze, extract_ownership, resolve_canonical_rca, normalize_owner_group,
    _ierr_has_source, _has_decoded_machine_evidence,
)

OUT_CSV = ROOT / "audit_outputs" / "finalization_failure_ledger.csv"
OUT_MD = ROOT / "audit_outputs" / "finalization_failure_ledger.md"


def _na(value: Any) -> str:
    if value is None or value == "":
        return "N/A"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _match_flag(expected: Any, predicted: Any) -> str:
    r = _optional_match(expected, predicted)
    return "N/A" if r is None else ("True" if r else "False")


def _classify(row: Dict[str, Any]) -> str:
    """First incorrect pipeline stage (Phase F categories), upstream-first.

    Reporting-IP is the same decoded bank-unit quantity as the owner, so an
    owner-family / owner-literal mismatch is reported before a reporting-IP
    literal mismatch; otherwise a format-only reporting-IP difference would mask
    the genuine wrong-owner-family signal."""
    if row["evidence_blocked"]:
        return "INSUFFICIENT_EVIDENCE"
    if not row["named_owner"]:
        return row.get("outcome_bucket") or "NO_OWNERSHIP_SIGNAL"
    # Named owner: earliest wrong labeled stage, decode upstream-first.
    if row["bank_match"] == "False":
        return "BANK_DECODE_FAILURE"
    if row["mcacod_match"] == "False":
        return "MCACOD_DECODE_FAILURE"
    if row["mscod_match"] == "False":
        return "MSCOD_DECODE_FAILURE"
    if row["decoder_match"] == "False":
        return "DECODER_FAILURE"
    if row["normalized_owner_match"] == "False":
        return "WRONG_OWNER_FAMILY"
    if row["strict_owner_match"] == "False":
        return "OWNER_LITERAL_NORMALIZATION_ONLY"
    if row["reporting_ip_match"] == "False":
        return "REPORTING_IP_FAILURE"
    if row["first_error_match"] == "False":
        return "FIRST_ERROR_TIMELINE_FAILURE"
    return "PASS"


async def _one(case: Dict[str, Any]) -> Dict[str, Any]:
    cid = str(case.get("hsd_id") or "")
    target, log_text, evsrc = _fixture_machine_input(case)
    expected_owner = (case.get("expected_owner") or "").strip()
    base = {
        "case_id": cid,
        "source_hsd": _na(case.get("hsd_id")),
        "platform": _na(case.get("platform")),
        "golden_validation_level": _na(case.get("validation_level")),
        "expected_owner": _na(expected_owner),
        "expected_owner_family": _na(normalize_owner_group(expected_owner)) if expected_owner else "N/A",
        "reporting_ip_expected": _na(case.get("expected_reporting_ip")),
        "bank_expected": _na(case.get("expected_bank")),
        "mcacod_expected": _na(case.get("expected_mcacod")),
        "mscod_expected": _na(case.get("expected_mscod")),
        "decoder_expected": _na(case.get("expected_decoder_state")),
        "expected_first_error": _na(case.get("expected_first_error")),
    }
    if target is None:
        base.update({
            "predicted_owner": "N/A", "strict_owner_match": "N/A",
            "normalized_owner_family": "N/A", "normalized_owner_match": "N/A",
            "reporting_ip_predicted": "N/A", "reporting_ip_match": "N/A",
            "bank_predicted": "N/A", "bank_match": "N/A",
            "mcacod_predicted": "N/A", "mcacod_match": "N/A",
            "mscod_predicted": "N/A", "mscod_match": "N/A",
            "decoder_predicted": "N/A", "decoder_match": "N/A",
            "predicted_first_error": "N/A", "first_error_match": "N/A",
            "evidence_blocked": True, "named_owner": False, "verdict": "INSUFFICIENT_EVIDENCE",
            "machine_evidence_count": 0, "historical_guidance_present": False,
            "mcp_guidance_present": False, "core_rca_pass": False,
            "outcome_bucket": "INSUFFICIENT_EVIDENCE",
        })
        base["failure_category"] = "INSUFFICIENT_EVIDENCE"
        base["first_failing_pipeline_stage"] = "evidence_intake"
        base["recommended_fix_area"] = "fixture/evidence availability"
        base["notes"] = "No title/description/log_text/machine_evidence in fixture."
        return base

    result = await analyze(cid, f"RCA benchmark: {case.get('notes', '')}",
                           log_text=log_text, fetch_attachments=False,
                           target_override=target, offline_mode=True)
    own = extract_ownership(result)
    canon = resolve_canonical_rca(result)
    lf = result.get("log_findings") or {}
    decoded = lf.get("decoded") or {}
    ev = decoded.get("evidence") or {}
    mcs = ev.get("mc_status") or {}
    ierr = [r for r in (decoded.get("ierr_table") or []) if _ierr_has_source(r)]
    predicted_fe = (ierr[0].get("source_unit") if ierr else "") or ""

    mec = 0
    if mcs.get("status"):
        mec += 1
    if mcs.get("bank_unit") or (mcs.get("bank") not in (None, "")):
        mec += 1
    if ierr:
        mec += 1
    if (decoded.get("post") or {}).get("codes"):
        mec += 1
    if (decoded.get("bios") or {}).get("count"):
        mec += 1

    recall = result.get("kb_recall") or {}
    hist_present = bool(recall.get("confidence") in ("High", "Medium") or recall.get("matches"))
    mcp_present = bool(result.get("mcp_sources"))

    predicted_owner = own.get("owning_ip") or ""
    named = bool(predicted_owner)
    strict_owner = (_match(expected_owner, predicted_owner) if expected_owner else None)
    norm_owner = (_normalized_match(expected_owner, predicted_owner) if expected_owner else None)

    base.update({
        "predicted_owner": _na(predicted_owner),
        "strict_owner_match": "N/A" if strict_owner is None else str(strict_owner),
        "normalized_owner_family": _na(normalize_owner_group(predicted_owner)) if predicted_owner else "N/A",
        "normalized_owner_match": "N/A" if norm_owner is None else str(norm_owner),
        "reporting_ip_predicted": _na(own.get("reporting_ip")),
        "reporting_ip_match": _match_flag(case.get("expected_reporting_ip"), own.get("reporting_ip")),
        "bank_predicted": _na(own.get("bank")),
        "bank_match": _match_flag(case.get("expected_bank"), own.get("bank")),
        "mcacod_predicted": _na(own.get("mcacod")),
        "mcacod_match": _match_flag(case.get("expected_mcacod"), own.get("mcacod")),
        "mscod_predicted": _na(own.get("mscod")),
        "mscod_match": _match_flag(case.get("expected_mscod"), own.get("mscod")),
        "decoder_predicted": _na(own.get("decoder_state")),
        "decoder_match": _match_flag(case.get("expected_decoder_state"), own.get("decoder_state")),
        "predicted_first_error": _na(predicted_fe),
        "first_error_match": ("N/A" if not case.get("expected_first_error")
                              else str(_match(case.get("expected_first_error"), predicted_fe))),
        "evidence_blocked": not _has_decoded_machine_evidence(lf) and int(lf.get("lines_scanned") or 0) == 0,
        "named_owner": named,
        "verdict": _na(own.get("verdict")),
        "machine_evidence_count": mec,
        "historical_guidance_present": hist_present,
        "mcp_guidance_present": mcp_present,
        "core_rca_pass": bool(norm_owner is not False
                              and _match_flag(case.get("expected_reporting_ip"), own.get("reporting_ip")) != "False"
                              and _match_flag(case.get("expected_bank"), own.get("bank")) != "False"
                              and _match_flag(case.get("expected_mcacod"), own.get("mcacod")) != "False"
                              and _match_flag(case.get("expected_mscod"), own.get("mscod")) != "False"
                              and _match_flag(case.get("expected_decoder_state"), own.get("decoder_state")) != "False"),
        "outcome_bucket": "ACTIONABLE" if named else "NO_OWNERSHIP_SIGNAL",
    })
    # Refine non-actionable bucket like the benchmark does.
    if not named:
        bank_units = ev.get("bank_units") or {}
        mc_status = (mcs.get("status") or "")
        if bank_units:
            base["outcome_bucket"] = "NO_BANK_PROVENANCE"
        elif mc_status and mc_status.lower() not in {"0x0", "0"}:
            base["outcome_bucket"] = "NO_BANK_PROVENANCE"
        else:
            base["outcome_bucket"] = "NO_OWNERSHIP_SIGNAL"

    base["failure_category"] = _classify(base)
    stage_map = {
        "INSUFFICIENT_EVIDENCE": "evidence_intake",
        "NO_OWNERSHIP_SIGNAL": "evidence_decode",
        "NO_BANK_PROVENANCE": "bank_provenance",
        "BANK_DECODE_FAILURE": "bank_decode",
        "MCACOD_DECODE_FAILURE": "mcacod_decode",
        "MSCOD_DECODE_FAILURE": "mscod_decode",
        "DECODER_FAILURE": "decoder",
        "REPORTING_IP_FAILURE": "reporting_ip",
        "WRONG_OWNER_FAMILY": "owner_mapping",
        "OWNER_LITERAL_NORMALIZATION_ONLY": "owner_literal_format",
        "FIRST_ERROR_TIMELINE_FAILURE": "first_error_timeline",
        "PASS": "none",
    }
    base["first_failing_pipeline_stage"] = stage_map.get(base["failure_category"], "unknown")
    fix_map = {
        "BANK_DECODE_FAILURE": "bank->IP map (app/decoders bank tables)",
        "WRONG_OWNER_FAMILY": "ownership resolution / bank-unit map",
        "OWNER_LITERAL_NORMALIZATION_ONLY": "benchmark normalization only (no code fix needed)",
        "MCACOD_DECODE_FAILURE": "MCACOD decode table",
        "MSCOD_DECODE_FAILURE": "MSCOD decode table",
        "DECODER_FAILURE": "decoder ambiguity handling",
        "REPORTING_IP_FAILURE": "reporting-IP extraction",
        "FIRST_ERROR_TIMELINE_FAILURE": "first-error timeline engine",
        "NO_BANK_PROVENANCE": "bank provenance extraction",
        "NO_OWNERSHIP_SIGNAL": "evidence decode / fixture",
        "INSUFFICIENT_EVIDENCE": "fixture/evidence availability",
        "PASS": "none",
    }
    base["recommended_fix_area"] = fix_map.get(base["failure_category"], "review")
    note = []
    if base["failure_category"] == "OWNER_LITERAL_NORMALIZATION_ONLY":
        note.append("Owner family correct; strict literal string differs.")
    if case.get("notes"):
        note.append(str(case["notes"])[:160])
    base["notes"] = " | ".join(note) if note else "N/A"
    return base


FIELDS = [
    "case_id", "source_hsd", "platform", "golden_validation_level",
    "expected_owner", "predicted_owner", "strict_owner_match",
    "normalized_owner_family", "expected_owner_family", "normalized_owner_match",
    "reporting_ip_expected", "reporting_ip_predicted", "reporting_ip_match",
    "bank_expected", "bank_predicted", "bank_match",
    "mcacod_expected", "mcacod_predicted", "mcacod_match",
    "mscod_expected", "mscod_predicted", "mscod_match",
    "decoder_expected", "decoder_predicted", "decoder_match",
    "expected_first_error", "predicted_first_error", "first_error_match",
    "evidence_blocked", "named_owner", "verdict", "machine_evidence_count",
    "historical_guidance_present", "mcp_guidance_present", "core_rca_pass",
    "first_failing_pipeline_stage", "failure_category", "recommended_fix_area", "notes",
]


async def main() -> int:
    cases = _load_cases(ROOT / "golden_cases")
    rows: List[Dict[str, Any]] = []
    for case in cases:
        rows.append(await _one(case))
    rows.sort(key=lambda r: (r["platform"], r["case_id"]))

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    from collections import Counter
    cat = Counter(r["failure_category"] for r in rows)
    actionable = sum(1 for r in rows if r["named_owner"])
    norm_ok = sum(1 for r in rows if r["normalized_owner_match"] == "True")
    strict_ok = sum(1 for r in rows if r["strict_owner_match"] == "True")
    core = sum(1 for r in rows if r["core_rca_pass"])
    blocked = sum(1 for r in rows if r["evidence_blocked"])
    wrong_family = sum(1 for r in rows if r["normalized_owner_match"] == "False")
    norm_only = sum(1 for r in rows if r["failure_category"] == "OWNER_LITERAL_NORMALIZATION_ONLY")

    lines = [
        "# NEXUS Finalization — 48-Case Failure Ledger",
        "",
        "_Generated by `tools/build_failure_ledger.py` (offline fixture benchmark; no network,",
        "no writes). Labels, thresholds, and scoring were not modified._",
        "",
        "## Summary",
        "",
        f"- Total cases: {len(rows)}",
        f"- Actionable (named owner): {actionable}",
        f"- Normalized owner-family correct: {norm_ok}",
        f"- Strict owner correct: {strict_ok}",
        f"- Core RCA pass: {core}",
        f"- Evidence-blocked: {blocked}",
        f"- Normalization-only mismatches: {norm_only}",
        f"- Genuine wrong owner-family (named owner, normalized-wrong): "
        f"{sum(1 for r in rows if r['named_owner'] and r['normalized_owner_match'] == 'False')}",
        "",
        "## Failure categories",
        "",
        "| Category | Count |",
        "|---|---:|",
    ]
    for category, count in cat.most_common():
        lines.append(f"| {category} | {count} |")
    lines += ["", "## Per-case ledger", "",
              "| Case | Platform | Val.Lvl | Exp owner | Pred owner | NormFam OK | Bank OK | MCACOD OK | First-err OK | Evid-blocked | Core pass | Category |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| {case_id} | {platform} | {lvl} | {eo} | {po} | {nf} | {bk} | {mc} | {fe} | {eb} | {cp} | {cat} |".format(
            case_id=r["case_id"], platform=r["platform"],
            lvl=str(r["golden_validation_level"]).replace("LEVEL_", "L").replace("_REPRODUCED", "").replace("_FIX_VALIDATED", "FV"),
            eo=r["expected_owner"], po=r["predicted_owner"], nf=r["normalized_owner_match"],
            bk=r["bank_match"], mc=r["mcacod_match"], fe=r["first_error_match"],
            eb=r["evidence_blocked"], cp=r["core_rca_pass"], cat=r["failure_category"]))
    lines += ["", f"Full detail with all fields: `{OUT_CSV.name}`.", ""]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Ledger written: {OUT_CSV} ({len(rows)} cases)")
    print("Categories: " + ", ".join(f"{k}={v}" for k, v in cat.most_common()))
    print(f"actionable={actionable} norm_ok={norm_ok} strict_ok={strict_ok} core={core} blocked={blocked}")
    _consistency_checks(rows, cat)
    return 0


_PRIMARY_CATEGORIES = {
    "OWNER_LITERAL_NORMALIZATION_ONLY", "NO_OWNERSHIP_SIGNAL", "WRONG_OWNER_FAMILY",
    "FIRST_ERROR_TIMELINE_FAILURE", "INSUFFICIENT_EVIDENCE", "NO_BANK_PROVENANCE",
    "MCACOD_DECODE_FAILURE", "MSCOD_DECODE_FAILURE", "DECODER_FAILURE",
    "REPORTING_IP_FAILURE", "BANK_DECODE_FAILURE", "GOLDEN_LABEL_QUESTION",
    "FIXTURE_LIMITATION", "OTHER", "PASS",
}


def _consistency_checks(rows: List[Dict[str, Any]], cat) -> None:
    """Fail-loud invariants: exactly 48 rows, one primary category per row, all
    categories known, summary counts equal CSV counts, denominators documented."""
    problems = []
    if len(rows) != 48:
        problems.append(f"row count {len(rows)} != 48")
    # Each row has exactly one primary category drawn from the allowed set.
    for r in rows:
        if r["failure_category"] not in _PRIMARY_CATEGORIES:
            problems.append(f"{r['case_id']}: unknown category {r['failure_category']}")
    if sum(cat.values()) != len(rows):
        problems.append("category counts do not sum to row count")
    # Required fields present on every row.
    for r in rows:
        for f in FIELDS:
            if f not in r:
                problems.append(f"{r['case_id']}: missing field {f}")
    # Documented denominators (actionable = named owner).
    actionable = [r for r in rows if r["named_owner"]]
    norm_ok = sum(1 for r in actionable if r["normalized_owner_match"] == "True")
    norm_wrong = sum(1 for r in actionable if r["normalized_owner_match"] == "False")
    strict_ok = sum(1 for r in actionable if r["strict_owner_match"] == "True")
    strict_wrong = sum(1 for r in actionable if r["strict_owner_match"] == "False")
    print("CONSISTENCY: denominators -> "
          f"actionable={len(actionable)}; normalized {norm_ok} correct + {norm_wrong} wrong = {norm_ok + norm_wrong}; "
          f"strict {strict_ok} correct + {strict_wrong} wrong = {strict_ok + strict_wrong}")
    print("CONSISTENCY: " + ("PASS" if not problems else "FAIL -> " + "; ".join(problems)))
    if problems:
        raise SystemExit("ledger consistency checks failed")



if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
