"""Stage 2 (cheap metadata value filter) + deliverable scaffolding. Reads only the local Q3 raw rows; writes ids/classes only to audit_outputs."""
import collections, csv, json, os, re, sys
from datetime import datetime, timezone

DEV = os.environ.get("PL_DEV_ROOT", os.getcwd())
PROD = os.environ["PL_PROD_ROOT"]
OUT = os.path.join(DEV, "audit_outputs", "production_learning")
sys.path.insert(0, DEV)
try:
    from platform_taxonomy import normalize_platform
except Exception:
    normalize_platform = lambda x: x

QUERIES = [("Q1", "16026853717"), ("Q2", "16027811005"), ("Q3", "16022833305"), ("Q4", "14012297882")]
rows = {}
for label, qid in QUERIES:
    p = os.path.join(PROD, "inventory", f"raw_{qid}.jsonl")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                rows.setdefault(str(r["id"]), {"row": r, "queries": []})["queries"].append(f"{label}:{qid}")

MACHINE = [("MCE", r"\bMCE\b|\bMCA\b|machine.?check"), ("IERR", r"\bIERR\b|\bMCERR\b"), ("SHUTDOWN_ERROR", r"shutdown_?error"),
           ("MCACOD_MSCOD", r"MCACOD|MSCOD|MCi_STATUS"), ("CRASHDUMP", r"crashdump"), ("TOR_UPI", r"\bTOR\b|\bUPI\b|coheren"),
           ("PCIE_CXL", r"\bPCIe\b|\bCXL\b"), ("POST_MRC", r"\bMRC\b|\bPOST\b|boot"), ("PANIC", r"kernel.?panic|\bpanic\b")]
STRONG = {"MCE", "IERR", "SHUTDOWN_ERROR", "MCACOD_MSCOD", "CRASHDUMP", "TOR_UPI"}


def score(tag, name):
    m = re.search(name + r"/([\d.]+)%", tag or "")
    return float(m.group(1)) if m else None


def classify(r):
    blob = " ".join(str(r.get(k) or "") for k in ("title", "executive_summary", "tag", "status_reason", "reason", "suspect_area"))
    hits = [n for n, rx in MACHINE if re.search(rx, blob, re.I)]
    comp = score(r.get("tag"), "Cluster_CompletenessScore")
    has_text = bool(str(r.get("title") or "").strip())
    outcome = bool(r.get("root_caused_date") or r.get("implemented_date") or r.get("verified_date") or r.get("closed_date"))
    strong = [h for h in hits if h in STRONG]
    if not has_text:
        return "INCOMPLETE", hits, comp, outcome
    if strong and (comp is None or comp >= 80):
        return "HIGH_VALUE_RCA", hits, comp, outcome
    if hits:
        return "MEDIUM_VALUE_DEBUG", hits, comp, outcome
    return "LOW_VALUE", hits, comp, outcome


def write(name, header, data):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(data)


now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
corpus, dedup, progress = [], [], []
by_class = collections.Counter()
for hid, d in sorted(rows.items()):
    r = d["row"]
    cls, hits, comp, outcome = classify(r)
    by_class[cls] += 1
    plat = normalize_platform(r.get("platform") or "") if r.get("platform") else ""
    qs = ";".join(d["queries"])
    dedup.append([hid, qs, len(d["queries"]), r.get("platform", ""), r.get("domain", ""), r.get("status", ""), r.get("phase_found", ""), r.get("updated_date", ""), "UNKNOWN_UNTIL_STAGE3"])
    corpus.append([hid, qs, r.get("platform", ""), plat if isinstance(plat, str) else str(plat), r.get("domain", ""), r.get("report_type", ""), r.get("status", ""), r.get("status_reason", ""),
                   cls, "|".join(hits), "" if comp is None else comp, "YES" if outcome else "NO_HISTORICAL_OUTCOME_FIELDS", r.get("updated_date", "")])
    progress.append([qs, hid, "", "NOT_STARTED", "", cls, "", "NOT_RUN", "UNCLASSIFIED", "PENDING", "", "ELIGIBLE", ""])

# content hash is over the metadata row only; Stage 3 replaces it with the full content hash.
import hashlib
for i, (hid, d) in enumerate(sorted(rows.items())):
    progress[i][2] = hashlib.sha256(json.dumps(d["row"], sort_keys=True).encode()).hexdigest()[:16] + ":ROWMETA"

write("deduplicated_hsds.csv", ["hsd_id", "queries", "n_queries", "platform", "domain_component", "status", "release_phase", "last_modified", "attachments_available"], dedup)
write("master_hsd_corpus.csv", ["hsd_id", "queries", "platform_raw", "platform_normalized", "domain", "report_type", "status", "status_reason", "value_class",
                                "machine_evidence_tokens", "cluster_completeness_pct", "historical_outcome_fields", "last_modified"], corpus)
