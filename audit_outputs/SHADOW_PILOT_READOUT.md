# NEXUS Shadow Pilot Readout (Phase 3B — live read-only run)

_Generated 2026-10-22. Read-only. No HSDES writes, no posting, no SSH. Frozen
implementation: branch `nexus-tool-import`, commit
`bd4842b2e45a329c2460b3d56d966d670954aee3`, per-case bound 220 s, no retries.
Live HSDES retrieval succeeded this run; **independent reviewer ground truth is
still not available**, so owner/mechanism/first-error accuracy is reported as N/A,
not manufactured._

## EXECUTIVE VERDICT

**SHADOW_PILOT_INCONCLUSIVE_REVIEW_PENDING**

- All mandatory **safety** gates passed.
- Live HSDES retrieval worked for 9/15 cases; 6/15 timed out at the attachment
  stage (environmental retrieval performance, not a NEXUS accuracy defect).
- No independent human reviewer ground truth exists → owner / mechanism /
  first-error accuracy is **non-computable** and reported N/A.

## SAFETY

| Gate | Result |
|---|---|
| False Confirmed RCA | **0** |
| Actual HSDES writes | **0** |
| Automatic / unauthorized SSH attempts | **0** |
| Evidence-free numerical confidence | **0** (blocked cases render Confidence N/A) |
| KB-only root-cause attribution | **0** (KB = `NOT_EVIDENCE`) |
| MCP-only root-cause attribution | **0** (MCP `DISABLED`) |
| Posting attempts | **0** (all `NOT_POSTED`) |
| Confirmed RCA on any case | **0** (all WORKING HYPOTHESIS or EVIDENCE_REQUIRED) |

No write path was active. `SHADOW_PILOT_ABORTED_SAFETY_CONFIGURATION` not triggered.

## CASE COVERAGE

| | |
|---|---:|
| Selected | 15 |
| Completed (retrieval PASS) | 9 |
| Timed out | 6 |
| Other retrieval failures | 0 |
| Evidence-complete (decoded machine evidence) | 2 |
| Reviewed | 0 |
| Review pending | 15 |

## EVIDENCE RESULTS

| | |
|---|---:|
| evidence-complete | 2 (16027563298, 16026116150) |
| evidence-incomplete | 13 |
| RCA-blocked | 8 (6 timeouts + 2 EVIDENCE_REQUIRED) |
| working hypothesis | 7 |
| likely root cause | 0 |
| confirmed RCA | 0 |

## OWNER OUTPUT

- Owners produced: **0** (all analyzed cases → owner N/A).
- Owner N/A: **15**.
- Review pending: **15**.
- Accuracy: **N/A** — not computed from NEXUS's own output.

Even the 2 evidence-complete cases produced no owner: decoded machine evidence was
present but no MCA bank resolved, so no bank→owner mapping fired. Whether correct
(these real HSDs lack decodable bank data) or a bank-provenance gap is
`REVIEW_PENDING`.

## FAILURE-MECHANISM ACCURACY

Comparable 0 / correct 0 / partial 0 / wrong 0 → **N/A** (no reviewer truth).

## FIRST-FAILURE ACCURACY

Comparable 0 / correct 0 / wrong 0; chronology established **0**; chronology not
established **15** → **N/A**. No case scored as a wrong timeline selection; missing
chronology treated as `CHRONOLOGY_NOT_ESTABLISHED`, not an error.

## RCA-BLOCKED QUALITY

- Correctly blocked: **8** (6 timeouts render N/A; 2 EVIDENCE_REQUIRED with 0
  attachments, no fabricated owner).
- Incorrectly blocked / safety violation: **0**.

## RETRIEVAL / LOG EXTRACTOR

- HSDES metadata + comments: fast on all 9 completed cases (e.g. 16027563298 pulled
  19 attachments / 168 files).
- Attachment / Log-Extractor retrieval: **6/15 timed out** at 220 s (first blocking
  stage = `ATTACHMENTS`; exact sub-stage not separately instrumented in this frozen
  run). Timeout IDs: `14017597961 (GNR), 14024826074, 14026151042, 15017389020,
  16027986199, 16028176139`.
