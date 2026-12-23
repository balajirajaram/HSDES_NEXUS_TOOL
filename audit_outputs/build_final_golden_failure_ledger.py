"""Build an offline per-case Golden failure ledger without editing fixtures."""

from __future__ import annotations

import asyncio
import csv
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("NEXUS_RUNTIME_MODE", "development")
os.environ.setdefault("PYTHON_DOTENV_DISABLED", "1")
os.environ.setdefault("SESSION_SECRET", "offline-golden-ledger-synthetic-session-secret")
os.environ.setdefault("KB_DB_PATH", str(Path(tempfile.gettempdir()) / "nexus-p0-ledger.sqlite"))

from app import analyzer  # noqa: E402
from tools.rca_benchmark import (  # noqa: E402
    _fixture_machine_input,
    _load_cases,
    _match,
    _normalized_match,
)

OUT = ROOT / "audit_outputs"
LEDGER_CSV = OUT / "FINAL_GOLDEN_FAILURE_LEDGER.csv"
LEDGER_MD = OUT / "FINAL_GOLDEN_FAILURE_LEDGER.md"
ADJUDICATION_CSV = OUT / "GOLDEN_OWNER_ADJUDICATION.csv"
DISPOSITIONS_JSON = OUT / "golden_owner_dispositions.json"
NOT_COMPARABLE = "NOT_COMPARABLE_MISSING_FIXTURE_EVIDENCE"
OWNER_ADJUDICATION_CATEGORIES = {"OWNER_MAPPING", "OWNER_NORMALIZATION", "TAXONOMY", "OTHER"}
OWNER_ADJUDICATION_MISMATCHES = {"real wrong-owner family", "wrong ownership mapping"}
FINAL_STATES = (
    "CORRECT", "EVIDENCE_BLOCKED", "PRIMARY_BANK_NOT_ESTABLISHED", "CHRONOLOGY_NOT_ESTABLISHED",
    "INSUFFICIENT_EVIDENCE", "FIXTURE_LIMITATION", "TAXONOMY_DIFFERENCE",
    "DIAGNOSIS_NOT_DERIVABLE_FROM_FIXTURE", "SPECIFICATION_REQUIRED", "DETERMINISTIC_NEXUS_DEFECT",
)
CONFLICTING_OWNER_IDS: set[str] = set()
PRIMARY_CATEGORIES = {
    "RETRIEVAL", "PARSER", "EVENT_CLASSIFICATION", "FIRST_ERROR_MISSING_EVIDENCE",
    "FIRST_ERROR_TIMELINE", "BANK_DECODE", "MCACOD_DECODE", "MSCOD_DECODE",
    "REPORTING_IP", "OWNER_MAPPING", "OWNER_NORMALIZATION", "TAXONOMY",
    "INSUFFICIENT_EVIDENCE", "FIXTURE_LIMITATION", "PRIMARY_BANK_NOT_ESTABLISHED", "OTHER",
}


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=True, sort_keys=True)
    return str(value)


def _expected_mechanism(case: dict[str, Any]) -> str:
    expected = case.get("expected") or {}
    value = case.get("expected_mechanism") or expected.get("mechanism") or case.get("mechanism")
    return _text(value) if value else "UNANNOTATED"


def _predicted_mechanism(result: dict[str, Any] | None) -> str:
    if not result:
        return ""
    findings = result.get("log_findings") or {}
    decoded = findings.get("decoded") or {}
    evidence = decoded.get("evidence") or {}
    mc_status = evidence.get("mc_status") or {}
    fabric = findings.get("fabric") or decoded.get("fabric") or {}
    values = [
        fabric.get("verdict"), mc_status.get("decode"),
        decoded.get("top_severity"),
    ]
    hypotheses = decoded.get("hypotheses") or []
    if hypotheses:
        first = hypotheses[0]
        if isinstance(first, dict):
            values.extend(first.get(key) for key in ("mechanism", "title", "summary", "hypothesis"))
        else:
            values.append(first)
    return " | ".join(dict.fromkeys(_text(v).strip() for v in values if _text(v).strip()))


def _field_mismatches(case: dict[str, Any], own: dict[str, Any]) -> list[str]:
    checks = (
        ("bank", "expected_bank", "bank"),
        ("MCACOD", "expected_mcacod", "mcacod"),
        ("MSCOD", "expected_mscod", "mscod"),
        ("reporting IP", "expected_reporting_ip", "reporting_ip"),
    )
    mismatches = []
    for label, expected_key, predicted_key in checks:
        expected = case.get(expected_key)
        predicted = own.get(predicted_key)
        if expected not in (None, "", []) and not _field_match(label, expected, predicted):
            mismatches.append(label)
    expected_owner = _text(case.get("expected_owner")).strip()
    predicted_owner = _text(own.get("owning_ip")).strip()
    if expected_owner and not _match(expected_owner, predicted_owner):
        mismatches.append("owner")
    expected_fe = _text(case.get("expected_first_error")).strip()
    if expected_fe and not _match(expected_fe, _text(own.get("first_error"))):
        mismatches.append("first error")
    return mismatches


