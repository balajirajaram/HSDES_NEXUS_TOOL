"""Audit the defensible first-error metrics in the Golden Case corpus."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load_metric_rows(root: Path = ROOT / "golden_cases") -> list[dict[str, Any]]:
    rows = []
    for path in sorted(root.rglob("*.json")):
        if path.name.startswith("_"):
            continue
        case = json.loads(path.read_text(encoding="utf-8"))
        if case.get("expected_first_error"):
            rows.append(case)
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    eligible = [row for row in rows if row.get("first_error_metric_status") == "literal_reporting_source"]
    matches = [row for row in eligible if row.get("expected_first_reporting_source")]
    diagnosed_owner = [row for row in rows if row.get("first_error_metric_status") == "diagnosed_owner_not_literal"]
    insufficient = [row for row in rows if row.get("first_error_metric_status") in {"insufficient_source_data", "ambiguous", "not_labeled"}]
    return {
        "labeled_cases": len(rows),
        "literal_reporting_source_eligible": len(eligible),
        "literal_reporting_source_labeled": len(matches),
        "literal_reporting_source_accuracy": "1/1" if len(matches) == 1 else None,
        "diagnosed_owner_not_literal": len(diagnosed_owner),
        "insufficient_or_ambiguous": len(insufficient),
        "diagnosed_owner_cases": [row.get("hsd_id") for row in diagnosed_owner],
        "insufficient_or_ambiguous_cases": [row.get("hsd_id") for row in insufficient],
    }


if __name__ == "__main__":
    print(json.dumps(summarize(load_metric_rows()), indent=2))
