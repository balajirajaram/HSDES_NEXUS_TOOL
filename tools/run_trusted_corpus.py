"""Phase 8 trusted-corpus processor (READ-ONLY).

Processes ONE batch of seed HSDs. For each HSD it:
  - captures Pass-1 BLIND decoded machine evidence (from NEXUS analyze, which
    derives owner/bank/MCACOD from machine evidence, not historical text),
  - captures Pass-2 historical fields (component/owner/status/text) SEPARATELY,
  - checkpoints immediately to audit_outputs/trusted_hsd_progress.csv (append-only),
  - writes a per-case JSON under audit_outputs/trusted_cases/<hsd>.json.

NEVER posts, updates, changes status, or does SSH. Respects the configured
attachment caps. Stops the batch on repeated throttling/timeouts.

Usage: python -m tools.run_trusted_corpus --batch 1
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import app.analyzer as az
from app.hsdes_client import HSDESClient

OUT = Path("audit_outputs")
PROG = OUT / "trusted_hsd_progress.csv"
SEED = OUT / "trusted_hsd_seed_cases.csv"
CASE_DIR = OUT / "trusted_cases"

PER_HSD_TIMEOUT = 140  # bounded; never raised to force completion

PROG_FIELDS = [
    "hsd_id", "batch_id", "started_at", "completed_at", "retrieval_status",
    "retrieval_completeness", "attachment_enumeration_state",
    "blind_reconstruction_status", "historical_comparison_status",
    "trust_assessment_status", "output_checkpointed", "retry_required",
    "failure_stage", "notes",
]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed_rows():
    return list(csv.DictReader(SEED.open(encoding="utf-8")))


def _completed_ids() -> set:
    if not PROG.exists():
        return set()
    done = set()
    for r in csv.DictReader(PROG.open(encoding="utf-8")):
        # Skip anything already checkpointed (success OR preserved failure) so a
        # failed/stalled HSD is never auto-retried.
        if r.get("output_checkpointed") == "YES":
            done.add(r.get("hsd_id"))
    return done


def _append_checkpoint(row: dict) -> None:
    new = not PROG.exists()
    with PROG.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PROG_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in PROG_FIELDS})
        fh.flush()


def _classify_exc(exc: Exception) -> tuple[str, str]:
    s = f"{type(exc).__name__}: {exc}".lower()
    if "429" in s or "throttl" in s or "rate limit" in s or "too many" in s:
        return "THROTTLED", "RETRIEVAL"
    if "401" in s or "403" in s or "auth" in s or "negotiate" in s:
        return "AUTH_FAILURE", "RETRIEVAL"
    return "ANALYSIS_FAILED", "ANALYSIS"


async def _process_one(hsd_id: str, batch_id: str) -> dict:
    started = _now()
    client = HSDESClient()
    historical = {}
    # Pass-2 source fields captured separately (fast, cheap read).
    try:
        rec = await asyncio.wait_for(client.get_article(hsd_id), timeout=60)
    except asyncio.TimeoutError:
        return {"hsd_id": hsd_id, "batch_id": batch_id, "started_at": started,
                "completed_at": _now(), "retrieval_status": "TIMEOUT",
                "retrieval_completeness": "none", "attachment_enumeration_state": "NOT_ATTEMPTED",
                "blind_reconstruction_status": "RCA_BLOCKED", "historical_comparison_status": "N/A",
                "trust_assessment_status": "INCOMPLETE_RETRIEVAL", "output_checkpointed": "YES",
                "retry_required": "YES", "failure_stage": "RETRIEVAL (metadata)", "notes": "get_article timeout"}
    except Exception as exc:  # noqa: BLE001
        rs, stage = _classify_exc(exc)
        return {"hsd_id": hsd_id, "batch_id": batch_id, "started_at": started,
                "completed_at": _now(), "retrieval_status": rs, "retrieval_completeness": "none",
                "attachment_enumeration_state": "NOT_ATTEMPTED", "blind_reconstruction_status": "RCA_BLOCKED",
                "historical_comparison_status": "N/A", "trust_assessment_status": "INCOMPLETE_RETRIEVAL",
                "output_checkpointed": "YES", "retry_required": "YES", "failure_stage": stage,
                "notes": f"get_article {type(exc).__name__}"}
    if isinstance(rec, dict) and rec.get("error"):
        rs, stage = _classify_exc(RuntimeError(str(rec.get("error"))))
        return {"hsd_id": hsd_id, "batch_id": batch_id, "started_at": started,
                "completed_at": _now(), "retrieval_status": rs, "retrieval_completeness": "none",
                "attachment_enumeration_state": "NOT_ATTEMPTED", "blind_reconstruction_status": "RCA_BLOCKED",
                "historical_comparison_status": "N/A", "trust_assessment_status": "INCOMPLETE_RETRIEVAL",
                "output_checkpointed": "YES", "retry_required": "YES", "failure_stage": stage,
                "notes": "get_article error"}
    historical = {
        "title": rec.get("title", ""), "component": rec.get("component", ""),
        "owner": rec.get("owner", ""), "status": rec.get("status", ""),
        "report_type": rec.get("report_type", ""), "reason": rec.get("reason", ""),
        "comments_count": len(rec.get("comments_structured") or []),
    }

    # Pass-1 blind decoded evidence via NEXUS analyze (bounded).
    try:
        result = await asyncio.wait_for(
            az.analyze(hsd_id, symptoms="phase8 trusted corpus (read-only)",
                       fetch_attachments=True), timeout=PER_HSD_TIMEOUT)
    except asyncio.TimeoutError:
        _write_case(hsd_id, historical, None, "TIMEOUT")
        return {"hsd_id": hsd_id, "batch_id": batch_id, "started_at": started,
                "completed_at": _now(), "retrieval_status": "TIMEOUT",
                "retrieval_completeness": "partial", "attachment_enumeration_state": "UNKNOWN",
                "blind_reconstruction_status": "INCOMPLETE_RETRIEVAL", "historical_comparison_status": "DEFERRED",
                "trust_assessment_status": "INCOMPLETE_RETRIEVAL", "output_checkpointed": "YES",
                "retry_required": "YES", "failure_stage": "RETRIEVAL (attachments/decode)",
                "notes": "analyze timeout; historical preserved"}
    except Exception as exc:  # noqa: BLE001
        rs, stage = _classify_exc(exc)
        _write_case(hsd_id, historical, None, rs)
        return {"hsd_id": hsd_id, "batch_id": batch_id, "started_at": started,
                "completed_at": _now(), "retrieval_status": rs, "retrieval_completeness": "partial",
                "attachment_enumeration_state": "UNKNOWN", "blind_reconstruction_status": "INCOMPLETE_RETRIEVAL",
                "historical_comparison_status": "DEFERRED", "trust_assessment_status": "INCOMPLETE_RETRIEVAL",
                "output_checkpointed": "YES", "retry_required": "YES", "failure_stage": stage,
                "notes": f"analyze {type(exc).__name__}"}

    canon = az.resolve_canonical_rca(result)
    lf = result.get("log_findings") or {}
    enum_state = result.get("attachment_enumeration_state", "SUCCESS")
    fetched = int(result.get("attachments_fetched") or 0)
    md = result.get("report_markdown") or ""
    partial = "[PARTIAL_ATTACHMENT" in md or "PARTIAL_ATTACHMENT" in json.dumps(lf)[:0]
    blocked = canon.get("evidence_state") == "EVIDENCE_BLOCKED"
    pass1 = {
        "owning_ip": canon.get("owning_ip") or "N/A",
        "owner_family": az.normalize_owner_group(canon.get("owning_ip")) if canon.get("owning_ip") else "N/A",
        "bank": canon.get("bank") or "N/A", "mcacod": canon.get("mcacod") or "N/A",
        "mscod": canon.get("mscod") or "N/A", "reporting_ip": canon.get("reporting_ip") or "N/A",
        "first_error": canon.get("first_error") or "N/A",
        "chronology": "ESTABLISHED" if canon.get("first_error") else "CHRONOLOGY_NOT_ESTABLISHED",
        "verdict": canon.get("root_cause_status") or "RCA_BLOCKED",
        "confidence_state": "N/A" if blocked else f"{canon.get('confidence_value')}",
        "evidence_blocked": blocked,
        "machine_evidence_present": az._has_decoded_machine_evidence(lf),
        "lines_scanned": int(lf.get("lines_scanned") or 0),
        "attachments_fetched": fetched,
        "contradiction": bool(canon.get("contradiction")),
        "next_action": canon.get("next_action") or "",
    }
    retrieval_status = "PARTIAL" if partial else ("ENUMERATION_FAILED" if enum_state == "ENUMERATION_FAILED" else "SUCCESS")
    _write_case(hsd_id, historical, pass1, retrieval_status)
    blind = "RCA_BLOCKED" if pass1["evidence_blocked"] else "BLIND_RECONSTRUCTION_COMPLETE"
    return {"hsd_id": hsd_id, "batch_id": batch_id, "started_at": started,
            "completed_at": _now(), "retrieval_status": retrieval_status,
            "retrieval_completeness": "partial" if partial else "full",
            "attachment_enumeration_state": enum_state, "blind_reconstruction_status": blind,
            "historical_comparison_status": "READY", "trust_assessment_status": "READY",
            "output_checkpointed": "YES", "retry_required": "NO", "failure_stage": "",
            "notes": f"owner={pass1['owning_ip']} verdict={pass1['verdict']} mec={pass1['machine_evidence_present']}"}


def _write_case(hsd_id: str, historical: dict, pass1, retrieval_status: str) -> None:
    CASE_DIR.mkdir(exist_ok=True)
    (CASE_DIR / f"{hsd_id}.json").write_text(json.dumps({
        "hsd_id": hsd_id, "retrieval_status": retrieval_status,
        "pass1_blind_decoded_evidence": pass1,
        "pass2_historical_claims": historical,
    }, indent=2), encoding="utf-8")


async def main(batch: str) -> None:
    assert os.getenv("HSDES_WRITE_ENABLED", "false").lower() != "true", "writes must be OFF"
    seed = [r for r in _seed_rows() if r["batch_id"] == str(batch)]
    done = _completed_ids()
    consec_fail = 0
    for r in seed:
        hsd = r["hsd_id"]
        if hsd in done:
            print(f"[trusted] skip {hsd} (already completed)", flush=True)
            continue
        print(f"[trusted] processing {hsd} (batch {batch}, {r['domain']}) ...", flush=True)
        row = await _process_one(hsd, str(batch))
        _append_checkpoint(row)
        print(f"        {row['retrieval_status']} | {row['blind_reconstruction_status']} | {row['notes']}", flush=True)
        if row["retrieval_status"] in ("TIMEOUT", "THROTTLED"):
            consec_fail += 1
        else:
            consec_fail = 0
        if consec_fail >= 2:
            print("BATCH_PAUSED_BACKEND_THROTTLING", flush=True)
            return
    print(f"[trusted] batch {batch} complete", flush=True)


async def main_single(hsd_id: str) -> None:
    assert os.getenv("HSDES_WRITE_ENABLED", "false").lower() != "true", "writes must be OFF"
    if hsd_id in _completed_ids():
        print(f"[trusted] skip {hsd_id} (already checkpointed)", flush=True)
        return
    seed = {r["hsd_id"]: r for r in _seed_rows()}
    batch_id = seed.get(hsd_id, {}).get("batch_id", "")
    print(f"[trusted] processing {hsd_id} (single) ...", flush=True)
    row = await _process_one(hsd_id, str(batch_id))
    _append_checkpoint(row)
    print(f"        {row['retrieval_status']} | {row['blind_reconstruction_status']} | {row['notes']}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch")
    ap.add_argument("--single", help="process exactly one HSD id and exit")
    args = ap.parse_args()
    if args.single:
        asyncio.run(main_single(args.single))
    else:
        asyncio.run(main(args.batch))
