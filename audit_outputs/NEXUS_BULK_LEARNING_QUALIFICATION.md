# NEXUS Bulk Learning Phase 1 Qualification

Date: 2026-11-03. Status: user-facing offline/mocked workflow implemented; live bulk
execution is intentionally disabled and not qualified.

## User workflow

The existing KB Batch Learning tab now contains an Autonomous Bulk Learning panel:

1. Choose saved-query URL, read-only EQL, CSV file/text, or plain HSD list.
2. Preview discovered IDs, duplicates, malformed IDs, unchanged completed cases,
   changed cases, and cases requiring analysis.
3. Start only after preview. Poll the job status. Pause/resume/stop from the panel.
4. Review totals, current HSD, selected adapters, knowledge-class counts, errors,
   throttling and checkpoint status.

The API routes are `/api/bulk-learning/preview`, `/api/bulk-learning/jobs`,
`GET /api/bulk-learning/jobs`, `/api/bulk-learning/jobs/{id}`, and per-job
`pause`, `resume`, `stop`. Job IDs and state are owner-scoped; preview state is
in-memory and expires after 15 minutes. Job and Pass-1/checkpoint/namespace data
are persisted without credentials. Bulk execution requires
`NEXUS_ENABLE_BULK_LEARNING=true`; the default remains false.

## Pipeline semantics

- One HSDES client is shared for inspect + analyze per job; the inspected article
  is passed into analyze to avoid duplicate article reads. The analyzer callback
  uses `persist_knowledge=False`; qualified output goes only to that job's
  separate `knowledge/<class>.jsonl` namespace.
- Before analysis, the checkpoint records `RUNNING`. Pass 1 freezes retrieved
  decoded evidence and provenance; Pass 2 separately compares explicit historical
  root-cause/resolution claims (never assignee); Pass 3 applies machine-only
  qualification. Search strings alone do not qualify as machine patterns.
- Changed content is reanalyzed. Unchanged completed cases are counted as skipped.
  Partial retrieval/process timeout becomes INCOMPLETE_RETRIEVAL. Repeated transient
  backend errors checkpoint and pause at the configured threshold. Resume retains
  completed checkpoints.
- EQL is SELECT-only both in the API parser and HSDES client. Saved-query and EQL
  network resolution use the existing resilient client when the retrieval-cache
  flag is separately enabled; the feature flag does not enable writes or SSH.

## Tests and checks

Focused command:
`python -m pytest tests/test_bulk_learning_api.py tests/test_bulk_learning_workflow.py tests/test_bulk_learning.py tests/test_hsdes_resilience_wiring.py tests/test_retrieval_resilience.py tests/test_process_isolation.py tests/test_superclass_routing.py tests/test_skill_adapters.py tests/test_router_analyze_integration.py -q --no-header -p no:cacheprovider`

Earlier focused combined result: **143 passed**, with one existing Starlette/httpx
TestClient deprecation warning. Final full-suite rerun: **572 pytest tests passed +
95 subtests** and **567 unittest tests OK**, both exit 0. The separate API/workflow
subset passed 25 tests.
Browser smoke on loopback with bulk flag OFF: CSV upload and plain list preview
reported duplicate/invalid/analysis counts correctly; Start returned expected
409 disabled message; no pageerror. No HSDES saved-query or EQL live retrieval,
analysis, batch, write, SSH, or posting was performed.

## Remaining limits

- Full real-HSD bulk qualification remains HOLD_FOR_LATER: no live HSDES query or
  bulk execution was performed; offline fixes and mocked throttle behavior do not
  establish backend authorization, load limits, or service stability.
- The current service uses a single-process in-memory job manager for live tasks;
  persisted state and checkpoints support resume after restart, but pause/stop
  controls only target tasks owned by the current process.
- Phoenix fleet cascade, AutoMerge, and telemetry integration are not part of this
  HSDES bulk-learning interface.