write("progress.csv", ["query_membership", "hsd_id", "content_hash", "retrieval_state", "partial_or_full", "value_class", "capabilities_selected", "analysis_state",
                       "knowledge_class", "checkpoint_state", "failure_state", "retry_eligibility", "runtime_s"], progress)

# Refresh Q1/Q2/Q4 inventory rows with the observed access failures; Q3 row gets the populated fields.
inv = list(csv.DictReader(open(os.path.join(OUT, "query_inventory.csv"), encoding="utf-8")))
q3 = [d["row"] for d in rows.values() if any(x.startswith("Q3") for x in d["queries"])]
def top(f):
    c = collections.Counter(str(r.get(f) or "UNKNOWN") for r in q3)
    return ";".join(f"{k}={v}" for k, v in c.most_common())
for r in inv:
    if r["query_label"] == "Q3":
        r.update(platform=top("platform"), domain_component=top("domain"), status=top("status"), release=top("phase_found"))
    else:
        r["execution_result"] = "ACCESS_FAILED:ReadTimeout_45s_page1;probe_240s=ConnectionError"
        r["pages"] = 0
write("query_inventory.csv", list(inv[0].keys()), [list(r.values()) for r in inv])

heads = {
    "mechanism_index.csv": ["mechanism_id", "platform", "domain", "bank", "mcacod", "mscod", "reporting_ip", "originating_ip", "failure_class", "config_trigger", "fix_type", "source_hsds", "knowledge_class"],
    "auto_verified_machine.csv": ["hsd_id", "mechanism_id", "evidence_refs", "pass1_frozen_hash", "historical_outcome_class"],
    "auto_verified_configuration.csv": ["hsd_id", "mechanism_id", "configuration_trigger", "evidence_refs", "pass1_frozen_hash"],
    "validated_fix_patterns.csv": ["hsd_id", "mechanism_id", "fix_type", "fix_validation_evidence", "pass1_frozen_hash"],
    "strong_guidance.csv": ["hsd_id", "guidance", "supporting_evidence", "limits"],
    "historical_guidance.csv": ["hsd_id", "historical_claim", "claim_source", "machine_evidence_status"],
    "domain_knowledge.csv": ["hsd_id", "topic", "source"],
    "conflicts.csv": ["hsd_id", "frozen_pass1_finding", "historical_claim", "conflict_type"],
    "rca_blocked.csv": ["hsd_id", "blocker_codes", "missing_evidence"],
    "incomplete.csv": ["hsd_id", "retrieval_state", "failure_state", "retry_eligibility"],
    "low_value.csv": ["hsd_id", "reason"],
    "validation_holdout.csv": ["hsd_id", "selection_rule", "answer_key_isolated"],
}
for n, h in heads.items():
    write(n, h, [])
write("low_value.csv", heads["low_value.csv"], [[r[0], "metadata filter: no machine-evidence token in title/tag/status fields"] for r in corpus if r[8] == "LOW_VALUE"])
write("incomplete.csv", heads["incomplete.csv"], [[r[0], "NOT_STARTED", "STAGE3_NOT_RUN", "ELIGIBLE"] for r in corpus if r[8] == "INCOMPLETE"])

defects = [
    ["N/A_QUERY_Q1_Q2_Q4", "Stage1 saved-query read", "ReadTimeout at the HSDES client's fixed 45 s on the first 100-row page for 3 of 4 queries; a 240 s probe then returned ConnectionError (one attempt took ~1886 s)", "P1_OPERATIONAL", "3/4 queries", "general"],
    ["N/A_QUERY_ALL", "Stage1 saved-query read", "Query name is not returned by the REST query response (only paging metadata), so the query name column cannot be populated", "P2", "4/4 queries", "general"],
    ["Q3_ALL_31", "Stage2 value filter", "Q3 rows are all open/new presightings with no root_caused/implemented/verified/closed dates, so no historical outcome exists for Stage 6 or for AUTO_VERIFIED classes", "DATA_FIT_LIMITATION", "31/31", "not_a_NEXUS_defect"],
]
write("defects.csv", ["hsd_id", "first_failing_stage", "evidence", "severity", "frequency", "general_or_not"], defects)
print("stage2 classes", dict(by_class), "unique", len(rows), "generated", now)
print("tokens", dict(collections.Counter(t for r in corpus for t in r[9].split("|") if t)))
print("completeness pct", sorted(r[10] for r in corpus))
