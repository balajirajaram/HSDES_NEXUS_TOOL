"""Phase 10 paced recovery of the 7 incomplete trusted-corpus HSDs (READ-ONLY).

One HSD per subprocess with a HARD process-level wall-clock limit (so a GIL-bound
decode stall cannot hang the parent). Stops on auth/throttle. No NEXUS code change,
no writes/SSH/posting/KB promotion.
"""
from __future__ import annotations

import csv
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("audit_outputs")
PROG = OUT / "trusted_hsd_progress.csv"
SEED = {r["hsd_id"]: r for r in csv.DictReader((OUT / "trusted_hsd_seed_cases.csv").open(encoding="utf-8"))}
PY = sys.executable
HARD_LIMIT = 170  # seconds; hard kill (bounds even a GIL-stalled decode)

TARGETS = ["14028673965", "14028673940", "14028673955",
           "14028673938", "14028673960", "14028674036", "14028674219"]

FIELDS = ["hsd_id", "batch_id", "started_at", "completed_at", "retrieval_status",
          "retrieval_completeness", "attachment_enumeration_state",
          "blind_reconstruction_status", "historical_comparison_status",
          "trust_assessment_status", "output_checkpointed", "retry_required",
          "failure_stage", "notes"]


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _drop_rows(ids):
    rows = list(csv.DictReader(PROG.open(encoding="utf-8")))
    keep = [r for r in rows if r["hsd_id"] not in ids]
    with PROG.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(keep)


def _append(row):
    with PROG.open("a", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=FIELDS).writerow({k: row.get(k, "") for k in FIELDS})


def _last_status(hid):
    st = None
    for r in csv.DictReader(PROG.open(encoding="utf-8")):
        if r["hsd_id"] == hid:
            st = r["retrieval_status"]
    return st


def main():
    _drop_rows(set(TARGETS))  # clear only the 7 incomplete rows; keep the 16 complete
    for hid in TARGETS:
        batch = SEED.get(hid, {}).get("batch_id", "")
        print(f"[phase10] {hid} (hard limit {HARD_LIMIT}s) ...", flush=True)
        try:
            subprocess.run([PY, "-m", "tools.run_trusted_corpus", "--single", hid],
                           timeout=HARD_LIMIT, check=False)
        except subprocess.TimeoutExpired:
            # Child hard-killed by the timeout; preserve as a decode CPU-bound stall.
            _append({"hsd_id": hid, "batch_id": batch, "started_at": _now(), "completed_at": _now(),
                     "retrieval_status": "TIMEOUT", "retrieval_completeness": "partial",
                     "attachment_enumeration_state": "UNKNOWN",
                     "blind_reconstruction_status": "INCOMPLETE_RETRIEVAL",
                     "historical_comparison_status": "DEFERRED",
                     "trust_assessment_status": "INCOMPLETE_RETRIEVAL",
                     "output_checkpointed": "YES", "retry_required": "YES",
                     "failure_stage": "DECODE_CPU_BOUND",
                     "notes": f"hard wall-clock kill {HARD_LIMIT}s; NOT no-evidence"})
            print(f"        HARD-KILLED (DECODE_CPU_BOUND) -> checkpointed TIMEOUT", flush=True)
        st = _last_status(hid)
        print(f"        checkpoint retrieval_status={st}", flush=True)
        if st in ("AUTH_FAILURE", "THROTTLED"):
            print("BATCH_PAUSED_BACKEND_THROTTLING", flush=True)
            return
    print("[phase10] recovery run complete", flush=True)


if __name__ == "__main__":
    main()
