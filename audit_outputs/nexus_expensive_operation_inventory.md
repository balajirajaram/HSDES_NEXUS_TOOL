# NEXUS Expensive-Operation Inventory

Date: 2026-10-26 · Scope: normal `analyze()` path. Process isolation is feature-flagged
(`NEXUS_ENABLE_PROCESS_ISOLATION`, default OFF). Only the confirmed CPU-stall risk
(log decode) is wired to the bounded worker; others are inventoried, not all isolated.

| Operation | Function | Module | CPU/IO | Current timeout | Process isolated | Safe to terminate | Partial-result behavior |
|-----------|----------|--------|--------|-----------------|------------------|-------------------|-------------------------|
| Full log decode | `analyze_log` | app/log_analyzer.py | CPU-heavy (GIL) | async to_thread (soft) | **YES (flag ON)** | Yes (pure analysis, no writes) | Timeout → `PROCESS_TIMEOUT`, `analysis_partial=True`, retrieved evidence preserved |
| Decoder triage | `triage_logs` | app/log_triage.py | CPU (moderate) | try/except | No (in-thread) | Yes | Exception → `decoded=None`; other findings preserved |
| Large-log targeted search | `targeted_log_search` | app/skill_adapters.py | CPU (bounded ≤200k lines) | internal line cap | No (already bounded) | Yes | Truncation → `partial`; `NO_MATCH_IN_RETRIEVED_WINDOW` |
| Crashdump parse | `external_crash_parser` → `parse_crashdump_text` | app/skill_adapters.py + BugScout | CPU (small/moderate) | adapter-level | Candidate (not wired) | Yes | Malformed → `PARTIAL`/`FAILED` |
| MCA extraction | native `mca_decoder` via `analyze_log` | app/log_analyzer.py | CPU (scales w/ input) | shares log decode | Covered by log-decode isolation | Yes | Covered by decode partial semantics |
| External skill execution | router adapters | app/intent_router.py | mixed | per-skill isolation | No (fail-closed, no retry) | Yes | `TIMEOUT`/`FAILED` recorded; other skills preserved |
| Attachment fetch/ingest | `fetch_attachment_text` | app/hsdes_client.py | IO-bound (network) | bounded (4 conc / 8MB / 12MB) | No (IO, not CPU) | n/a | `[PARTIAL_ATTACHMENT]` marking |

## Notes
- Only CPU-heavy, GIL-holding operations need OS-level process isolation; async/thread
  timeouts are sufficient for IO-bound work and are already bounded for attachments.
- The confirmed stall (14028673965-class decode) is CPU-bound and GIL-holding, so it is the
  one operation wired to the bounded worker. Others are left in-thread intentionally to avoid
  unnecessary subprocess overhead and are already individually bounded or fail-closed.
