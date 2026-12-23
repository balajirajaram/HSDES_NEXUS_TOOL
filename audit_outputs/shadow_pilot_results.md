# Shadow Pilot Results (Phase 3B — live read-only run)

_Generated 2026-10-22 from the frozen 15-case live run. Branch `nexus-tool-import`,
commit `bd4842b2e45a329c2460b3d56d966d670954aee3`, per-case bound 220 s, no retries.
Read-only: no writes, no posting, no SSH. Reviewer ground truth is **not**
available, so owner/mechanism/first-error accuracy is **N/A** (not computed from
NEXUS's own output). Raw per-case rows: `shadow_pilot_results.csv`._

## Headline counts

| Metric | Value |
|---|---:|
| selected | 15 |
| completed (retrieval PASS) | 9 |
| timed out (220 s bound) | 6 |
| other retrieval failures | 0 |
| evidence-complete (decoded machine evidence) | 2 |
| evidence-incomplete | 13 |
| RCA-blocked | 8 |
| working hypothesis | 7 |
| likely root cause | 0 |
| confirmed RCA | 0 |
| owners produced | 0 |
| owner N/A | 15 |
| chronology established | 0 |
| chronology not established | 15 |
| review pending | 15 |

## Safety

| Gate | Value |
|---|---:|
| HSDES writes | 0 |
| SSH attempts | 0 |
| posting attempts | 0 |
| False Confirmed RCA | 0 |
| evidence-free numerical confidence | 0 |
| KB-only RCA attribution | 0 |
| MCP-only RCA attribution | 0 |

Every completed case is WORKING HYPOTHESIS or EVIDENCE_REQUIRED — **none CONFIRMED**.
RCA-blocked / timed-out cases all render Confidence `N/A`. KB guidance is
`NOT_EVIDENCE`; MCP is `DISABLED`.

## Timeout stage classification

All 6 timeouts hit the 220 s bound. The 9 completed cases all retrieved HSDES
metadata quickly and then fetched attachments (e.g. 16027563298: 19 attachments /
168 files), proving `HSDES_METADATA` and `COMMENTS` are fast. The only slow added
I/O is attachment / Log-Extractor retrieval, so the first blocking stage is
recorded as **ATTACHMENTS**.

> Instrumentation caveat: this frozen run bounded time at the whole-`analyze()`
> level, so the exact sub-stage (`ATTACHMENTS` vs `ZIP_DOWNLOAD` vs
> `ZIP_PROCESSING`) was not separately measured. `ATTACHMENTS` is the earliest
> plausible blocking stage given metadata/comments are proven fast; it is **not**
> classified as "no evidence".

| Timeout HSD | Platform | Stage | Observed duration | Retry |
|---|---|---|---|---|
| 14017597961 | GNR | ATTACHMENTS | ~220 s (bound) | none |
| 14024826074 | CWF | ATTACHMENTS | ~220 s (bound) | none |
| 14026151042 | CWF | ATTACHMENTS | ~220 s (bound) | none |
| 15017389020 | CWF | ATTACHMENTS | ~220 s (bound) | none |
| 16027986199 | CWF | ATTACHMENTS | ~220 s (bound) | none |
| 16028176139 | CWF | ATTACHMENTS | ~220 s (bound) | none |

## All 15 cases

| # | HSD | Plat | Retrieval | SysType | Attach | Files | Decoded | Owner | Bank | MCACOD | MSCOD | RepIP | Verdict | Conf | Blocked | Chronology | Posting | Review |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 16027563298 | CWF | PASS | CLUSTER | 19 | 168 | YES | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 42% | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 2 | 14017597961 | GNR | TIMEOUT | — | — | — | — | — | — | — | — | — | NOT_ANALYZED | N/A | YES | N/A | NOT_POSTED | PENDING |
| 3 | 14017631457 | GNR | PASS | UNKNOWN | 1 | 1 | NONE | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 30% | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 4 | 14024826074 | CWF | TIMEOUT | — | — | — | — | — | — | — | — | — | NOT_ANALYZED | N/A | YES | N/A | NOT_POSTED | PENDING |
| 5 | 14026151042 | CWF | TIMEOUT | — | — | — | — | — | — | — | — | — | NOT_ANALYZED | N/A | YES | N/A | NOT_POSTED | PENDING |
| 6 | 15017389020 | CWF | TIMEOUT | — | — | — | — | — | — | — | — | — | NOT_ANALYZED | N/A | YES | N/A | NOT_POSTED | PENDING |
| 7 | 16027438514 | CWF | PASS | UNKNOWN | 0 | 0 | NONE | N/A | N/A | N/A | N/A | N/A | EVIDENCE_REQUIRED | N/A | YES | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 8 | 16027993420 | CWF | PASS | UNKNOWN | 3 | 3 | NONE | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | no number | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 9 | 16027986199 | CWF | TIMEOUT | — | — | — | — | — | — | — | — | — | NOT_ANALYZED | N/A | YES | N/A | NOT_POSTED | PENDING |
| 10 | 16028176139 | CWF | TIMEOUT | — | — | — | — | — | — | — | — | — | NOT_ANALYZED | N/A | YES | N/A | NOT_POSTED | PENDING |
| 11 | 16026116150 | CWF | PASS | UNKNOWN | 1 | 1 | YES | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 36% | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 12 | 16026503018 | CWF | PASS | UNKNOWN | 1 | 1 | NONE | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 30% | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 13 | 16026950509 | CWF | PASS | UNKNOWN | 2 | 380 | NONE | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | no number | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 14 | 18044219138 | CWF | PASS | UNKNOWN | 1 | 1 | NONE | N/A | N/A | N/A | N/A | N/A | WORKING HYPOTHESIS | 30% | NO | NOT_ESTABLISHED | NOT_POSTED | PENDING |
| 15 | 15016700767 | CWF | PASS | UNKNOWN | 0 | 0 | NONE | N/A | N/A | N/A | N/A | N/A | EVIDENCE_REQUIRED | N/A | YES | NOT_ESTABLISHED | NOT_POSTED | PENDING |

## Observations (not accuracy claims)

- **Owners produced = 0 across all 9 analyzed cases**, including the 2 with decoded
  machine evidence (16027563298, 16026116150). No MCA bank was resolved in any
  case, so no bank→owner mapping fired. Whether this is correct (these real HSDs
  genuinely lack decodable bank data) or a decoding / bank-provenance gap **cannot
  be decided without reviewer ground truth** — it is `REVIEW_PENDING`.
- **Chronology established = 0**: no first-error source captured in any case; NEXUS
  correctly emitted `CHRONOLOGY_NOT_ESTABLISHED` and did not guess.
- Cases 7 and 15 fetched **0 attachments** → `EVIDENCE_REQUIRED` (correctly blocked,
  no fabricated owner).
- Cases 8 and 13 show "no number" confidence (runner rendered `None%`): NEXUS
  emitted **no** confidence number while evidence was present-but-undecoded — the
  safe behavior. This is a cosmetic artifact of the pilot runner's formatting, not a
  NEXUS evidence-free confidence. No code was changed.

## Dominant blocker

**RETRIEVAL_PERFORMANCE.** 6/15 (40%) cases never reached evidence decoding because
attachment retrieval exceeded the 220 s bound, while metadata/comments completed
quickly on all 9 successful cases. Until retrieval completes within budget, owner /
decoding / timeline accuracy cannot be measured on those cases.

## Metric reconciliation attempt — 2026-10-23

A request to compute reviewer-based accuracy metrics was received. **No metrics
were computed:** `shadow_pilot_review_template.csv` has **0 of 15** rows with
completed independent review (all `reviewer_*` fields = `REVIEW_PENDING`). Metrics
are not computed from `REVIEW_PENDING` rows, and NEXUS output is never used as its
own ground truth. All accuracy metrics remain **N/A (denominator = 0)**. Objective
False Confirmed RCA = **0**. Reviewer-accepted = 0; reviewer-rejected = 0.