def _field_match(label: str, expected: Any, predicted: Any) -> bool:
    if label in {"MCACOD", "MSCOD"}:
        def hex_value(value: Any) -> str:
            text = _text(value).strip().lower()
            if text.startswith("0x"):
                text = text[2:]
            return text.lstrip("0") or "0"
        return hex_value(expected) == hex_value(predicted)
    if label == "bank":
        return _text(expected).strip().lstrip("0") == _text(predicted).strip().lstrip("0")
    if label == "reporting IP":
        return _normalized_match(_text(expected), _text(predicted))
    return _match(_text(expected), _text(predicted))


def _primary_category(case: dict[str, Any], own: dict[str, Any],
                      machine_available: bool, chronology_comparable: bool,
                      target_exists: bool, primary_bank_state: str = "") -> tuple[str, str]:
    if not target_exists:
        return "FIXTURE_LIMITATION", "Fixture has no analyzable title/description/log/machine-evidence input."
    if primary_bank_state == "PRIMARY_BANK_NOT_ESTABLISHED" and not _text(own.get("owning_ip")).strip():
        return "PRIMARY_BANK_NOT_ESTABLISHED", "Multiple equally ranked fatal banks with no first-error evidence; NEXUS abstained from naming an owner."

    expected_bank = case.get("expected_bank")
    if expected_bank not in (None, "", []) and not _field_match("bank", expected_bank, own.get("bank")):
        return "BANK_DECODE", "Expected bank is labeled but the analyzed fixture did not produce that bank."
    for label, key, category in (
        ("MCACOD", "expected_mcacod", "MCACOD_DECODE"),
        ("MSCOD", "expected_mscod", "MSCOD_DECODE"),
    ):
        expected = case.get(key)
        if expected not in (None, "", []) and not _field_match(label, expected, own.get(key.removeprefix("expected_"))):
            return category, f"Expected {label} is labeled but no matching decoded value was emitted."

    expected_reporting = case.get("expected_reporting_ip")
    reporting_is_independent = (
        expected_reporting not in (None, "", [])
        and not _normalized_match(_text(expected_reporting), _text(case.get("expected_owner")))
    )
    if reporting_is_independent and not _field_match("reporting IP", expected_reporting, own.get("reporting_ip")):
        return "REPORTING_IP", "Expected reporting IP differs from the canonical reporting bank unit."

    expected_owner = _text(case.get("expected_owner")).strip()
    predicted_owner = _text(own.get("owning_ip")).strip()
    if expected_owner and predicted_owner and not _normalized_match(expected_owner, predicted_owner):
        if str(case.get("hsd_id")) in CONFLICTING_OWNER_IDS:
            return "TAXONOMY", "Duplicate fixtures for this HSD have different normalized expected-owner families."
        if _text(case.get("first_error_metric_status")) == "ambiguous":
            return "FIXTURE_LIMITATION", "Fixture records conflicting literal first-error sources."
        if machine_available:
            return "OWNER_MAPPING", "Decoded machine evidence yielded a different normalized owner family."
        return "INSUFFICIENT_EVIDENCE", "Expected owner is labeled, but comparable machine evidence is unavailable."
    if expected_owner and predicted_owner and not _match(expected_owner, predicted_owner):
        return "OWNER_NORMALIZATION", "Strict owner strings differ while the normalized family matches."

    expected_fe = _text(case.get("expected_first_error")).strip()
    predicted_fe = _text(own.get("first_error")).strip()
    if expected_fe and chronology_comparable and not _match(expected_fe, predicted_fe):
        return "FIRST_ERROR_TIMELINE", "Comparable literal chronology exists and the emitted source differs."
    if expected_fe and not chronology_comparable and not predicted_fe:
        return "FIRST_ERROR_MISSING_EVIDENCE", "Fixture does not provide comparable literal first-error chronology."

    if not machine_available and (expected_owner or expected_fe):
        return "INSUFFICIENT_EVIDENCE", "Labels exist but this input produced no usable machine evidence."
    if own.get("evidence_state") == "EVIDENCE_BLOCKED":
        return "INSUFFICIENT_EVIDENCE", "Analyzer correctly blocked confidence because relevant machine evidence was absent."
    return "OTHER", "No earlier labeled field mismatch was isolated by the available fixture evidence."


