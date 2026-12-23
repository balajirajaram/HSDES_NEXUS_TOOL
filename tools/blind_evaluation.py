"""Blind analysis-quality validation, separate from pipeline correctness.

This tool never promotes cases, changes Golden Corpus data, or changes analyzer
scoring. It creates a human-review sheet whose four quality axes remain separate.

Examples:
  python -m tools.blind_evaluation candidates --query-id 16031669746
  python -m tools.blind_evaluation evaluate --input candidate_evaluation_set.csv
  python -m tools.blind_evaluation aggregate --review-sheet review_sheet.csv
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import html
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional, Sequence

from app.analyzer import analyze, extract_ownership
from app.hsdes_client import HSDESClient
from tools.export_hsdes_candidates import export as export_query_records

TERMINAL_STATUSES = {
    "closed", "complete", "completed", "fixed", "implemented", "resolved",
    "verified", "done", "duplicate", "rejected",
}
ANSWER_KEYS = {
    "root_cause", "rootcause", "root_cause_summary", "resolution", "fix",
    "fix_description", "workaround", "root_cause_text", "cause",
}
REVIEW_FIELDS = [
    "hsd_id", "actual_root_cause", "nexus_owner", "nexus_evidence_cited",
    "nexus_next_step", "nexus_contradictions", "score_owner_correct",
    "score_evidence_sound", "score_next_step_useful", "score_contradiction_valid",
    "reviewer_notes",
]
CANDIDATE_FIELDS = [
    "hsd_id", "status", "owner", "title", "actual_root_cause",
    "attachments_count", "source_query_id", "selection_reason",
]


def _string(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return str(value or "").strip()


def _raw_record(record: Dict[str, Any]) -> Dict[str, Any]:
    raw = record.get("raw")
    return raw if isinstance(raw, dict) else {}


def _field(record: Dict[str, Any], *names: str) -> str:
    raw = _raw_record(record)
    for name in names:
        if _string(record.get(name)):
            return _string(record[name])
        if _string(raw.get(name)):
            return _string(raw[name])
        for key, value in raw.items():
            if key.endswith("." + name) and _string(value):
                return _string(value)
    return ""


def _answer_key(record: Dict[str, Any]) -> str:
    for name in ("root_cause", "root_cause_summary", "resolution", "fix_description", "workaround"):
        value = _field(record, name)
        if value and value.lower() not in {"unknown", "none", "n/a", "not available"}:
            return value
    text = " ".join(_field(record, key) for key in ("comments", "description", "full_text"))
    match = re.search(r"(?:root cause|resolution|workaround|fix)\s*[:\-]\s*([^\n]+)", text, re.I)
    return match.group(1).strip() if match else ""


def _answer_terms(answer: str) -> List[str]:
    terms = [answer.strip()] if answer.strip() else []
    terms.extend(part.strip(" .,:;()[]{}") for part in re.split(r"[;\n]+", answer))
    return sorted({term for term in terms if len(term) >= 4}, key=len, reverse=True)


def _mask_value(value: Any, answer_terms: Sequence[str]) -> Any:
    if isinstance(value, dict):
        masked: Dict[str, Any] = {}
        for key, item in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
            if normalized in {re.sub(r"[^a-z0-9]", "", key) for key in ANSWER_KEYS}:
                masked[key] = "[MASKED ANSWER]"
            else:
                masked[key] = _mask_value(item, answer_terms)
        return masked
    if isinstance(value, list):
        return [_mask_value(item, answer_terms) for item in value]
    if isinstance(value, str):
        masked = value
        for term in answer_terms:
            masked = re.sub(re.escape(term), "[MASKED ANSWER]", masked, flags=re.I)
        return masked
    return value


def mask_record(record: Dict[str, Any], actual_root_cause: str) -> Dict[str, Any]:
    masked = _mask_value(deepcopy(record), _answer_terms(actual_root_cause))
    serialized = json.dumps(masked, ensure_ascii=False, sort_keys=True).lower()
    for term in _answer_terms(actual_root_cause):
        if term.lower() in serialized:
            raise AssertionError("answer-key leakage remained after masking: " + term)
    return masked


def _section(markdown: str, header: str) -> str:
    match = re.search(
        rf"(?ms)^#{{2,3}}\s+{re.escape(header)}\s*$\n(.*?)(?=^#{{2,3}}\s+|\Z)",
        markdown or "")
    return match.group(1).strip() if match else ""


def _bullets(section: str) -> str:
    values = re.findall(r"(?m)^\s*(?:[-*]|\d+[.)])\s+(.+)$", section or "")
    return " | ".join(value.strip() for value in values[:8])


def extract_review_fields(result: Dict[str, Any]) -> Dict[str, str]:
    markdown = result.get("report_markdown") or ""
    ownership = extract_ownership(result)
    confidence = _section(markdown, "Root-Cause Confidence")
    evidence = _section(markdown, "Evidence") or _section(markdown, "Root-Cause Evidence")
    next_steps = _section(markdown, "Next Actions") or _section(markdown, "Recommended Fix")
    contradictions = _section(markdown, "Contradiction Detector")
    owner = str(ownership.get("owning_ip") or "").strip()
    if not owner:
        owner = "Unknown"
    return {
        "nexus_owner": owner,
        "nexus_evidence_cited": _bullets(evidence),
        "nexus_next_step": _bullets(next_steps) or confidence,
        "nexus_contradictions": _bullets(contradictions),
    }


def _has_attachments(record: Dict[str, Any]) -> bool:
    attachments = record.get("attachments")
    return bool(attachments) if isinstance(attachments, (list, dict)) else bool(_field(record, "attachment_count"))


def _has_real_answer(record: Dict[str, Any]) -> bool:
    answer = _answer_key(record)
    return bool(answer and answer.lower() not in {"unknown", "none", "n/a"})


def _is_duplicate_or_transferred(record: Dict[str, Any]) -> bool:
    status = _field(record, "status").lower()
    text = " ".join(_field(record, key) for key in ("title", "description", "reason", "status_reason")).lower()
    raw = _raw_record(record)
    return (
        status == "duplicate" or "duplicate" in text
        or bool(_field(record, "transferred_id", "transferred_to", "transfer_to"))
        or any("transfer" in str(key).lower() and _string(value) for key, value in raw.items())
    )


def select_candidates(records: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for record in records:
        hsd_id = _string(record.get("id") or record.get("hsd_id"))
        status = _field(record, "status").lower()
        if not hsd_id or hsd_id in seen:
            continue
        if status not in TERMINAL_STATUSES:
            continue
        if not _has_real_answer(record) or not _has_attachments(record):
            continue
        if _is_duplicate_or_transferred(record):
            continue
        seen.add(hsd_id)
        selected.append({
            "hsd_id": hsd_id,
            "status": _field(record, "status"),
            "owner": _field(record, "owner"),
            "title": _field(record, "title", "subject"),
            "actual_root_cause": _answer_key(record),
            "attachments_count": len(record.get("attachments") or []) if isinstance(record.get("attachments"), list) else 1,
            "source_query_id": _field(record, "source_query_id"),
            "selection_reason": "terminal status + recorded root cause + attachments/logs",
        })
    return selected


def write_csv(rows: List[Dict[str, Any]], fields: Sequence[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


async def find_candidates(query_ids: Sequence[str], limit: int, output: Path,
                          exporter: Callable[..., Awaitable[List[Dict[str, Any]]]] = export_query_records) -> List[Dict[str, Any]]:
    records = await exporter(limit_per_query=max(1, limit), query_ids=tuple(query_ids), concurrency=8)
    rows = select_candidates(records)
    write_csv(rows, CANDIDATE_FIELDS, output)
    return rows


async def evaluate_candidates(input_path: Path, output_dir: Path,
                              client: Optional[HSDESClient] = None,
                              analyzer: Callable[..., Awaitable[Dict[str, Any]]] = analyze) -> List[Dict[str, Any]]:
    with input_path.open(newline="", encoding="utf-8-sig") as handle:
        candidates = list(csv.DictReader(handle))
    client = client or HSDESClient()
    rows: List[Dict[str, Any]] = []
    for candidate in candidates:
        hsd_id = str(candidate.get("hsd_id") or "").strip()
        actual = str(candidate.get("actual_root_cause") or "").strip()
        article = await client.get_article(hsd_id) or {"id": hsd_id}
        masked = mask_record(article, actual)
        result = await analyzer(
            hsd_id, "Blind evaluation: analyze the ticket evidence", fetch_attachments=True,
            target_override=masked,
        )
        fields = extract_review_fields(result)
        rows.append({
            "hsd_id": hsd_id,
            "actual_root_cause": actual,
            **fields,
            "score_owner_correct": "",
            "score_evidence_sound": "",
            "score_next_step_useful": "",
            "score_contradiction_valid": "",
            "reviewer_notes": "",
        })
    write_csv(rows, REVIEW_FIELDS, output_dir / "review_sheet.csv")
    return rows


def _score(value: Any) -> Optional[int]:
    try:
        score = int(str(value).strip())
        return score if 1 <= score <= 5 else None
    except (TypeError, ValueError):
        return None


def aggregate_review_sheet(sheet: Path, output: Path) -> str:
    with sheet.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    axes = {
        "Owner accuracy": "score_owner_correct",
        "Evidence soundness": "score_evidence_sound",
        "Next-step usefulness": "score_next_step_useful",
        "Contradiction validity": "score_contradiction_valid",
    }
    lines = ["NEXUS Analysis Quality Validation", "", f"Cases in review sheet: {len(rows)}", ""]
    for label, field in axes.items():
        scored = [_score(row.get(field)) for row in rows]
        valid = [score for score in scored if score is not None]
        passing = sum(score >= 4 for score in valid)
        denominator = len(valid)
        pct = (passing / denominator * 100) if denominator else 0
        status = "QUALITY GAP" if pct < 70 else "OK"
        lines.append(f"{label}: {passing}/{denominator} scored 4+ ({pct:.1f}%) [{status}]")
    lines.append("")
    lines.append("Axes are reported separately; no blended or average score is computed.")
    text = "\n".join(lines) + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Blind NEXUS analysis-quality validation")
    sub = parser.add_subparsers(dest="command", required=True)
    candidates = sub.add_parser("candidates", help="find closed HSDs suitable for blind review")
    candidates.add_argument("--query-id", action="append", required=True)
    candidates.add_argument("--limit", type=int, default=200)
    candidates.add_argument("--output", type=Path, default=Path("candidate_evaluation_set.csv"))
    evaluate = sub.add_parser("evaluate", help="run blind analysis and create review_sheet.csv")
    evaluate.add_argument("--input", type=Path, required=True)
    evaluate.add_argument("--output-dir", type=Path, default=Path("blind_evaluation"))
    aggregate = sub.add_parser("aggregate", help="summarize completed human scores")
    aggregate.add_argument("--review-sheet", type=Path, required=True)
    aggregate.add_argument("--output", type=Path, default=Path("blind_evaluation_summary.txt"))
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.command == "candidates":
        rows = asyncio.run(find_candidates(args.query_id, args.limit, args.output))
        print(f"Selected {len(rows)} blind-evaluation candidates -> {args.output}")
    elif args.command == "evaluate":
        rows = asyncio.run(evaluate_candidates(args.input, args.output_dir))
        print(f"Evaluated {len(rows)} HSDs -> {args.output_dir / 'review_sheet.csv'}")
    else:
        print(aggregate_review_sheet(args.review_sheet, args.output), end="")
        print(f"Wrote aggregate report -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
