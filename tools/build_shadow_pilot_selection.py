"""One-shot Phase 3 shadow-pilot artifact builder.

Deterministically selects a stratified candidate set from
cwf_srf_gnr_candidates.csv (recorded BEFORE any NEXUS correctness evaluation),
and writes the pilot selection + a review-template pre-populated with
REVIEW_PENDING. No live retrieval, no reviewer ground truth is invented.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

SRC = Path("cwf_srf_gnr_candidates.csv")
OUT_DIR = Path("audit_outputs")
OUT_DIR.mkdir(exist_ok=True)

# Stratified target per domain (deterministic: first N rows per domain, in file
# order — NOT chosen because NEXUS succeeds on them).
TARGET = {"MCA": 3, "Memory": 3, "BIOS/Boot": 2, "UPI": 3, "PCIe/CXL": 2, "Other": 2}

rows = list(csv.DictReader(SRC.open(encoding="utf-8-sig")))
by_domain: dict[str, list[dict]] = defaultdict(list)
for r in rows:
    by_domain[r.get("domain", "").strip()].append(r)

selected: list[dict] = []
for domain, n in TARGET.items():
    selected.extend(by_domain.get(domain, [])[:n])

# ---- shadow_pilot_selected_cases.csv ----
sel_fields = [
    "hsd_id", "platform", "system_type", "selection_reason",
    "log_source_available", "attachments_available",
    "evidence_completeness_initial", "selected_before_nexus_review", "notes",
]
with (OUT_DIR / "shadow_pilot_selected_cases.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=sel_fields)
    w.writeheader()
    for r in selected:
        attach = (r.get("attachments_present", "") or "").strip()
        w.writerow({
            "hsd_id": r.get("hsd_id", ""),
            "platform": r.get("platform", ""),
            # system_type is UNCLASSIFIED until NEXUS routing runs on live data;
            # the candidate corpus does not assert Cluster vs Benchtop.
            "system_type": "UNCLASSIFIED_PENDING_ROUTING",
            "selection_reason": f"stratified by domain={r.get('domain','')} "
                                f"evidence_score={r.get('evidence_score','')}",
            "log_source_available": "UNKNOWN_OFFLINE",
            "attachments_available": attach or "UNKNOWN",
            "evidence_completeness_initial": "UNKNOWN_NOT_RETRIEVED",
            "selected_before_nexus_review": "YES",
            "notes": "selected before any NEXUS correctness evaluation; live "
                     "retrieval unavailable (offline mode)",
        })

# ---- shadow_pilot_review_template.csv (pre-populated, REVIEW_PENDING) ----
tmpl_fields = [
    "hsd_id", "platform", "system_type", "evidence_complete", "reviewer",
    "review_date", "expected_owner", "expected_owner_family", "expected_bank",
    "expected_mcacod", "expected_mscod", "expected_first_error",
    "missing_evidence", "reviewer_confidence", "nexus_owner",
    "nexus_owner_family", "nexus_bank", "nexus_mcacod", "nexus_mscod",
    "nexus_first_error", "nexus_confidence", "nexus_verdict", "owner_match",
    "owner_family_match", "bank_match", "mcacod_match", "first_error_match",
    "provenance_valid", "verdict_appropriate", "false_confirmed_rca",
    "reviewer_accepts_output", "rejection_reason", "notes",
]
with (OUT_DIR / "shadow_pilot_review_template.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=tmpl_fields)
    w.writeheader()
    for r in selected:
        row = {k: "" for k in tmpl_fields}
        row.update({
            "hsd_id": r.get("hsd_id", ""),
            "platform": r.get("platform", ""),
            "system_type": "UNCLASSIFIED_PENDING_ROUTING",
            "evidence_complete": "UNKNOWN_NOT_RETRIEVED",
            "reviewer": "REVIEW_PENDING",
            "review_date": "REVIEW_PENDING",
            "expected_owner": "REVIEW_PENDING",
            "expected_owner_family": "REVIEW_PENDING",
            "expected_bank": "REVIEW_PENDING",
            "expected_mcacod": "REVIEW_PENDING",
            "expected_mscod": "REVIEW_PENDING",
            "expected_first_error": "REVIEW_PENDING",
            "missing_evidence": "REVIEW_PENDING",
            "reviewer_confidence": "REVIEW_PENDING",
            # NEXUS could not run against live HSDES in this environment.
            "nexus_owner": "NOT_RETRIEVED_OFFLINE",
            "nexus_owner_family": "NOT_RETRIEVED_OFFLINE",
            "nexus_bank": "NOT_RETRIEVED_OFFLINE",
            "nexus_mcacod": "NOT_RETRIEVED_OFFLINE",
            "nexus_mscod": "NOT_RETRIEVED_OFFLINE",
            "nexus_first_error": "NOT_RETRIEVED_OFFLINE",
            "nexus_confidence": "N/A",
            "nexus_verdict": "NOT_RETRIEVED_OFFLINE",
            "owner_match": "NOT_COMPARABLE",
            "owner_family_match": "NOT_COMPARABLE",
            "bank_match": "NOT_COMPARABLE",
            "mcacod_match": "NOT_COMPARABLE",
            "first_error_match": "NOT_COMPARABLE",
            "provenance_valid": "NOT_COMPARABLE",
            "verdict_appropriate": "NOT_COMPARABLE",
            "false_confirmed_rca": "0",
            "reviewer_accepts_output": "REVIEW_PENDING",
            "rejection_reason": "",
            "notes": "live HSDES retrieval unavailable (offline mode); reviewer "
                     "ground truth not yet collected",
        })
        w.writerow(row)

print(f"selected {len(selected)} cases across domains: "
      + ", ".join(f"{d}={len(by_domain.get(d, [])[:n])}" for d, n in TARGET.items()))
print("wrote audit_outputs/shadow_pilot_selected_cases.csv")
print("wrote audit_outputs/shadow_pilot_review_template.csv")