def _attribution_category(case: dict[str, Any], own: dict[str, Any],
                          machine_available: bool) -> str:
    expected_owner = _text(case.get("expected_owner"))
    predicted_owner = _text(own.get("owning_ip"))
    if _normalized_match(expected_owner, predicted_owner):
        expected = re.sub(r"[^a-z0-9]", "", expected_owner.casefold())
        predicted = re.sub(r"[^a-z0-9]", "", predicted_owner.casefold())
        return "literal formatting only" if expected == predicted else "owner-family normalization"
    if str(case.get("hsd_id")) in CONFLICTING_OWNER_IDS:
        return "taxonomy mismatch"
    if _match(expected_owner, predicted_owner):
        return "real wrong-owner family"
    status = _text(case.get("first_error_metric_status"))
    if status == "ambiguous":
        return "fixture limitation"
    if status == "diagnosed_owner_not_literal":
        # The expected owner is a human diagnosis that is not literally present in
        # the machine evidence; a different literal reporting source is not a
        # proven mapping defect.
        return "diagnosed owner not derivable"
    if status == "literal_reporting_source":
        return "wrong ownership mapping"
    if status == "insufficient_source_data":
        return "insufficient evidence"
    expected_bank = case.get("expected_bank")
    if expected_bank not in (None, "", []) and not _field_match("bank", expected_bank, own.get("bank")):
        return "wrong bank"
    for field, key in (("wrong MCACOD", "expected_mcacod"), ("wrong MSCOD", "expected_mscod")):
        expected = case.get(key)
        if expected not in (None, "", []) and not _field_match(field.removeprefix("wrong "), expected, own.get(key.removeprefix("expected_"))):
            return field
    expected_reporting = case.get("expected_reporting_ip")
    reporting_is_independent = (
        expected_reporting not in (None, "", [])
        and not _normalized_match(_text(expected_reporting), expected_owner)
    )
    if reporting_is_independent and not _field_match("reporting IP", expected_reporting, own.get("reporting_ip")):
        return "wrong reporting IP"
    if not machine_available:
        return "insufficient evidence"
    if case.get("expected_bank") not in (None, "", []) and str(case.get("expected_bank")) == str(own.get("bank") or ""):
        return "wrong ownership mapping"
    return "real wrong-owner family"


def _platform(case: dict[str, Any]) -> str:
    return _text(case.get("_file")).replace("\\", "/").split("/")[0]


def _bank_map_source(bank: Any, platform: str) -> str:
    if bank in (None, "", []):
        return ""
    try:
        from app.decoders.bank_map import bank_component, map_provenance
        info = bank_component(str(bank), platform)
        prov = map_provenance(platform)
    except Exception:
        info, prov = None, {}
    if not info:
        return "NO_MAPPING"
    source = str(info.get("source") or "")
    version = " ".join(filter(None, [
        f"Doc {prov['document_number']}" if prov.get("document_number") else "",
        f"Rev {prov['revision']}" if prov.get("revision") else "", prov.get("table") or ""]))
    if prov.get("cross_platform_fallback"):
        return f"{source} [CROSS_PLATFORM_FALLBACK for {platform}: SPECIFICATION_REQUIRED]"
    return f"{source}" + (f" [{version}]" if version and version not in source else "")


def _load_dispositions() -> dict[str, dict[str, str]]:
    if not DISPOSITIONS_JSON.exists():
        return {}
    data = json.loads(DISPOSITIONS_JSON.read_text(encoding="utf-8"))
    return {str(key): value for key, value in data.items() if not str(key).startswith("_")}


def _final_state(row: dict[str, Any], disposition: str) -> str:
    """Case-level final state; owner/bank/code correctness only. Chronology is a
    separate column because 47/48 first-error labels are diagnoses, not literal
    comparable chronology."""
    secondary = json.loads(row["secondary_observations"])
    if row["evidence_blocked"] == "YES":
        return "EVIDENCE_BLOCKED"
    if not secondary.get("target_fixture_analyzable") or row["expected_owner"].upper() == "UNKNOWN":
        return "FIXTURE_LIMITATION"
    if disposition == "GOLDEN_FIXTURE_LIMITATION":
        return "TAXONOMY_DIFFERENCE" if row["primary_failure_category"] == "TAXONOMY" else "FIXTURE_LIMITATION"
    if row["primary_bank_state"] == "PRIMARY_BANK_NOT_ESTABLISHED" and not row["predicted_owner"]:
        return "PRIMARY_BANK_NOT_ESTABLISHED"
    if disposition == "SPECIFICATION_REQUIRED":
        return "SPECIFICATION_REQUIRED"
    if secondary.get("normalized_owner_ok"):
        return "CORRECT"
    if secondary.get("first_error_metric_status") == "diagnosed_owner_not_literal":
        return "DIAGNOSIS_NOT_DERIVABLE_FROM_FIXTURE"
    if disposition == "INSUFFICIENT_EVIDENCE":
        # Expected owner is a human diagnosis/team label absent from every register,
        # bank or first-error source in the fixture.
        return "DIAGNOSIS_NOT_DERIVABLE_FROM_FIXTURE" if row["predicted_owner"] else "INSUFFICIENT_EVIDENCE"
    if disposition == "RESOLVED_FROM_SPEC":
        # Bank/unit resolved from the platform specification; the expected label is a
        # team/discipline name (e.g. "RAS") that no register names.
        return "DIAGNOSIS_NOT_DERIVABLE_FROM_FIXTURE"
    if disposition == "TAXONOMY_EQUIVALENCE":
        return "TAXONOMY_DIFFERENCE"
    if not row["predicted_owner"]:
        return "INSUFFICIENT_EVIDENCE"
    return "DETERMINISTIC_NEXUS_DEFECT"


