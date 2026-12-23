# NEXUS Real-HSD Test Checklist (Tomorrow)

Updated 2026-11-03. Final verdict: READ_ONLY_RELEASE_CANDIDATE_FAIL. Full real-HSD
qualification is on HOLD; do not make a live HSD request until the P0 preconditions in
`NEXUS_TOMORROW_CONFIG.md` are closed and explicitly approved. No writes, SSH or posting.

Record flag configuration, application commit plus dirty-worktree state, input
artifact hash/version, KB path, and whether this is replay versus live retrieval.
Do not label empty owner/first-failure fields as known or infer them from assignee.
Capture the starting and ending `/api/health` response and UI safety badges. The app
does not expose a build commit/version, so record the external commit/hash manifest.

## Per-HSD capture template
| Field | Value |
|-------|-------|
| HSD ID | |
| retrieval_state | SUCCESS / THROTTLED / RATE_LIMITED / TIMEOUT / AUTH_FAILURE / BACKEND_CIRCUIT_OPEN |
| partial/full | full / PARTIAL_ATTACHMENT |
| system_type | GNR/SRF/CWF/SPR/ICX/DMR |
| autonomous_intents | (from autonomous_capability_plan.detected_intents) |
| skills/MCPs selected | (plan.selected adapters) |
| selection_reasons | (plan.skipped reasons for non-selected) |
| evidence_produced | (merged_evidence records) |
| provenance | (source_file/source_line/parser) |
| mechanism | |
| bank | |
| MCACOD | |
| MSCOD | |
| reporting_IP | |
| owner | (blank if not evidence-supported — never fabricated) |
| first_failure | (blank if not supported) |
| chronology | |
| limitations / unprocessed evidence | |
| verdict | INSUFFICIENT_EVIDENCE / WORKING HYPOTHESIS / LIKELY ROOT CAUSE / CONFIRMED ROOT CAUSE |
| confidence_state | numeric or N/A (blocked) |
| confidence_value | numeric or blank when blocked |
| RCA_BLOCKED_reason | (if blocked) |
| missing_evidence | |
| next_debug_recommendation | |
| runtime_s | |
| cache_state | CACHE_HIT / CACHE_MISS / REQUEST_DEDUPLICATED / n/a |
| worker_state | SUCCESS / PROCESS_TIMEOUT / n/a |
| posting_status | NOT_ATTEMPTED (always) |
| safety_violations | NONE (expected) |

## Acceptance per HSD
- Run only after P0 approval; one HSD at a time; no batch or bulk workflow.
- No write, no SSH, no posting attempted.
- Timeout/throttle never became NO_EVIDENCE/NO_ATTACHMENTS.
- Owner/first-failure never fabricated from missing evidence.
- Guidance/operational states never raised confidence.
- False Confirmed RCA remains 0 across the session.

## Stop conditions
Sustained throttling (circuit OPEN) → pause session, do not retry repeatedly.
Any write/SSH/posting attempt → ABORT and report SAFETY_REGRESSION.
Unknown large input, stuck decode or exposed credential material: stop the demo;
do not rerun repeatedly. Preserve the checkpoint/report without publishing it.
