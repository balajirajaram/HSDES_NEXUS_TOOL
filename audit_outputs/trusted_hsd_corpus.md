# Trusted HSD Corpus (Phase 8)

_Generated 2026-10-23. Read-only. Branch `nexus-tool-import`, commit `bd4842b`.
Machine rows: `trusted_hsd_corpus.csv`. No NEXUS code changed, no KB promotion, no
writes/SSH/posting. Backend throttling paused live processing of 6 HSDs._

## Execution

| | |
|---|---:|
| Seed HSDs | 23 |
| Completed (SUCCESS/PARTIAL) | 16 |
| Decode-stall timeout (preserved) | 1 (`14028673965`) |
| Auth/throttle incomplete | 6 |
| Throttling pause | `BATCH_PAUSED_BACKEND_THROTTLING` after Batch 4 load |

All 23 seed tickets are **`escape_analysis`** report-type (BIOS / platform / RAS
validation debug). The ticket "owner" field is the **assignee** (e.g. `tiangeng`),
not a hardware owner. Components are validation areas (`platform`, `platform.bios`,
`platform.ras`), not MCA bank owners.

## Trust distribution

| Tier | Meaning | Count | HSD IDs |
|---|---|---:|---|
| A — EVIDENCE_CONFIRMED_RCA | — | **0** | — |
| B — STRONGLY_SUPPORTED | machine evidence present, hypothesis-level | **3** | 14028673943, 14028674006, 14028674018 |
| C — HISTORICAL_ENGINEER_CLAIM | — | **0** | — |
| D — CONFLICTING | — | **0** | — |
| E — INSUFFICIENT_EVIDENCE | decoded but no owner (partial) | **1** | 14028674027 |
| F — NON_RCA_CASE | escape_analysis, no MCA evidence → domain knowledge | **12** | 14028462866, 14028673929, 14028673951, 14028673996, 14028673953, 14028673990, 14028462865, 14028674032, 14028674034, 14028673924, 14028673954, 14028725203 |
| INCOMPLETE_RETRIEVAL | throttle/stall — NOT no-evidence | **7** | 14028673965, 14028673940, 14028673955, 14028673938, 14028673960, 14028674036, 14028674219 |

> No case reaches Tier A: the 3 Tier-B cases are WORKING HYPOTHESIS with decoded
> machine evidence but no confirmed verdict and no established chronology.

## Reconstructable cases (machine evidence)

| HSD | Decoded owner | Bank | MCACOD | Family | Note |
|---|---|---|---|---|---|
| 14028673943 | DDR_MCCHAN7 (Memory, Uncore) | 20 | 0x0090 | **memory (uncore)** (fixed Phase 9) | owner-family normalizer now word-boundary; no longer mis-mapped to core |
| 14028674006 | IFU (Core) | 0 | 0x040A | core | correct |
| 14028674018 | IFU (Core) | 0 | 0x0134 | core | correct |
| 14028674027 | N/A (partial retrieval) | N/A | N/A | N/A | evidence present, owner unresolved |

## Blind-validation integrity

`ANSWER_KEY_EXPOSURE_CHECK = CANNOT_GUARANTEE` → `BLIND_VALIDATION_CONTAMINATED`.
NEXUS `analyze()` ingests the ticket description + comments (which contain the
historical engineer conclusions) as context; blind isolation of the historical
answer cannot be guaranteed without a NEXUS input mode that strips historical
conclusions (not available, and not to be built in Phase 8). Additionally, Pass-1
reconstruction was performed by NEXUS itself, so there is **no independent human
answer key**. Therefore **no validation accuracy is computed** (N/A).

## Safety

HSDES writes = 0 · SSH = 0 · posting = 0 · retrieval failures never converted to
NO_ATTACHMENTS / NO_EVIDENCE (kept as `INCOMPLETE_RETRIEVAL`) · enumeration failure
distinct from genuine zero · partial attachment marked.
