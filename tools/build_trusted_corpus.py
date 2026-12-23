"""Phase 8 corpus/tier/output builder (offline, read-only; no NEXUS changes).

Reads trusted_hsd_progress.csv + trusted_cases/*.json + trusted_hsd_seed_cases.csv
and emits the trusted-corpus CSVs. Tiering is evidence-based and conservative.
"""
from __future__ import annotations

import csv
import glob
import json
from pathlib import Path

OUT = Path("audit_outputs")
prog = {r["hsd_id"]: r for r in csv.DictReader((OUT / "trusted_hsd_progress.csv").open(encoding="utf-8"))}
seed = {r["hsd_id"]: r for r in csv.DictReader((OUT / "trusted_hsd_seed_cases.csv").open(encoding="utf-8"))}
cases = {}
for f in glob.glob("audit_outputs/trusted_cases/*.json"):
    d = json.load(open(f, encoding="utf-8"))
    cases[d["hsd_id"]] = d

INCOMPLETE = {"TIMEOUT", "AUTH_FAILURE", "THROTTLED", "ENUMERATION_FAILED", "ANALYSIS_FAILED", "DOWNLOAD_FAILED"}


def assess(hid):
    pr = prog.get(hid, {})
    rs = pr.get("retrieval_status", "NOT_STARTED")
    c = cases.get(hid, {})
    p1 = c.get("pass1_blind_decoded_evidence") or {}
    h = c.get("pass2_historical_claims") or {}
    mec = bool(p1.get("machine_evidence_present"))
    owner = (p1.get("owning_ip") or "N/A")
    fam = (p1.get("owner_family") or "N/A")
    if rs in INCOMPLETE or pr.get("blind_reconstruction_status") == "INCOMPLETE_RETRIEVAL":
        return dict(tier="INCOMPLETE_RETRIEVAL", support="INSUFFICIENT_EVIDENCE",
                    validation_eligible="NO", kb="NONE_RETRY_QUEUE",
                    review="YES", mec=mec, owner=owner, fam=fam, h=h,
                    reason="retrieval incomplete (not no-evidence)")
    if mec and owner != "N/A":
        norm_bug = ("uncore" in owner.lower() and fam == "core")
        return dict(tier="B", support="PARTIALLY_SUPPORTED",
                    validation_eligible="CANDIDATE", kb="GUIDANCE_ONLY",
                    review="YES" if norm_bug else "NO", mec=mec, owner=owner, fam=fam, h=h,
                    reason=("NORMALIZATION defect: Memory owner normalized to core via 'unCORE'"
                            if norm_bug else "machine evidence present; WORKING HYPOTHESIS owner"))
    if mec and owner == "N/A":
        return dict(tier="E", support="INSUFFICIENT_EVIDENCE",
                    validation_eligible="NO", kb="NONE", review="YES", mec=mec, owner=owner, fam=fam, h=h,
                    reason="partial/decoded evidence but no owner resolved")
    # mec False, retrieval ok -> RCA_BLOCKED, escape_analysis non-RCA ticket
    return dict(tier="F", support="NON_RCA_CASE",
                validation_eligible="NO", kb="DOMAIN_KNOWLEDGE", review="NO", mec=mec, owner=owner, fam=fam, h=h,
                reason=f"escape_analysis / {h.get('component','')} ; no MCA machine evidence -> domain knowledge")


rows = []
for hid in seed:
    a = assess(hid)
    pr = prog.get(hid, {})
    h = a["h"]
    rows.append(dict(
        hsd_id=hid, batch_id=seed[hid]["batch_id"], domain=seed[hid]["domain"],
        retrieval_status=pr.get("retrieval_status", ""),
        enumeration_state=pr.get("attachment_enumeration_state", ""),
        machine_evidence=("YES" if a["mec"] else "NO"),
        pass1_owner=a["owner"], pass1_owner_family=a["fam"],
        pass1_bank=(cases.get(hid, {}).get("pass1_blind_decoded_evidence", {}) or {}).get("bank", "N/A"),
        pass1_mcacod=(cases.get(hid, {}).get("pass1_blind_decoded_evidence", {}) or {}).get("mcacod", "N/A"),
        pass1_verdict=(cases.get(hid, {}).get("pass1_blind_decoded_evidence", {}) or {}).get("verdict", "N/A"),
        hist_report_type=h.get("report_type", ""), hist_component=h.get("component", ""),
        hist_assignee=h.get("owner", ""), hist_status=h.get("status", ""),
        historical_support=a["support"], trust_tier=a["tier"],
        validation_eligible=a["validation_eligible"], kb_disposition=a["kb"],
        human_review=a["review"], reason=a["reason"],
    ))

# trusted_hsd_corpus.csv
with (OUT / "trusted_hsd_corpus.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

# trusted_validation_cases.csv (candidates only; contamination noted separately)
val = [r for r in rows if r["validation_eligible"] == "CANDIDATE"]
with (OUT / "trusted_validation_cases.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["hsd_id", "domain", "pass1_owner", "pass1_owner_family",
        "pass1_bank", "pass1_mcacod", "pass1_verdict", "answer_key_exposure", "validation_computable", "notes"])
    w.writeheader()
    for r in val:
        w.writerow(dict(hsd_id=r["hsd_id"], domain=r["domain"], pass1_owner=r["pass1_owner"],
            pass1_owner_family=r["pass1_owner_family"], pass1_bank=r["pass1_bank"], pass1_mcacod=r["pass1_mcacod"],
            pass1_verdict=r["pass1_verdict"], answer_key_exposure="CANNOT_GUARANTEE",
            validation_computable="NO",
            notes="NEXUS reads ticket comments (historical conclusions) as context; blind isolation not guaranteed -> BLIND_VALIDATION_CONTAMINATED; no independent human answer key"))