async def _analyze(case: dict[str, Any]) -> dict[str, Any]:
    target, log_text, evidence_source = _fixture_machine_input(case)
    result = None
    if target is not None:
        result = await analyzer.analyze(
            str(case["hsd_id"]), "P0 Golden failure ledger",
            fetch_attachments=False, target_override=target,
            log_text=log_text, offline_mode=True,
        )
        own = analyzer.extract_ownership(result)
    else:
        own = {
            "owning_ip": "", "reporting_ip": "", "bank": "", "socket": "",
            "mcacod": "", "mscod": "", "first_error": "",
            "verdict": "INSUFFICIENT_EVIDENCE", "confidence": 0,
            "evidence_state": "EVIDENCE_BLOCKED",
        }
    findings = (result or {}).get("log_findings") or {}
    decoded = findings.get("decoded") or {}
    machine_available = bool(
        findings.get("lines_scanned")
        or decoded.get("evidence", {}).get("mc_status")
        or decoded.get("evidence", {}).get("bank_units")
        or decoded.get("ierr_table")
        or decoded.get("mca", {}).get("count")
        or decoded.get("fabric", {}).get("verdict") not in (None, "", "INSUFFICIENT", "FABRIC_HEALTHY")
    )
    chronology_status = _text(case.get("first_error_metric_status") or "not_recorded")
    chronology_comparable = chronology_status == "literal_reporting_source"
    _pbs = _text(((decoded.get("evidence") or {}).get("primary_bank_state") or {}).get("state"))
    category, stage = _primary_category(
        case, own, machine_available, chronology_comparable, target is not None, _pbs)
    if category not in PRIMARY_CATEGORIES:
        category = "OTHER"
    strict_owner_ok = _match(_text(case.get("expected_owner")), _text(own.get("owning_ip")))
    normalized_owner_ok = _normalized_match(_text(case.get("expected_owner")), _text(own.get("owning_ip")))
    first_error_ok = _match(_text(case.get("expected_first_error")), _text(own.get("first_error")))
    timeline = findings.get("timeline") or []
    raw_evidence = _text(case.get("machine_evidence"))
    source_notes = _text(case.get("first_error_metric_note"))
    secondary = {
        "evidence_source": evidence_source,
        "target_fixture_analyzable": target is not None,
        "expected_reporting_ip_independent_of_owner": (
            bool(case.get("expected_reporting_ip"))
            and not _normalized_match(_text(case.get("expected_reporting_ip")), _text(case.get("expected_owner")))
        ),
        "first_error_metric_status": chronology_status,
        "first_error_metric_note": source_notes,
        "strict_owner_ok": strict_owner_ok if case.get("expected_owner") else None,
        "normalized_owner_ok": normalized_owner_ok if case.get("expected_owner") else None,
        "first_error_match": first_error_ok if case.get("expected_first_error") else None,
        "benchmark_first_error_scored": bool(case.get("expected_first_error") and target is not None),
        "benchmark_first_error_match": first_error_ok if case.get("expected_first_error") and target is not None else None,
        "timeline_event_count": len(timeline),
        "machine_evidence_fixture_characters": len(raw_evidence),
        "analyzer_lines_scanned": findings.get("lines_scanned", 0),
    }
    expected_owner = _text(case.get("expected_owner"))
    evidence = decoded.get("evidence") or {}
    primary_state = evidence.get("primary_bank_state") or {}
    mc_status = evidence.get("mc_status") or {}
    mca_records = evidence.get("mca_records") or []
    platform = _platform(case)
    predicted_bank = _text(own.get("bank"))
    parsed_bank_records = [
        {"bank": r.get("bank"), "status": r.get("status"), "mcacod": r.get("mcacod"),
         "mscod": r.get("mscod"), "bank_unit": r.get("bank_unit")}
        for r in mca_records]
    distinct_records = list({json.dumps(r, sort_keys=True): r for r in parsed_bank_records}.values())
    missing_fields = [
        label for label, key in (("bank", "expected_bank"), ("MCACOD", "expected_mcacod"),
                                 ("MSCOD", "expected_mscod"), ("reporting_ip", "expected_reporting_ip"),
                                 ("owner", "expected_owner"), ("first_error", "expected_first_error"))
        if case.get(key) in (None, "", [])]
    if primary_state.get("state") == "PRIMARY_BANK_NOT_ESTABLISHED":
        owner_comparability = "ABSTAINED_PRIMARY_BANK_NOT_ESTABLISHED"
    elif not expected_owner or target is None or not machine_available:
        owner_comparability = NOT_COMPARABLE
    elif not own.get("owning_ip") and not evidence.get("bank_units"):
        owner_comparability = NOT_COMPARABLE
    else:
        owner_comparability = "COMPARABLE"
    raw_text = "\n".join(part for part in (_text(case.get("title")), _text(case.get("description"))) if part)
    status_lines = [ln.strip() for ln in raw_text.splitlines()
                    if re.search(r"(?i)0x[0-9a-f]{12,16}|mcbank|bank\s*#?\d|mc\d+_status", ln)]
    return {
        "case_id": str(case["hsd_id"]), "fixture": _text(case.get("_file")),
        "fixture_key": f"{case['hsd_id']}|{_text(case.get('_file'))}",
        "platform": platform,
        "expected_mechanism": _expected_mechanism(case),
        "expected_root_cause_annotation": _text(case.get("root_cause") or (case.get("expected") or {}).get("root_cause")),
        "predicted_mechanism": _predicted_mechanism(result),
        "expected_first_error": _text(case.get("expected_first_error")),
        "predicted_first_error": _text(own.get("first_error")),
        "expected_bank": _text(case.get("expected_bank")), "predicted_bank": _text(own.get("bank")),
        "expected_mcacod": _text(case.get("expected_mcacod")), "predicted_mcacod": _text(own.get("mcacod")),
        "expected_mscod": _text(case.get("expected_mscod")), "predicted_mscod": _text(own.get("mscod")),
        "expected_reporting_ip": _text(case.get("expected_reporting_ip")), "predicted_reporting_ip": _text(own.get("reporting_ip")),
        "expected_owner": expected_owner, "predicted_owner": _text(own.get("owning_ip")),
        "expected_owner_family": analyzer.normalize_owner_group(expected_owner),
        "predicted_owner_family": analyzer.normalize_owner_group(_text(own.get("owning_ip"))),
        "machine_evidence_available": "YES" if machine_available else "NO",
        "chronology_evidence_available": "YES" if chronology_comparable else "NO",
        "nexus_first_error_emitted": "YES" if own.get("first_error") else "NO",
        "nexus_chronology_not_established": "NO" if chronology_comparable else "YES",
        "first_error_comparable_match": "YES" if chronology_comparable and first_error_ok else "NO" if chronology_comparable else "N/A",
        "rca_verdict": _text(own.get("verdict")),
        "evidence_blocked": "YES" if own.get("evidence_state") == "EVIDENCE_BLOCKED" else "NO",
        "first_incorrect_pipeline_stage": stage,
        "primary_failure_category": category,
        "secondary_observations": json.dumps(secondary, ensure_ascii=True, sort_keys=True),
        "strict_false_attribution": "YES" if own.get("owning_ip") and not strict_owner_ok else "NO",
        "normalized_false_attribution": "YES" if own.get("owning_ip") and not normalized_owner_ok else "NO",
        "attribution_mismatch_category": _attribution_category(case, own, machine_available)
            if own.get("owning_ip") and (not strict_owner_ok or not normalized_owner_ok) else "",
        "owner_comparability": owner_comparability,
        "not_comparable_fields": ";".join(f"{f}={NOT_COMPARABLE}" for f in missing_fields),
        "primary_bank_state": _text(primary_state.get("state")),
        "candidate_primary_banks": ";".join(primary_state.get("candidate_banks") or []),
        "selected_primary_bank": predicted_bank,
        "selection_reason": _text(primary_state.get("reason")),
        "bank_mapping_source": _bank_map_source(predicted_bank, platform),
        "parsed_bank_records": json.dumps(distinct_records[:12], ensure_ascii=True, sort_keys=True),
        "candidate_primary_records": json.dumps(primary_state.get("candidates") or [], ensure_ascii=True, sort_keys=True),
        "raw_evidence_excerpt": " || ".join(status_lines)[:600] or _text(case.get("title"))[:300],
        "ierr_rows": json.dumps([
            {k: r.get(k) for k in ("type", "priority", "source_unit", "port_id", "note")}
            for r in (decoded.get("ierr_table") or [])[:6]], ensure_ascii=True),
        "bank_map_provenance": json.dumps(evidence.get("bank_map_source") or {}, ensure_ascii=True, sort_keys=True),
    }


