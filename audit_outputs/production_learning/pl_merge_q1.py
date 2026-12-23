"""Merge the Q1 result (read through the Geni HSDTool; ids/status only) into the Stage 1/2 CSVs. No titles are written."""
import csv, hashlib, os
OUT = os.path.join(os.environ["PL_DEV_ROOT"], "audit_outputs", "production_learning")
Q1 = [("14026819570", "rejected", "not_a_defect", "NON_RCA", "thermal trip, memory over temperature"),
      ("14027199240", "open", "awaiting_3rd_party", "MEDIUM_VALUE_DEBUG", "memtest advmt failures"),
      ("14028647584", "open", "assigned", "HIGH_VALUE_RCA", "MCE without reboot, memory scrubbing error"),
      ("16031687040", "open", "assigned", "MEDIUM_VALUE_DEBUG", "ce and transient dimm errors")]


def rd(n):
    with open(os.path.join(OUT, n), newline="", encoding="utf-8") as fh:
        r = list(csv.reader(fh))
    return r[0], r[1:]


def wr(n, h, rows):
    with open(os.path.join(OUT, n), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(h); w.writerows(rows)


h, rows = rd("query_inventory.csv")
for r in rows:
    d = dict(zip(h, r))
    if d["query_label"] == "Q1":
        d.update(execution_result="SUCCESS_VIA_GENI_MCP(4 ids, consistent in 2 calls); REST_PAUSED_TIMEOUT(rc4 paged, 5-row page, 120 s)", total_records=4, unique_hsd_ids=4,
                 platform="GNR(4)", domain_component="Birch Stream Platform(4)", status="open=3;rejected=1", release="UNKNOWN", pages="n/a")
    elif d["query_label"] in ("Q2", "Q4"):
        d.update(execution_result="UNVERIFIED_ZERO: Geni HSDTool reports 0 results with no error (2 calls) but REST paged read PAUSED_TIMEOUT; the same tool failed once on Q3, so zero is not accepted as genuine")
    elif d["query_label"] == "Q3":
        d.update(execution_result="SUCCESS_REST_PAGED_rc4(31 rows, 4 pages, total reported 31)")
    rows[rows.index(r)] = [d[k] for k in h]
wr("query_inventory.csv", h, rows)

h, rows = rd("deduplicated_hsds.csv")
rows += [[i, "Q1:16026853717", 1, "GNR", "Birch Stream Platform", s, "UNKNOWN", "", "UNKNOWN_UNTIL_STAGE3"] for i, s, _, _, _ in Q1]
wr("deduplicated_hsds.csv", h, rows)

h, rows = rd("master_hsd_corpus.csv")
rows += [[i, "Q1:16026853717", "GNR", "GNR", "Birch Stream Platform", "bug", s, reason, cls, tok, "", "NO_HISTORICAL_OUTCOME_FIELDS" if s == "open" else "REJECTED_not_a_defect", ""]
         for i, s, reason, cls, tok in Q1]
wr("master_hsd_corpus.csv", h, rows)

h, rows = rd("progress.csv")
rows += [["Q1:16026853717", i, hashlib.sha256(i.encode()).hexdigest()[:16] + ":IDONLY", "NOT_STARTED", "", cls, "", "NOT_RUN", "UNCLASSIFIED", "PENDING", "", "ELIGIBLE", ""]
         for i, s, _, cls, _ in Q1]
wr("progress.csv", h, rows)
print("merged Q1:", len(Q1), "unique total:", len(set(r[0] for r in rd("deduplicated_hsds.csv")[1])))
