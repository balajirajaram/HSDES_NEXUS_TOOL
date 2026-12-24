"""Mine supplied HSDES query exports into candidate-only review CSVs.

This wrapper applies the stricter review policy requested for CWF/GNR/SRF
candidate discovery. It never writes golden_cases/ and never promotes records.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REJECT_STATUSES = {"open", "new", "rejected", "duplicate", "blocked"}
TERMINAL_STATUSES = {"complete", "verified", "implemented", "closed", "fixed", "resolved"}
PLATFORM_NAMES = {"CWF", "GNR", "SRF", "COR", "DMR", "ICX"}

EXTRA_FIELDS = ["review_priority", "query_rejection_reasons", "query_source_title"]


def _text(record: dict[str, Any]) -> str:
    return " ".join(str(record.get(key) or "") for key in (
        "title", "description", "comments", "root_cause", "root_cause_summary",
        "fix_description", "resolution", "reason", "status_reason", "tag",
    )).lower()


def _platform(record: dict[str, Any]) -> str:
    text = " ".join(str(record.get(key) or "") for key in (
        "platform", "product_found", "title", "family_affected"))
    upper = text.upper()
    for name in ("CWF", "GNR", "SRF", "COR", "DMR", "ICX"):
        if name in upper:
            return name
    return "UNKNOWN"


def _has_attachments(record: dict[str, Any]) -> bool:
    attachments = record.get("attachments")
    if isinstance(attachments, (list, dict)):
        return bool(attachments)
    return bool(record.get("attachment_count") or record.get("documents") or record.get("logs"))


def _independent_validation(row: dict[str, str], record: dict[str, Any]) -> bool:
    text = _text(record)
    return (
        row.get("fix_validation_present") == "Yes"
        or any(term in text for term in (
            "fix validated", "a/b", "a-b experiment", "pass/fail experiment",
            "passing vs failing", "verified with latest", "issue not seen",
            "reproduced", "reproduction", "bugeco", "sighting central",
        ))
    )


def _rejection_reasons(row: dict[str, str], record: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    status = str(record.get("status") or row.get("status") or "").strip().lower()
    text = _text(record)
    if status in REJECT_STATUSES or status.startswith("open"):
        reasons.append("NON_TERMINAL_OR_REJECTED_STATUS")
    # Match build_golden_candidates.py: explicit attachment metadata OR
    # textual evidence such as "logs attached", crashdump, or log references.
    # Query exports commonly omit binary attachment rows while retaining the
    # ticket's evidence description.
    has_evidence = row.get("attachments_present") == "Yes" or _has_attachments(record)
    if not has_evidence:
        reasons.append("NO_ATTACHMENTS_OR_LOGS")
    if "transferred" in text and not any(term in text for term in ("root cause", "fix validated", "reproduced", "verified")):
        reasons.append("TRANSFERRED_ONLY")
    if "root_cause_comment_only" in row.get("rejection_reasons", "").lower() or (
        "root cause" in text and row.get("validation_evidence") == "Root Cause Comment Only"):
        reasons.append("COMMENT_ONLY_RCA")
    if not _independent_validation(row, record):
        reasons.append("NO_INDEPENDENT_VALIDATION_EVIDENCE")
    return reasons


def mine(export_path: Path, base_path: Path, output_path: Path, priority_path: Path) -> dict[str, Any]:
    records = {str(item.get("id") or item.get("hsd_id")): item
               for item in json.loads(export_path.read_text(encoding="utf-8")).get("articles", [])}
    with base_path.open(newline="", encoding="utf-8") as handle:
        base_rows = list(csv.DictReader(handle))
    fields = list(base_rows[0].keys()) + [field for field in EXTRA_FIELDS if field not in base_rows[0]]
    output_rows: list[dict[str, str]] = []
    query_totals: Counter[str] = Counter()
    rejection_totals: Counter[str] = Counter()
    tier_by_platform: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for row in base_rows:
        record = records.get(str(row.get("hsd_id", "")), {})
        platform = _platform(record) if record else row.get("platform", "UNKNOWN")
        row["platform"] = platform
        source_query = str(record.get("source_query_id") or row.get("source_query_id") or "")
        query_totals[source_query] += 1
        reasons = _rejection_reasons(row, record)
        row["query_rejection_reasons"] = ";".join(reasons)
        row["review_priority"] = "HIGH_CWF_PRIORITY" if platform == "CWF" and row.get("suggested_tier") in {"BRONZE", "SILVER", "GOLD", "PLATINUM"} and not reasons else "STANDARD_REVIEW"
        row["query_source_title"] = str(record.get("title") or "")[:500]
        if reasons:
            row["suggested_tier"] = "REJECT"
            row["approval_status"] = "REJECTED"
            row["promote_eligible"] = "NO"
        else:
            tier_by_platform[platform][row.get("suggested_tier", "UNKNOWN")] += 1
        for reason in reasons:
            rejection_totals[reason] += 1
        output_rows.append(row)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output_rows)
    priority_rows = [row for row in output_rows if row.get("platform") == "CWF" and row.get("review_priority") == "HIGH_CWF_PRIORITY"]
    with priority_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(priority_rows)
    return {
        "total": len(output_rows),
        "query_totals": dict(query_totals),
        "rejected": sum(bool(row.get("query_rejection_reasons")) for row in output_rows),
        "rejection_reasons": dict(rejection_totals),
        "tier_by_platform": {platform: dict(counts) for platform, counts in sorted(tier_by_platform.items())},
        "cwf_gold": sum(row.get("platform") == "CWF" and row.get("suggested_tier") == "GOLD" for row in output_rows),
        "cwf_platinum": sum(row.get("platform") == "CWF" and row.get("suggested_tier") == "PLATINUM" for row in output_rows),
        "cwf_priority_rows": len(priority_rows),
        "output": str(output_path),
        "priority_output": str(priority_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Mine CWF/GNR/SRF HSDES candidates without promotion")
    parser.add_argument("--export", type=Path, default=Path("cwf_srf_gnr_query_export.json"))
    parser.add_argument("--base", type=Path, default=Path("cwf_srf_gnr_candidates_base.csv"))
    parser.add_argument("--output", type=Path, default=Path("cwf_srf_gnr_candidates.csv"))
    parser.add_argument("--priority-output", type=Path, default=Path("cwf_priority_review.csv"))
    args = parser.parse_args()
    summary = mine(args.export, args.base, args.output, args.priority_output)
    print(json.dumps(summary, indent=2))
    print("Candidate-only mining; no golden_cases files were created or modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
