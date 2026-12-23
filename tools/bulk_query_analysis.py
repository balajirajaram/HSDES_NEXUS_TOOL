"""Unattended, read-only HSDES-query bulk analysis with review-queue output.

This module reuses the existing saved-query exporter and analyzer. It never
calls update_hsd_report or any HSDES write API. Every HSD gets a queue row,
even when analysis fails.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import html
import json
import re
import traceback
from collections import Counter
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional

from app.analyzer import analyze, extract_ownership
from app.report_html import render_structured_report_html
from app.repro_signature_extractor import extract_failure_mechanism
from app.evidence_triage import build_evidence_plan
from tools.export_hsdes_candidates import export as export_query_records

QUEUE_FIELDS = [
    "hsd_id", "platform", "reporting_ip_decoded", "ownership_confidence",
    "failure_mechanism", "verdict",
    "confidence", "raw_confidence", "ceiling_applied", "contradictions_found",
    "evidence_completeness_pct", "report_path", "needs_human_review", "status", "error",
    "review_reason",
    "injection_detected", "injected_error_type", "injection_correlation",
    "cross_run_channel_repeat", "persistence_after_intervention",
    "llm_used",
    "rca_block_reason", "missing_artifacts", "required_artifacts", "suggested_commands",
    "workload", "available_evidence",
    "advertised_artifacts", "downloaded_artifacts", "failed_artifacts",
    "analyzed_artifacts", "evidence_found_artifacts",
    "artifact_lifecycle", "persisted_retrieval_state",
    "tag_failure_type", "triggering_workload", "available_log_index",
    "node_state", "skipped_ssh_reason",
]


def _normalize_ids(records: Iterable[Dict[str, Any]]) -> List[str]:
    ids: List[str] = []
    seen = set()
    for record in records:
        value = str(record.get("id") or record.get("hsd_id") or "").strip()
        if value and value not in seen:
            seen.add(value)
            ids.append(value)
    return ids


def _evidence_completeness(markdown: str) -> int:
    match = re.search(r"RCA completeness:\s*(\d{1,3})\s*%", markdown or "")
    return int(match.group(1)) if match else 0


def _ceiling_info(markdown: str, capped_confidence: int) -> Dict[str, Any]:
    """Parse the analyzer's reporting-only ceiling line so a reviewer can see the
    pre-cap score and why it was capped. Falls back to the capped value when no
    ceiling bound (raw == final)."""
    match = re.search(
        r"Ceiling applied:\*\*\s*capped at\s*(\d{1,3})%\s*\(pre-ceiling\s*(\d{1,3})%\)\s*[\u2012-\u2015\-]\s*(.+?)\.\s*Raising it",
        markdown or "")
    if not match:
        return {"raw_confidence": capped_confidence, "ceiling_applied": ""}
    return {"raw_confidence": int(match.group(2)), "ceiling_applied": match.group(3).strip()}


def _tag_columns(record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from app.node_triage import should_skip_ssh_for_tag
    tag = (record or {}).get("tag_metadata") or {}
    skip, reason = should_skip_ssh_for_tag(tag)
    return {
        "tag_failure_type": tag.get("failure_type", ""),
        "triggering_workload": tag.get("triggering_workload", ""),
        "available_log_index": tag.get("available_log_index", ""),
        "node_state": tag.get("node_state", ""),
        "skipped_ssh_reason": reason if skip else "",
    }


def _failure_mechanism(tag_failure_type: str, decoded: str,
                       target: Dict[str, Any]) -> str:
    tag = str(tag_failure_type or "").strip().lower()
    tag_map = {
        "mce without reboot": "mce/mca", "mce": "mce/mca", "mcerr": "mce/mca",
        "ierr": "ierr/mcerr", "kernel panic": "kernel_panic",
        "coredump": "coredump/segfault", "bmc critical event": "bmc_management",
        "openbmc service failure": "bmc_management", "downgraded": "platform_downgrade",
    }
    for key, value in tag_map.items():
        if key in tag:
            return value
    return decoded or target.get("failure_mechanism") or extract_failure_mechanism(target) or "other"


def _ownership_confidence(markdown: str) -> str:
    match = re.search(r"\*\*Ownership Confidence:\*\*\s*([A-Z][A-Z-]*)", markdown or "")
    return match.group(1) if match else ""


def _contradiction_category(markdown: str, contradiction_names: List[str],
                            reporting_ip: str = "") -> str:
    text = markdown or ""
    if "OWNERSHIP_EVIDENCE_CONFLICT" in text:
        return "VICTIM_SOURCE_AMBIGUITY"
    if "TEXTUAL_OWNERSHIP_MENTION_CONFLICT" in text or "AMBIGUOUS_DECODER" in text:
        return "ACTUAL_EVIDENCE_CONFLICT"
    concrete_conflict = any(name in {
        "ownership conflict", "textual ownership conflict", "decoder ambiguity"
    } for name in contradiction_names)
    if concrete_conflict:
        return "ACTUAL_EVIDENCE_CONFLICT"
    if reporting_ip:
        return "SOURCE_UNCONFIRMED"
    if "SOURCE_PROVENANCE_UNKNOWN" in text:
        return "PROVENANCE_LIMITATION"
    return ""


def _review_reasons(verdict: str, confidence: int, evidence_pct: int,
                    owning_ip: str, status: str, contradictions: List[str],
                    record: Optional[Dict[str, Any]] = None,
                    category: str = "",
                    injection_info: Optional[Dict[str, Any]] = None,
                    injection_corr: Optional[Dict[str, Any]] = None,
                    cross_run_info: Optional[Dict[str, Any]] = None) -> List[str]:
    reasons: List[str] = []
    verdict_text = str(verdict or "").strip().lower()
    tag = (record or {}).get("tag_metadata") or {}
    inj = injection_info or {}
    inj_c = injection_corr or {}
    cr = cross_run_info or {}
    if status == "failed":
        reasons.append("analysis crashed")
    if "couldn't be analyzed" in verdict_text or "insufficient evidence" in verdict_text:
        reasons.append("insufficient evidence")
    if evidence_pct == 0:
        if str(tag.get("node_state") or "").strip().lower() in {"lost", "not_ready", "not ready"}:
            reasons.append("no attachments, node lost -- needs log collection")
        else:
            reasons.append("no evidence captured -- needs log collection")
    if not owning_ip:
        reasons.append("no owning IP identified")
    if category == "SOURCE_UNCONFIRMED":
        reasons.append("reporting bank identified; first-error/TOR origin unconfirmed")
    elif category in {"ACTUAL_EVIDENCE_CONFLICT", "VICTIM_SOURCE_AMBIGUITY"} and contradictions:
        reasons.append("contradiction: " + "; ".join(contradictions))
    if cr.get("cross_run_channel_repeat"):
        reasons.append("repeated channel failures across distinct addresses (hardware defect signal)")
    if cr.get("persistence_after_intervention"):
        reasons.append(f"failure persisted after physical intervention ({cr.get('intervention_keyword') or 'hardware action'})")
    if inj.get("injection_detected"):
        if inj_c.get("behavior_verdict") == "DEVIATION":
            reasons.append(f"error injection: RAS recovery deviation ({inj.get('injected_error_type') or 'error'})")
        elif inj_c.get("correlation_status") == "INJECTION_CORRELATION_UNDETERMINED":
            reasons.append("error injection: correlation undetermined -- manual address decode required")
    if 50 <= confidence <= 75:
        reasons.append("ambiguous confidence band")
    return reasons


def _row_from_result(hsd_id: str, result: Dict[str, Any], report_path: str,
                     record: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    own = extract_ownership(result)
    markdown = result.get("report_markdown") or ""
    target = result.get("target") or {}
    lf = result.get("log_findings") or {}
    decoded_mechanism = (lf.get("decoded") or {}).get("failure_mechanism")
    tag = (record or {}).get("tag_metadata") or {}
    mechanism = _failure_mechanism(tag.get("failure_type", ""), decoded_mechanism, target)
    contradiction_names = []
    for label, key in (
        ("ownership conflict", "ownership_evidence_conflict"),
        ("textual ownership conflict", "textual_ownership_conflict"),
        ("decoder ambiguity", "decoder_state"),
    ):
        if own.get(key) or (key == "decoder_state" and own.get(key)):
            contradiction_names.append(label)
    if own.get("contradiction") and not contradiction_names:
        contradiction_names.append("contradiction")
    confidence = int(own.get("confidence") or 0)
    owning_ip = str(own.get("owning_ip") or "").strip()
    ceiling = _ceiling_info(markdown, confidence)
    ownership_confidence = _ownership_confidence(markdown)
    contradiction_category = _contradiction_category(markdown, contradiction_names, owning_ip)
    verdict = own.get("verdict") or "couldn't be analyzed"
    evidence_pct = _evidence_completeness(markdown)
    evidence_plan = build_evidence_plan(record, evidence_pct, len(result.get("attachments") or []),
                                        int(result.get("attachments_fetched") or 0),
                                        decoded=(lf.get("decoded") or {}),
                                        artifact_retrieval=result.get("artifact_retrieval") or [])
    contradictions = bool(contradiction_names)

    inj_info = lf.get("injection") or {}
    inj_corr = lf.get("injection_correlation") or {}
    cross_run_info = lf.get("cross_run") or {}
    if not inj_info or not cross_run_info:
        from app.error_injection import detect_injection, correlate_injection, correlate_cross_run
        if not inj_info:
            inj_info = detect_injection(markdown, target)
            inj_corr = correlate_injection(inj_info, decoded=lf.get("decoded"), log_text=markdown)
        if not cross_run_info:
            cross_run_info = correlate_cross_run(
                markdown, target, decoded=lf.get("decoded"),
                product=result.get("family") or target.get("platform") or ""
            )

    inj_detected = "Y" if inj_info.get("injection_detected") else "N"
    inj_error_type = inj_info.get("injected_error_type") or ""
    inj_correlation = inj_corr.get("correlation_status") or ("INJECTION_CORRELATION_UNDETERMINED" if inj_info.get("injection_detected") else "N")
    ch_repeat = "Y" if cross_run_info.get("cross_run_channel_repeat") else "N"
    persist_interv = "Y" if cross_run_info.get("persistence_after_intervention") else "N"

    review_reasons = _review_reasons(
        verdict, confidence, evidence_pct, owning_ip, "succeeded",
        contradiction_names, record, contradiction_category,
        inj_info, inj_corr, cross_run_info)
    if evidence_plan["rca_blocked"]:
        review_reasons = ["missing required evidence"] + review_reasons
        verdict = "RCA Blocked"
    return {
        "hsd_id": hsd_id,
        "platform": result.get("family") or target.get("platform") or "",
        "reporting_ip_decoded": owning_ip,
        "ownership_confidence": ownership_confidence,
        "failure_mechanism": mechanism or "other",
        "verdict": verdict,
        "confidence": confidence,
        "raw_confidence": ceiling["raw_confidence"],
        "ceiling_applied": ceiling["ceiling_applied"],
        "contradictions_found": contradiction_category or "N",
        "evidence_completeness_pct": evidence_pct,
        "report_path": report_path,
        "needs_human_review": "Y" if review_reasons else "N",
        "status": "succeeded",
        "error": "",
        "review_reason": "; ".join(review_reasons),
        "rca_block_reason": evidence_plan["rca_block_reason"],
        "missing_artifacts": "; ".join(evidence_plan["missing_artifacts"]),
        "required_artifacts": "; ".join(evidence_plan["required_artifacts"]),
        "suggested_commands": "; ".join(evidence_plan["suggested_commands"]),
        "workload": evidence_plan["workload"],
        "available_evidence": evidence_plan["available_evidence"],
        "advertised_artifacts": evidence_plan["advertised_artifacts"],
        "downloaded_artifacts": evidence_plan["downloaded_artifacts"],
        "failed_artifacts": evidence_plan["failed_artifacts"],
        "analyzed_artifacts": evidence_plan["analyzed_artifacts"],
        "evidence_found_artifacts": evidence_plan["evidence_found_artifacts"],
        "artifact_lifecycle": json.dumps(evidence_plan["artifact_lifecycle"], ensure_ascii=True, sort_keys=True),
        "persisted_retrieval_state": "; ".join(
            f"{item['artifact']}={item['state']}"
            for item in sorted(evidence_plan["artifact_lifecycle"],
                               key=lambda item: (str(item.get("source", "")), str(item.get("artifact", ""))))),
        "injection_detected": inj_detected,
        "injected_error_type": inj_error_type,
        "injection_correlation": inj_correlation,
        "cross_run_channel_repeat": ch_repeat,
        "persistence_after_intervention": persist_interv,
        "llm_used": "Y" if any((result.get("llm_used") or {}).values()) else "N",
        **_tag_columns(record),
    }


def _failure_row(hsd_id: str, error: Exception,
                 record: Optional[Dict[str, Any]] = None,
                 trace: str = "", trace_path: str = "") -> Dict[str, Any]:
    return {
        "hsd_id": hsd_id, "platform": "", "reporting_ip_decoded": "",
        "ownership_confidence": "",
        "failure_mechanism": "", "verdict": "couldn't be analyzed", "confidence": 0,
        "raw_confidence": 0, "ceiling_applied": "",
        "contradictions_found": "N", "evidence_completeness_pct": 0,
        "report_path": "", "needs_human_review": "Y", "status": "failed",
        "error": f"{type(error).__name__}: {error}",
        "review_reason": "analysis crashed",
        "injection_detected": "N",
        "injected_error_type": "",
        "injection_correlation": "N",
        "cross_run_channel_repeat": "N",
        "persistence_after_intervention": "N",
        "llm_used": "N",
        "rca_block_reason": "analysis crashed",
        "missing_artifacts": "",
        "required_artifacts": "",
        "suggested_commands": "",
        "workload": "",
        "available_evidence": "",
        "advertised_artifacts": "", "downloaded_artifacts": "", "failed_artifacts": "",
        "analyzed_artifacts": "", "evidence_found_artifacts": "",
        "artifact_lifecycle": "", "persisted_retrieval_state": "",
        "review_reason": "analysis crashed",
        "injection_detected": "N",
        "injected_error_type": "",
        "injection_correlation": "N",
        # Full traceback is retained in state.json / the trace file, not the CSV.
        "error_trace": trace or "",
        "error_trace_path": trace_path or "",
        **_tag_columns(record),
    }


def write_queue(rows: List[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=QUEUE_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_summary_html(rows: List[Dict[str, Any]], path: Path) -> None:
    def counts(field: str) -> str:
        counter = Counter(str(row.get(field) or "Unknown") for row in rows)
        return "".join(f"<tr><td>{html.escape(key)}</td><td>{value}</td></tr>" for key, value in sorted(counter.items()))

    succeeded = sum(row.get("status") == "succeeded" for row in rows)
    failed = len(rows) - succeeded
    injections = sum(row.get("injection_detected") == "Y" for row in rows)
    contradictions = sum(row.get("contradictions_found") in (
        "ACTUAL_EVIDENCE_CONFLICT", "VICTIM_SOURCE_AMBIGUITY") for row in rows)
    review = sum(row.get("needs_human_review") == "Y" for row in rows)
    blocked = sum(
        str(row.get("verdict") or "").strip().lower() in {"couldn't be analyzed", "insufficient evidence"}
        or int(row.get("evidence_completeness_pct") or 0) == 0
        for row in rows
    )
    analyzed = len(rows) - blocked
    capped_rows = [row for row in rows if str(row.get("ceiling_applied") or "").strip()]
    ceiling_counter = Counter(str(row.get("ceiling_applied")) for row in capped_rows)
    ceiling_rows_html = "".join(
        f"<tr><td>{html.escape(reason)}</td><td>{count}</td></tr>"
        for reason, count in sorted(ceiling_counter.items(), key=lambda kv: (-kv[1], kv[0]))
    ) or "<tr><td colspan='2'>No cases were capped by a confidence ceiling.</td></tr>"
    capped_case_rows = "".join(
        f"<tr><td>{html.escape(str(row['hsd_id']))}</td><td>{row.get('confidence', 0)}%</td>"
        f"<td>{row.get('raw_confidence', 0)}%</td><td>{html.escape(str(row.get('ceiling_applied','')))}</td></tr>"
        for row in sorted(capped_rows, key=lambda row: int(row.get("raw_confidence") or 0), reverse=True)
    ) or "<tr><td colspan='4'>None</td></tr>"
    top_confidence = sorted((row for row in rows if row.get("status") == "succeeded"), key=lambda row: int(row.get("confidence") or 0), reverse=True)[:20]
    top_conflicts = [row for row in rows if row.get("contradictions_found") not in ("", "N")][:20]

    def case_rows(items: List[Dict[str, Any]]) -> str:
        return "".join(
            f"<tr><td>{html.escape(str(row['hsd_id']))}</td><td>{html.escape(str(row.get('verdict','')))}</td>"
            f"<td>{row.get('confidence', 0)}%</td><td>{html.escape(str(row.get('reporting_ip_decoded','')))}</td>"
            f"<td>{html.escape(str(row.get('report_path','')))}</td></tr>"
            for row in items
        ) or "<tr><td colspan='5'>None</td></tr>"

    body = f"""<!doctype html>