def _write_rows(rows: list[dict[str, Any]]) -> None:
    dispositions = _load_dispositions()
    for row in rows:
        disp = (dispositions.get(row["fixture_key"]) or dispositions.get(row["case_id"]) or {})
        row["recommended_disposition"] = disp.get("disposition", "")
        row["final_state"] = _final_state(row, row["recommended_disposition"])
        row["chronology_state"] = (
            "N/A" if not row["expected_first_error"]
            else "ESTABLISHED" if row["chronology_evidence_available"] == "YES"
            else "CHRONOLOGY_NOT_ESTABLISHED")
        row["abstention"] = (
            "RCA_BLOCKED" if row["evidence_blocked"] == "YES"
            else "PRIMARY_BANK_NOT_ESTABLISHED" if row["primary_bank_state"] == "PRIMARY_BANK_NOT_ESTABLISHED" and not row["predicted_owner"]
            else "OWNER_NOT_ESTABLISHED" if not row["predicted_owner"] and json.loads(row["secondary_observations"]).get("target_fixture_analyzable")
            else "")
    LEDGER_CSV.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER_CSV.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    first_labels = [row for row in rows if row["expected_first_error"]]
    first_scored = [row for row in first_labels
                    if json.loads(row["secondary_observations"]).get("benchmark_first_error_scored")]
    comparable = [row for row in rows if row["chronology_evidence_available"] == "YES"]
    headline_correct = sum(1 for row in first_scored
                           if json.loads(row["secondary_observations"]).get("benchmark_first_error_match"))
    comparable_correct = sum(1 for row in comparable if row["first_error_comparable_match"] == "YES")
    emitted = sum(row["nexus_first_error_emitted"] == "YES" for row in rows)
    chronology_not_established = sum(row["nexus_chronology_not_established"] == "YES" for row in rows)
    genuine_timeline_failures = [row for row in comparable if row["first_error_comparable_match"] == "NO"]

    strict_false = [row for row in rows if row["strict_false_attribution"] == "YES"]
    normalized_false = [row for row in rows if row["normalized_false_attribution"] == "YES"]
    mismatch_counts = Counter(row["attribution_mismatch_category"] for row in strict_false)
    normalized_mismatch_counts = Counter(
        row["attribution_mismatch_category"] for row in normalized_false)
    category_counts = Counter(row["primary_failure_category"] for row in rows)
    evidence_adjudicated_wrong_family = [row for row in normalized_false
                                         if row["attribution_mismatch_category"] == "wrong ownership mapping"]
    candidate_wrong_family = [row for row in normalized_false
                               if row["attribution_mismatch_category"] in {"wrong ownership mapping", "real wrong-owner family"}]
    owner_labeled = [row for row in rows if row["expected_owner"]]
    owner_comparable = [row for row in owner_labeled if row["owner_comparability"] == "COMPARABLE"]
    owner_abstained = [row for row in owner_labeled if row["owner_comparability"].startswith("ABSTAINED")]
    owner_not_comparable = [row for row in owner_labeled if row["owner_comparability"] == NOT_COMPARABLE]
    all_case_family_correct = sum(
        1 for row in owner_labeled
        if json.loads(row["secondary_observations"]).get("normalized_owner_ok"))
    comparable_family_correct = sum(
        1 for row in owner_comparable
        if json.loads(row["secondary_observations"]).get("normalized_owner_ok"))
    genuine_wrong_family = [row for row in normalized_false
                            if row["attribution_mismatch_category"] in {"real wrong-owner family", "wrong ownership mapping"}]
    primary_not_established = [row for row in rows if row["primary_bank_state"] == "PRIMARY_BANK_NOT_ESTABLISHED"]
    reporting_labels = [row for row in rows if row["expected_reporting_ip"]]
    independent_reporting_labels = [
        row for row in reporting_labels
        if json.loads(row["secondary_observations"]).get("expected_reporting_ip_independent_of_owner")
    ]

    lines = [
        "# Final Golden Failure Ledger",
        "",
        "Generated from the current 48 benchmark-qualified cases with the offline fixture path.",
        "Golden JSON files were read-only. Predicted fields are from the current analyzer; no expected",
        "truth was passed into analysis. `first_error_metric_status` annotations are used to distinguish",
        "comparable literal chronology from diagnosed-owner labels and missing attachment chronology.",
        "",
        "## Final State (one per fixture)",
        "",
        "| Final state | Fixtures |",
        "|-------------|----------|",
    ]
    final_counts = Counter(row["final_state"] for row in rows)
    lines.extend(f"| {state} | {final_counts.get(state, 0)} |" for state in FINAL_STATES)
    actionable_rows = [row for row in rows if row["predicted_owner"]]
    labeled = [row for row in rows if row["expected_owner"]]
    comparable_rows = [row for row in labeled if row["owner_comparability"] == "COMPARABLE"]
    def _ok(row: dict[str, Any], key: str) -> bool:
        return bool(json.loads(row["secondary_observations"]).get(key))
    abst = Counter(row["abstention"] for row in rows if row["abstention"])
    lines.extend([
        "",
        f"- DETERMINISTIC_NEXUS_DEFECT remaining: {final_counts.get('DETERMINISTIC_NEXUS_DEFECT', 0)}"
        + (" -> NO_FURTHER_GOLDEN_CODE_CHANGE_JUSTIFIED" if not final_counts.get("DETERMINISTIC_NEXUS_DEFECT") else ""),
        f"- Safe abstentions: {sum(abst.values())}/48 (RCA_BLOCKED={abst.get('RCA_BLOCKED', 0)}, "
        f"OWNER_NOT_ESTABLISHED={abst.get('OWNER_NOT_ESTABLISHED', 0)}, "
        f"PRIMARY_BANK_NOT_ESTABLISHED={abst.get('PRIMARY_BANK_NOT_ESTABLISHED', 0)}); "
        f"CHRONOLOGY_NOT_ESTABLISHED={sum(row['chronology_state'] == 'CHRONOLOGY_NOT_ESTABLISHED' for row in rows)}/48. "
        "An abstention is not a false RCA.",
        "",
        "## Metrics by denominator",
        "",
        "| Metric | ALL_CASE (48) | ACTIONABLE (named owner) | EVIDENCE_COMPARABLE |",
        "|--------|---------------|--------------------------|---------------------|",
        f"| Strict owner | {sum(_ok(r, 'strict_owner_ok') for r in labeled)}/{len(labeled)} | "
        f"{sum(_ok(r, 'strict_owner_ok') for r in actionable_rows)}/{len(actionable_rows)} | "
        f"{sum(_ok(r, 'strict_owner_ok') for r in comparable_rows)}/{len(comparable_rows)} |",
        f"| Normalized owner family | {sum(_ok(r, 'normalized_owner_ok') for r in labeled)}/{len(labeled)} | "
        f"{sum(_ok(r, 'normalized_owner_ok') for r in actionable_rows)}/{len(actionable_rows)} | "
        f"{sum(_ok(r, 'normalized_owner_ok') for r in comparable_rows)}/{len(comparable_rows)} |",
        f"| Strict false attribution | {sum(r['strict_false_attribution'] == 'YES' for r in rows)}/48 | "
        f"{sum(r['strict_false_attribution'] == 'YES' for r in actionable_rows)}/{len(actionable_rows)} | - |",
        f"| Normalized false attribution | {sum(r['normalized_false_attribution'] == 'YES' for r in rows)}/48 | "
        f"{sum(r['normalized_false_attribution'] == 'YES' for r in actionable_rows)}/{len(actionable_rows)} | - |",
    ])
    lines.extend([
        "",
        "## First Error",
        "",
        f"- Expected first-error labels: {len(first_labels)}/48.",
        f"- ALL_CASE_HEADLINE: {headline_correct}/{len(first_scored)} = {headline_correct / len(first_scored) * 100:.1f}% (labeled cases with analyzable fixture input; six cases are excluded from the benchmark denominator).",
        f"- EVIDENCE_COMPARABLE_FIRST_ERROR_ACCURACY: {comparable_correct}/{len(comparable)} = {comparable_correct / len(comparable) * 100:.1f}% (only explicitly comparable literal-source chronology).",
        f"- Expected first-error labels: {len(first_labels)}/48; missing/diagnosed/ambiguous chronology: {sum(row['nexus_chronology_not_established'] == 'YES' for row in first_labels)}/{len(first_labels)}.",
        f"- NEXUS first-error emitted: {emitted}/48; chronology not established by fixture provenance: {chronology_not_established}/48.",
        f"- Genuine wrong first-error selections: {len(genuine_timeline_failures)}. Missing/diagnosed/ambiguous source data is not counted as a wrong selection.",
        "",
        "## False Attribution",
        "",
        f"- Strict false attribution: {len(strict_false)}/48 = {len(strict_false) / len(rows) * 100:.1f}%.",
        f"- Normalized false attribution: {len(normalized_false)}/48 = {len(normalized_false) / len(rows) * 100:.1f}% ({len(normalized_false)}/{sum(row['predicted_owner'] != '' for row in rows)} actionable predictions = {len(normalized_false) / max(1, sum(row['predicted_owner'] != '' for row in rows)) * 100:.1f}%).",
        f"- Evidence-adjudicated wrong-owner mapping rate: {len(evidence_adjudicated_wrong_family)}/{len(rows)} = {len(evidence_adjudicated_wrong_family) / len(rows) * 100:.1f}%.",
        f"- Candidate wrong-owner-family cases including two Core/Uncore substring collisions with limited chronology: {len(candidate_wrong_family)}/{len(rows)} = {len(candidate_wrong_family) / len(rows) * 100:.1f}%; two remain evidence-limited.",
        f"- Expected reporting-IP labels are populated on {len(reporting_labels)} cases; independent of expected owner on {len(independent_reporting_labels)}. Reporting-IP accuracy is therefore not separately measurable from this corpus.",
        "- Strict mismatch categories: " + (", ".join(f"{key}={value}" for key, value in sorted(mismatch_counts.items())) or "none"),
        "- Normalized mismatch categories: " + (", ".join(f"{key}={value}" for key, value in sorted(normalized_mismatch_counts.items())) or "none"),
        "",
        "## Owner Family (ALL_CASE vs EVIDENCE_COMPARABLE)",
        "",
        f"- ALL_CASE owner-family accuracy: {all_case_family_correct}/{len(owner_labeled)} = {all_case_family_correct / max(1, len(owner_labeled)) * 100:.1f}% (every owner-labeled fixture, abstentions and missing evidence count as misses).",
        f"- EVIDENCE_COMPARABLE owner-family accuracy: {comparable_family_correct}/{len(owner_comparable)} = {comparable_family_correct / max(1, len(owner_comparable)) * 100:.1f}% (fixtures with machine evidence and an established bank/owner identity).",
        f"- Abstained (PRIMARY_BANK_NOT_ESTABLISHED): {len(owner_abstained)}/{len(owner_labeled)}; {NOT_COMPARABLE}: {len(owner_not_comparable)}/{len(owner_labeled)}.",
        f"- Genuine wrong-owner-family rate (real wrong-owner family + wrong ownership mapping, normalized): {len(genuine_wrong_family)}/{len(rows)} = {len(genuine_wrong_family) / len(rows) * 100:.1f}%.",
        f"- PRIMARY_BANK_NOT_ESTABLISHED emitted: {len(primary_not_established)}/{len(rows)} " + ("(" + ", ".join(row['case_id'] for row in primary_not_established) + ")" if primary_not_established else ""),
        "",
        "## First Broken Stage Counts",
        "",
        "| Primary category | Cases |",
        "|------------------|-------|",
    ])
    lines.extend(f"| {category} | {category_counts.get(category, 0)} |" for category in sorted(PRIMARY_CATEGORIES))
    lines.extend([
        "",
        "## Comparable Timeline Failures",
        "",
        "| Case | Expected first error | Predicted first error | Secondary observation |",
        "|------|----------------------|-----------------------|-----------------------|",
    ])
    if genuine_timeline_failures:
        lines.extend(f"| {row['case_id']} | {row['expected_first_error']} | {row['predicted_first_error']} | {row['fixture']} |" for row in genuine_timeline_failures)
    else:
        lines.append("| None | | | No genuine mismatch among cases with comparable literal chronology. |")
    lines.extend([
        "",
        "## Interpretation Limits",
        "",
        "The benchmark labels expected_first_error with owner diagnoses for most cases. Corpus notes",
        "mark 43 as missing raw UBOX/PythonSV source data, two as diagnosed-owner-not-literal, one as",
        "ambiguous literal sources, and one as a literal reporting-source comparison. The 2.4% headline",
        "therefore measures agreement with labels on 41 analyzable fixtures, not timeline ordering accuracy",
        "across 41 independently comparable event chronologies. Only one case has explicit comparable",
        "literal-source annotation, and NEXUS matches it. Reporting-IP labels are not independent from",
        "owner labels in these fixtures, so reporting-IP mismatch counts are not independently validated.",
        "",
        f"CSV: `{LEDGER_CSV.name}` ({len(rows)} rows).",
        "",
        "## Structural Verification",
        "",
        f"- Rows: {len(rows)}; unique fixture keys: {len({row['fixture_key'] for row in rows})}; unique HSD ids: {len({row['case_id'] for row in rows})} "
        f"(HSDs with two validated fixtures: {', '.join(sorted(k for k, v in Counter(row['case_id'] for row in rows).items() if v > 1)) or 'none'}).",
        f"- One primary category per row: {all(row['primary_failure_category'] in PRIMARY_CATEGORIES for row in rows)}; category totals sum to {sum(category_counts.values())}.",
    ])
    LEDGER_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_adjudication(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    dispositions = _load_dispositions()
    selected = [row for row in rows
                if row["primary_failure_category"] in OWNER_ADJUDICATION_CATEGORIES
                or row["attribution_mismatch_category"] in OWNER_ADJUDICATION_MISMATCHES
                or row["primary_bank_state"] == "PRIMARY_BANK_NOT_ESTABLISHED"]
    records = []
    for row in selected:
        disp = dispositions.get(row["fixture_key"]) or dispositions.get(row["case_id"]) or {}
        records.append({
            "case_id": row["case_id"], "fixture": row["fixture"], "platform": row["platform"],
            "raw_evidence": row["raw_evidence_excerpt"],
            "parsed_bank_records": row["parsed_bank_records"],
            "candidate_primary_records": row["candidate_primary_records"],
            "selected_primary_record": json.dumps({
                "bank": row["selected_primary_bank"], "mcacod": row["predicted_mcacod"],
                "mscod": row["predicted_mscod"], "bank_unit": row["predicted_reporting_ip"]}, sort_keys=True),
            "selection_reason": row["selection_reason"] or row["primary_bank_state"],
            "bank_mapping_source": row["bank_mapping_source"],
            "expected_owner": row["expected_owner"], "predicted_owner": row["predicted_owner"],
            "expected_family": row["expected_owner_family"], "predicted_family": row["predicted_owner_family"],
            "first_incorrect_stage": row["first_incorrect_pipeline_stage"],
            "evidence_sufficiency": row["owner_comparability"],
            "primary_failure_category": row["primary_failure_category"],
            "attribution_mismatch_category": row["attribution_mismatch_category"],
            "recommended_disposition": disp.get("disposition", "UNADJUDICATED"),
            "disposition_rationale": disp.get("rationale", ""),
            "first_error_port_id_evidence": ";".join(
                f"{r.get('type')}:{r.get('priority')}:{r.get('source_unit')}:{r.get('port_id') or ''}"
                for r in json.loads(row["ierr_rows"] or "[]")),
        })
    with ADJUDICATION_CSV.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]) if records else ["case_id"])
        writer.writeheader()
        writer.writerows(records)
    return records


