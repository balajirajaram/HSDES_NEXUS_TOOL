# NEXUS Production Closure Phase 3: Proven Gap Closure

Date: 2026-11-03. Selected only from the Phase 2 comparison and current audit
reproductions. No new decoder/MCP/domain skill added. No Golden fixture or label
changed by these edits; the workspace already contained modified Golden files.

## Gaps closed in this implementation batch

| Gap | General fix | Evidence |
|-----|-------------|----------|
| Search text could qualify as verified machine pattern | Bulk evidence reconstruction now separates candidates from structured valid MCA/fabric evidence; assignee is never a historical cause | `test_search_hit_alone_not_verified`, `test_assignee_alone_is_not_historical_claim` |
| Seven ambiguous class aliases and mixed file locations | Eight requested class names each receive a separate file under `knowledge/` | exact namespace test and batch store tests |
| Historical owner was treated as RCA claim | Phase 2 comparison uses explicit root-cause/resolution fields, not ticket assignment | `test_assignee_alone_is_not_historical_claim`, history separation |
| Resume skipped all completed IDs | Manager re-inspects content hash; changed HSD is reanalyzed | `test_resume_reanalyzes_changed_checkpoint_content` |
| No pre-analysis checkpoint | Atomic RUNNING row saved before analyzer invocation | `test_checkpoint_running_before_analysis_starts` |
| Throttle batch completion bug | transient failure streak pauses at threshold with per-HSD checkpoint | `test_transient_throttle_checkpoints_then_pauses_batch` |
| Partial/timeout not checkpointed explicitly | partial analysis creates INCOMPLETE_RETRIEVAL checkpoint | `test_process_timeout_is_checkpointed_as_partial` |
| Search every non-empty text | SEARCH_LARGE_LOG now requires >=1000 lines or >=100KB | router threshold test |
| Handbook never selected / hard-coded query | domain intents add guidance fallback; query comes from actual case context | handbook call-context test |
| MCA adapter was no-op | reused existing `app.log_triage._decoders()['mca']` and VAL-gated parser | native MCA evidence/provenance test |
| Router plan had no positive reason | selected capability includes matched intents | selection reason test |
| Worker large-result deadlock/environment inheritance/arbitrary target | parent-drained pipe, secret-like env scrub, target allowlist, cancellation termination | process worker tests |
| Cache stale TTL, concurrent duplicate and string secrets | single-flight Future; cache expiry precedes fetch reservation; embedded credential redaction | retrieval resilience regressions |
| Partial capped attachment state lost | cache stores and replays PARTIAL | attachment content test |
| Bulk UI absent | preview/start/status/pause/resume/stop API and existing tab controls | TestClient and browser smoke |
| Health lacked safety status | health/UI now exposes write/post/SSH/router/worker/cache/bulk flags | health test + browser snapshot |

## Deferred / still open

- Source has no Phoenix executable repository. Fleet ingestion, cascade/AutoMerge and
  DKA are not implemented from deck claims.
- MCA, crash parser, handbook, UPI/CXL/PWR/etc adapters still require complete end-to-end
  qualification and per-skill worker tests; availability is not capability correctness.
- Contradiction checking remains in the analyzer, not as an autonomous router capability.
- Bulk direct source/API workflow is mocked/offline tested only; no live HSDES bulk run.
- Cache remains in-memory and `NEXUS_RETRIEVAL_CACHE_DIR` is not a disk backend.
- Process registry, environment scrubbing and target allowlist are not an OS security
  sandbox. Worker shutdown at whole-application termination is not fully proven.
- HSDES Kerberos TLS verification, mandatory session-secret enforcement, report ACLs,
  transitive dependency lock, log rotation, backup/restore and rollback drill remain P0.
- Golden benchmark remains failing; exact case-by-case historical delta cannot be computed
  because a clean baseline per-case prediction snapshot was unavailable.

## Regression at this phase

After implementation, final full pytest 572 passed + 95 subtests; unittest 567 OK, exit 0;
Golden benchmark core 7/48, normalized 75.0%, strict 28.6%, first-error 2.4%,
false attribution 41.7%, False Confirmed RCA 0; benchmark exits 1. See final gate for
complete, latest reruns.