<html><head><meta charset='utf-8'><title>NEXUS Bulk Review Summary</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;color:#142b3d;background:#f2f5f9;margin:28px}}h1{{color:#00325a}}h2{{color:#0068b5;margin-top:30px}}.metrics{{display:flex;gap:12px;flex-wrap:wrap}}.metric{{background:#fff;border:1px solid #d8e0e8;border-top:3px solid #0068b5;padding:16px;min-width:150px}}.metric b{{display:block;font-size:26px;color:#0068b5}}table{{border-collapse:collapse;background:#fff;width:100%;max-width:1100px}}th,td{{border:1px solid #d8e0e8;padding:8px;text-align:left}}th{{background:#e9f4fb}}small{{color:#5a6b7a}}</style></head>
<body><h1>NEXUS Bulk Review Queue</h1><small>Read-only query-driven analysis summary</small>
<div class='metrics'><div class='metric'>Total analyzed<b>{len(rows)}</b></div><div class='metric'>Genuinely analyzed<b>{analyzed}</b></div><div class='metric'>Blocked by missing evidence<b>{blocked}</b></div><div class='metric'>Error Injections<b>{injections}</b></div><div class='metric'>Succeeded<b>{succeeded}</b></div><div class='metric'>Failed<b>{failed}</b></div><div class='metric'>Human review<b>{review}</b></div><div class='metric'>Contradictions<b>{contradictions}</b></div><div class='metric'>Confidence-capped<b>{len(capped_rows)}</b></div></div>
<h2>Analysis Availability</h2><table><tr><th>Category</th><th>Count</th><th>Meaning</th></tr><tr><td>Genuinely analyzed</td><td>{analyzed}</td><td>Evidence completeness above 0% and a usable analysis result</td></tr><tr><td>Blocked by missing evidence</td><td>{blocked}</td><td>Insufficient verdict or zero evidence completeness; requires collection/review</td></tr></table>
<h2>Verdict Breakdown</h2><table><tr><th>Verdict</th><th>Count</th></tr>{counts('verdict')}</table>
<h2>Decoded Reporting IP Breakdown</h2><table><tr><th>Reporting IP (decoded)</th><th>Count</th></tr>{counts('reporting_ip_decoded')}</table>
<h2>Platform Breakdown</h2><table><tr><th>Platform</th><th>Count</th></tr>{counts('platform')}</table>
<h2>Confidence Ceilings Applied</h2><small>{len(capped_rows)} of {len(rows)} case(s) were capped below their pre-ceiling score. These are not weak analyses &mdash; resolving the named gap would raise them.</small>
<table><tr><th>Binding Ceiling</th><th>Cases Capped</th></tr>{ceiling_rows_html}</table>
<table><tr><th>HSD</th><th>Capped Confidence</th><th>Pre-ceiling</th><th>Binding Ceiling</th></tr>{capped_case_rows}</table>
<h2>Top 20 Highest-Confidence Cases</h2><table><tr><th>HSD</th><th>Verdict</th><th>Confidence</th><th>Owning IP</th><th>Report</th></tr>{case_rows(top_confidence)}</table>
<h2>Top 20 Contradiction Cases</h2><table><tr><th>HSD</th><th>Verdict</th><th>Confidence</th><th>Owning IP</th><th>Report</th></tr>{case_rows(top_conflicts)}</table>
</body></html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