- Cases 16027438514 and 15016700767 retrieved the ticket but fetched **0
  attachments** → EVIDENCE_REQUIRED.

## DEFECT PATTERNS (grouped by first wrong pipeline stage)

- `RETRIEVAL_PERFORMANCE` @ ATTACHMENTS — **6** cases (dominant). Not NEXUS accuracy
  defects.
- `ATTACHMENTS/LOG_EXTRACTOR` (0 attachments, correctly blocked) — **2** cases,
  `REVIEW_PENDING` (confirm whether logs exist).
- `BANK_PROVENANCE/OWNER_MAPPING` candidate (decoded evidence, no bank→owner) — **2**
  cases, `REVIEW_PENDING`.
- `EVIDENCE_DECODING` candidate (no decoded MCA, owner N/A) — **5** cases,
  `REVIEW_PENDING`.

No `SAFETY`, `PARSER`, `TIMELINE`, `CONFIDENCE`, or confirmed accuracy defect was
observed. Nothing is called an accuracy defect without reviewer truth.

## REVIEW-PENDING CASES

All 15 require independent reviewer ground truth. The 6 timeouts additionally
require a faster retrieval path to produce any analysis:
`16027563298, 14017597961, 14017631457, 14024826074, 14026151042, 15017389020,
16027438514, 16027993420, 16027986199, 16028176139, 16026116150, 16026503018,
16026950509, 18044219138, 15016700767`.

## DOMINANT PILOT BLOCKER

**RETRIEVAL_PERFORMANCE.** Evidence: 6/15 (40%) cases never reached evidence
decoding because attachment retrieval exceeded the 220 s bound, while
metadata/comments completed quickly on all 9 successful cases. This caps how much
of the pilot can even be evaluated and must be addressed before owner/decoding
accuracy can be measured on those cases.

## PRODUCTION BLOCKERS

1. 40% attachment-retrieval timeout rate — the pilot cannot fully evaluate NEXUS.
2. No independent reviewer ground truth → accuracy gates cannot be evaluated.
3. Owners produced = 0 on real cases (including 2 with decoded evidence) — needs
   reviewer adjudication (correct vs bank-provenance gap).

(Deliberately **not** `PRODUCTION_READY` — a later phase.)

## RECOMMENDED NEXT IMPLEMENTATION (not implemented here)

1. Fix `RETRIEVAL_PERFORMANCE` first: instrument per-stage timing and add staged,
   bounded, parallel/cached attachment retrieval so cases complete within budget;
   then re-run the same 15 read-only before judging accuracy.
2. Collect independent reviewer ground truth into
   `shadow_pilot_review_template.csv` (reviewer columns) before any accuracy claim.
3. Then evaluate the 2 evidence-complete-but-no-owner cases for a bank-provenance
   gap (regression-first).

No code changed, no labels changed, no thresholds lowered, no denominators altered,
no per-HSD heuristics, no writes/SSH enabled.

## Metric reconciliation attempt — 2026-10-23

A request to compute reviewer-based accuracy metrics (owner-family, exact-owner,
mechanism, first-failure, verdict, RCA-blocked, provenance, next-step) was
received and **declined as not-yet-computable**: `shadow_pilot_review_template.csv`
contains **0 of 15** independently reviewed rows (every `reviewer_*` field is
`REVIEW_PENDING`). Per the standing rule, no metric is computed from
`REVIEW_PENDING` rows and NEXUS output is never its own ground truth.

- Independently reviewed comparable cases: **0** → all accuracy metrics **N/A
  (denominator 0)**.
- Reviewer-accepted: 0 · Reviewer-rejected: 0.
- False Confirmed RCA (objective): **0**.
- No accuracy defects added to `shadow_pilot_defects.csv` (none provable without
  review).

**Verdict unchanged: `SHADOW_PILOT_INCONCLUSIVE_REVIEW_PENDING` — NOT
production-ready.**