# trusted_knowledge_cases.csv (guidance-only + domain-knowledge)
with (OUT / "trusted_knowledge_cases.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["hsd_id", "domain", "trust_tier", "kb_disposition", "hist_component", "reason"])
    w.writeheader()
    for r in rows:
        if r["kb_disposition"] in ("GUIDANCE_ONLY", "DOMAIN_KNOWLEDGE"):
            w.writerow(dict(hsd_id=r["hsd_id"], domain=r["domain"], trust_tier=r["trust_tier"],
                kb_disposition=r["kb_disposition"], hist_component=r["hist_component"], reason=r["reason"]))

# kb_promotion_candidates.csv (NO auto promotion)
with (OUT / "kb_promotion_candidates.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["hsd_id", "trust_tier", "candidate_type", "auto_promote", "requires_approval", "evidence", "notes"])
    w.writeheader()
    for r in rows:
        if r["trust_tier"] == "B":
            ct = "GUIDANCE_ONLY"
        elif r["trust_tier"] == "F":
            ct = "DOMAIN_KNOWLEDGE_ONLY"
        elif r["trust_tier"] == "E":
            ct = "NEGATIVE_KNOWLEDGE_RCA_BLOCKED"
        else:
            continue
        w.writerow(dict(hsd_id=r["hsd_id"], trust_tier=r["trust_tier"], candidate_type=ct,
            auto_promote="NO", requires_approval="YES",
            evidence=f"bank={r['pass1_bank']} mcacod={r['pass1_mcacod']} owner={r['pass1_owner']}",
            notes=r["reason"]))

# domain_review_queue.csv
with (OUT / "domain_review_queue.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["hsd_id", "domain", "trust_tier", "retrieval_status",
        "technical_question", "missing_or_conflicting_evidence", "suggested_reviewer"])
    w.writeheader()
    for r in rows:
        if r["human_review"] != "YES":
            continue
        if r["trust_tier"] == "INCOMPLETE_RETRIEVAL":
            q = "Retrieval did not complete (throttle/stall). Re-run read-only during a quiet window; does this HSD carry decodable MCA machine evidence?"
            miss = f"retrieval_status={r['retrieval_status']}"
        elif "NORMALIZATION defect" in r["reason"]:
            q = ("Decoded owner is DDR_MCCHAN7 (Memory, Uncore) but NEXUS normalized the owner FAMILY to 'core' "
                 "(because 'core' is a substring of 'unCORE'). Does the Bank/MCACOD establish MEMORY ownership, "
                 "and should the owner-family normalizer treat 'Uncore' as non-Core?")
            miss = "owner-family normalization collision (Memory->core)"
        elif r["trust_tier"] == "E":
            q = "Partial retrieval: decoded evidence present but no owner resolved. Is the full attachment set needed to establish ownership?"
            miss = "partial attachment retrieval"
        else:
            q = "Review trust tier (B): machine evidence present, WORKING HYPOTHESIS. Is owner evidence-confirmed?"
            miss = "verdict is hypothesis, not confirmed"
        w.writerow(dict(hsd_id=r["hsd_id"], domain=r["domain"], trust_tier=r["trust_tier"],
            retrieval_status=r["retrieval_status"], technical_question=q,
            missing_or_conflicting_evidence=miss, suggested_reviewer=r["hist_assignee"] or "domain owner"))

# trusted_case_nexus_defects.csv (evidence-supported, NOT implemented)
with (OUT / "trusted_case_nexus_defects.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["defect_id", "first_wrong_stage", "hsd_ids", "evidence", "reproducible", "recommended_fix", "implement_now"])
    w.writeheader()
    w.writerow(dict(defect_id="D1-NORMALIZATION-UNCORE", first_wrong_stage="NORMALIZATION",
        hsd_ids="14028673943", evidence="owner DDR_MCCHAN7 (Memory (Uncore)) -> family 'core' via 'core' substring of 'unCORE'",
        reproducible="YES (same class as prior Punit->core defect)",
        recommended_fix="FIXED Phase 9: owner-family normalizer now uses word-boundary token matching; 'core' no longer matches inside 'uncore'",
        implement_now="DONE_PHASE9"))
    w.writerow(dict(defect_id="D2-DECODE-CPU-STALL", first_wrong_stage="RETRIEVAL/ANALYSIS (decode bounding)",
        hsd_ids="14028673965", evidence="decode ran ~1201 CPU-s over ~28 min; asyncio soft timeout starved by GIL could not bound it",
        reproducible="OBSERVED (1 case)",
        recommended_fix="bound decode with a hard process-level timeout (separate process) rather than an async wait_for",
        implement_now="NO"))
    w.writerow(dict(defect_id="D3-BACKEND-AUTH-THROTTLE", first_wrong_stage="RETRIEVAL (external backend)",
        hsd_ids="14028673940;14028673955;14028673938;14028673960;14028674036;14028674219",
        evidence="6 consecutive get_article AUTH failures after sustained load -> transient throttling",
        reproducible="YES under load", recommended_fix="paced retrieval + explicit 429/Retry-After handling (backend escalation already filed)",
        implement_now="NO"))

from collections import Counter
print("tier_distribution:", dict(Counter(r["trust_tier"] for r in rows)))
print("validation_candidates:", [r["hsd_id"] for r in val])
print("wrote: trusted_hsd_corpus.csv, trusted_validation_cases.csv, trusted_knowledge_cases.csv,")
print("       kb_promotion_candidates.csv, domain_review_queue.csv, trusted_case_nexus_defects.csv")
