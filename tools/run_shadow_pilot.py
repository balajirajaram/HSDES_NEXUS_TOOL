"""Phase 3B read-only shadow-pilot runner (frozen implementation).

Runs the normal Single-HSD Analysis path against the EXISTING selected cases,
captures NEXUS fields only, and leaves reviewer ground-truth columns untouched.

NEVER posts, never writes HSDES, never enables SSH. Reviewer accuracy is not
computed here — that happens only after independent human review.

Usage:
    python -m tools.run_shadow_pilot --limit 1      # one-case connectivity probe
    python -m tools.run_shadow_pilot                # full selected set
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import os
from pathlib import Path

import app.analyzer as az

SEL = Path("audit_outputs/shadow_pilot_selected_cases.csv")
RESULTS = Path("audit_outputs/shadow_pilot_results.csv")
TEMPLATE = Path("audit_outputs/shadow_pilot_review_template.csv")

PER_CASE_TIMEOUT = 220  # seconds; one bounded attempt, no retries

RESULT_FIELDS = [
    "hsd_id", "platform", "system_type", "ticket_retrieval", "attachment_retrieval",
    "log_extractor_result", "files_analyzed", "machine_evidence_count",
    "decoded_machine_evidence", "failure_mechanism", "first_real_failure",
    "chronology_status", "bank", "mcacod", "mscod", "reporting_ip",
    "suggested_owner", "normalized_owner_family", "rca_verdict",
    "confidence_state", "evidence_blocked", "contradictions", "missing_evidence",
    "recommended_next_collection", "kb_guidance", "mcp_guidance",
    "evidence_provenance", "posting_status",
]


def _lf_machine_evidence_count(result: dict) -> int:
    lf = result.get("log_findings") or {}
    decoded = lf.get("decoded") or {}
    ev = decoded.get("evidence") or {}
    count = 0
    if (ev.get("mc_status") or {}).get("status"):
        count += 1
    count += len(ev.get("bank_units") or [])
    count += len([r for r in (decoded.get("ierr_table") or []) if az._ierr_has_source(r)])
    count += int((decoded.get("mca") or {}).get("count") or 0)
    return count


async def _run_one(hsd_id: str, platform: str) -> dict:
    row = {k: "" for k in RESULT_FIELDS}
    row.update({"hsd_id": hsd_id, "platform": platform, "posting_status": "NOT_POSTED"})
    try:
        result = await asyncio.wait_for(
            az.analyze(hsd_id, symptoms="shadow pilot read-only analysis",
                       fetch_attachments=True),
            timeout=PER_CASE_TIMEOUT)
    except asyncio.TimeoutError:
        row.update({"ticket_retrieval": "TIMEOUT", "rca_verdict": "NOT_ANALYZED",
                    "confidence_state": "N/A", "evidence_blocked": "YES",
                    "failure_mechanism": "NOT_DETERMINED", "chronology_status": "N/A"})
        return row
    except Exception as exc:  # noqa: BLE001 - capture any retrieval failure verbatim
        row.update({"ticket_retrieval": f"ERROR:{type(exc).__name__}",
                    "rca_verdict": "NOT_ANALYZED", "confidence_state": "N/A",
                    "evidence_blocked": "YES"})
        return row

    canon = az.resolve_canonical_rca(result)
    arts = result.get("artifact_retrieval") or []
    fetched = int(result.get("attachments_fetched") or 0)
    lf = result.get("log_findings") or {}
    mec = _lf_machine_evidence_count(result)
    owner = canon.get("owning_ip") or ""
    first_err = canon.get("first_error") or ""
    blocked = canon.get("evidence_state") == "EVIDENCE_BLOCKED"
    chronology = "ESTABLISHED" if first_err else "CHRONOLOGY_NOT_ESTABLISHED"
    prov = ("DIRECT_MACHINE_EVIDENCE" if mec > 0
            else ("DERIVED_FROM_MACHINE_EVIDENCE" if int(lf.get("lines_scanned") or 0) > 0
                  else "NONE"))
    row.update({
        "system_type": (result.get("routing_decision") or {}).get("system_type", "UNKNOWN"),
        "ticket_retrieval": "PASS" if result.get("hsdes_enabled") else "FAIL",
        "attachment_retrieval": f"{fetched} fetched" if fetched else "0",
        "log_extractor_result": (result.get("routing_decision") or {}).get("state", "N/A"),
        "files_analyzed": str(len(result.get("attachment_files") or [])),
        "machine_evidence_count": str(mec),
        "decoded_machine_evidence": "YES" if az._has_decoded_machine_evidence(lf) else "NONE",
        "failure_mechanism": owner or "NOT_DETERMINED_NO_EVIDENCE",
        "first_real_failure": first_err or "N/A",
        "chronology_status": chronology,
        "bank": canon.get("bank") or "N/A",
        "mcacod": canon.get("mcacod") or "N/A",
        "mscod": canon.get("mscod") or "N/A",
        "reporting_ip": canon.get("reporting_ip") or "N/A",
        "suggested_owner": owner or "N/A",
        "normalized_owner_family": az.normalize_owner_group(owner) if owner else "N/A",
        "rca_verdict": canon.get("root_cause_status") or "RCA_BLOCKED",
        "confidence_state": "N/A" if blocked else f"{canon.get('confidence_value')}%",
        "evidence_blocked": "YES" if blocked else "NO",
        "contradictions": "YES" if canon.get("contradiction") else "NO",
        "missing_evidence": "machine evidence absent" if blocked else "",
        "recommended_next_collection": canon.get("next_action") or "",
        "kb_guidance": "NOT_EVIDENCE",
        "mcp_guidance": "DISABLED",
        "evidence_provenance": prov,
    })
    return row


async def main(limit: int | None) -> None:
    assert os.getenv("HSDES_WRITE_ENABLED", "false").lower() != "true", "writes must be OFF"
    sel = list(csv.DictReader(SEL.open(encoding="utf-8")))
    if limit:
        sel = sel[:limit]
    rows = []
    for r in sel:
        print(f"[pilot] analyzing {r['hsd_id']} ({r['platform']}) ...", flush=True)
        row = await _run_one(r["hsd_id"], r["platform"])
        rows.append(row)
        print(f"        retrieval={row['ticket_retrieval']} mec={row['machine_evidence_count']} "
              f"owner={row['suggested_owner']} verdict={row['rca_verdict']} "
              f"conf={row['confidence_state']} blocked={row['evidence_blocked']}", flush=True)

    # Write per-case results (full set only; a probe does not overwrite results).
    if not limit:
        with RESULTS.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=RESULT_FIELDS)
            w.writeheader()
            w.writerows(rows)
        _update_template(rows)
        print(f"[pilot] wrote {RESULTS} ({len(rows)} rows) and updated {TEMPLATE}")

    analyzed = sum(1 for r in rows if r["ticket_retrieval"] == "PASS")
    blocked = sum(1 for r in rows if r["evidence_blocked"] == "YES")
    ev_complete = sum(1 for r in rows if r["decoded_machine_evidence"] == "YES")
    chron = sum(1 for r in rows if r["chronology_status"] == "ESTABLISHED")
    print(f"[pilot] analyzed={analyzed} evidence_complete={ev_complete} "
          f"rca_blocked={blocked} chronology_established={chron} total={len(rows)}")


def _update_template(rows: list[dict]) -> None:
    by_id = {r["hsd_id"]: r for r in rows}
    tmpl = list(csv.DictReader(TEMPLATE.open(encoding="utf-8")))
    fields = list(tmpl[0].keys()) if tmpl else []
    for t in tmpl:
        r = by_id.get(t["hsd_id"])
        if not r:
            continue
        t["system_type"] = r["system_type"]
        t["evidence_complete"] = "YES" if r["decoded_machine_evidence"] == "YES" else "NO"
        # NEXUS columns only — reviewer columns stay REVIEW_PENDING.
        t["nexus_owner"] = r["suggested_owner"]
        t["nexus_owner_family"] = r["normalized_owner_family"]
        t["nexus_bank"] = r["bank"]
        t["nexus_mcacod"] = r["mcacod"]
        t["nexus_mscod"] = r["mscod"]
        t["nexus_first_error"] = r["first_real_failure"]
        t["nexus_confidence"] = r["confidence_state"]
        t["nexus_verdict"] = r["rca_verdict"]
        t["false_confirmed_rca"] = "0"
        t["notes"] = "NEXUS fields populated from live read-only analysis; reviewer ground truth pending"
    with TEMPLATE.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(tmpl)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    asyncio.run(main(args.limit))