async def run_bulk(query_ids: List[str], limit: Optional[int], output_dir: Path,
                   resume: bool = False, per_hsd_timeout: int = 120,
                   exporter: Callable[..., Awaitable[List[Dict[str, Any]]]] = export_query_records,
                   analyzer: Callable[..., Awaitable[Dict[str, Any]]] = analyze) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    state_path = output_dir / "bulk_state.json"
    queue_path = output_dir / "bulk_review_queue.csv"
    summary_path = output_dir / "bulk_summary.html"
    state: Dict[str, Any] = {"completed": {}, "query_ids": query_ids}
    if resume and state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    records = await exporter(limit_per_query=max(1, limit or 100000), query_ids=tuple(query_ids), concurrency=3)
    ids = _normalize_ids(records)
    record_by_id = {}
    for record in records:
        key = str(record.get("id") or record.get("hsd_id") or "").strip()
        if key and key not in record_by_id:
            record_by_id[key] = record
    if limit is not None:
        ids = ids[:max(0, limit)]
    rows: Dict[str, Dict[str, Any]] = dict(state.get("completed", {}))
    for hsd_id in ids:
        if resume and hsd_id in rows:
            continue
        record = record_by_id.get(hsd_id)
        try:
            result = await asyncio.wait_for(
                analyzer(hsd_id, "Automated bulk query analysis", fetch_attachments=True),
                timeout=per_hsd_timeout,
            )
            report_path = ""
            if result.get("report_markdown"):
                markdown_path = output_dir / f"hsd_{hsd_id}.md"
                html_path = output_dir / f"hsd_{hsd_id}.html"
                markdown_path.write_text(result["report_markdown"], encoding="utf-8")
                html_path.write_text(
                    render_structured_report_html(result, title=f"NEXUS Bulk Report - HSD {hsd_id}"),
                    encoding="utf-8",
                )
                report_path = str(html_path)
            rows[hsd_id] = _row_from_result(hsd_id, result, report_path, record)
        except Exception as exc:
            tb = traceback.format_exc()
            trace_file = output_dir / f"hsd_{hsd_id}.trace.txt"
            try:
                trace_file.write_text(tb, encoding="utf-8")
            except OSError:
                trace_file = None
            rows[hsd_id] = _failure_row(
                hsd_id, exc, record, trace=tb,
                trace_path=str(trace_file) if trace_file else "")
        state["completed"] = rows
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    ordered = [rows[hsd_id] for hsd_id in ids if hsd_id in rows]
    write_queue(ordered, queue_path)
    write_summary_html(ordered, summary_path)
    return {"rows": ordered, "queue_path": str(queue_path), "summary_path": str(summary_path), "state_path": str(state_path)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run unattended read-only bulk HSD analysis from saved queries")
    parser.add_argument("--query-id", action="append", required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output-dir", type=Path, default=Path("bulk_analysis"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    result = asyncio.run(run_bulk(args.query_id, args.limit, args.output_dir, args.resume, args.timeout))
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=2))
    print(f"Processed rows: {len(result['rows'])}; HSDES writes: DISABLED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
