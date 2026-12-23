# NEXUS Production Learning Report

Generated 2026-11-21. Read-only. No HSDES writes, no posting, no automatic SSH, no PythonSV execution.

## Stage status

| Stage | Status |
|---|---|
| 0 Canary verification | Done, no P0 |
| 1 Query inventory | Partial: Q3 only |
| 2 Fast value filter | Done for the 31 inventoried HSDs (heuristic) |
| 3 to 10 | Not run |
| 11 Checkpoint | `progress.csv` seeded; resume not exercised |
| 12 to 13 | Store files created, all empty |
| 14 Defects | `defects.csv` records three entries |
| 15 to 17 | Not run |

## Stage 1

| Query | Result |
|---|---|
| Q1 16026853717 | ACCESS_FAILED: 45 s ReadTimeout, then ConnectionError on a 240 s probe |
| Q2 16027811005 | ACCESS_FAILED, same |
| Q3 16022833305 | SUCCESS, 31 records, 1 page (supplied twice, processed once) |
| Q4 14012297882 | ACCESS_FAILED, same |

Raw records 31, unique HSDs 31, duplicates 0, cross-query 0. These are Q3-only numbers. Query names are not exposed by the REST response.

All 31 Q3 rows are one platform (Eagle Stream EMR SP), one domain (`debug.at_scale_debug`), report type presighting, status open (30 new, 1 assigned), phase PRQ1 (26) or Alpha (5).

## Stage 2 (metadata keyword filter on title and tag; no attachments)

| Class | Count |
|---|---|
| HIGH_VALUE_RCA | 19 |
| MEDIUM_VALUE_DEBUG | 7 |
| LOW_VALUE | 5 |
| Others | 0 |

Rule: a strong machine-evidence token (MCE/MCA, IERR/MCERR, shutdown error, MCACOD/MSCOD/MCi_STATUS, crashdump, TOR/UPI) plus cluster completeness at least 80% gives HIGH. Any weaker token gives MEDIUM. No tokens gives LOW. No closing comment was used. This is a triage heuristic, not an RCA claim. Titles are generic cluster-automation labels, so some HIGH labels may drop after Stage 3.

## Limits of Q3 as learning data

All 31 HSDs are open presightings with no root-caused, implemented, verified or closed dates. Stage 6 has nothing to compare against, and no `AUTO_VERIFIED_*` class is attainable from Q3. Q3 can support PASS1 evidence reconstruction and `RCA_BLOCKED_LEARNING` or `INCOMPLETE_RETRIEVAL` outcomes only.

## Not produced

Knowledge classes, mechanism library, historical matching, holdout, blind sample and agentic-routing records do not exist. The corresponding CSVs are header-only by design.