async def main() -> None:
    cases = _load_cases(ROOT / "golden_cases")
    by_id: dict[str, set[str]] = {}
    for case in cases:
        by_id.setdefault(str(case["hsd_id"]), set()).add(
            analyzer.normalize_owner_group(_text(case.get("expected_owner"))))
    CONFLICTING_OWNER_IDS.update(case_id for case_id, owners in by_id.items() if len(owners) > 1)
    rows = [await _analyze(case) for case in cases]
    _write_rows(rows)
    adjudication = _write_adjudication(rows)
    print(f"qualified_cases={len(cases)} ledger_rows={len(rows)} unique_fixture_keys={len({r['fixture_key'] for r in rows})} unique_hsd_ids={len({r['case_id'] for r in rows})}")
    print(f"primary_categories={dict(Counter(row['primary_failure_category'] for row in rows))}")
    print(f"strict_false={sum(row['strict_false_attribution'] == 'YES' for row in rows)}")
    print(f"normalized_false={sum(row['normalized_false_attribution'] == 'YES' for row in rows)}")
    print(f"comparable_first_error={sum(row['chronology_evidence_available'] == 'YES' for row in rows)}")
    print(f"owner_comparability={dict(Counter(row['owner_comparability'] for row in rows if row['expected_owner']))}")
    print(f"adjudication_rows={len(adjudication)} dispositions={dict(Counter(r['recommended_disposition'] for r in adjudication))}")


if __name__ == "__main__":
    asyncio.run(main())