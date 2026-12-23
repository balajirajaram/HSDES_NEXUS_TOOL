# NEXUS UI/API Workflow Validation

Date: 2026-11-03. Mode: local loopback + offline/mock data. No live HSD analysis,
HSDES write, SSH, or posting was performed. Bulk was explicitly disabled for the
browser workflow smoke.

## Startup and main UI

| Workflow | Result | Evidence |
|----------|--------|----------|
| Current source app starts | PASS | Uvicorn startup complete on 127.0.0.1:8020 |
| `/api/health` | PASS | HTTP 200; response includes writes/posting/SSH/router/worker/cache/bulk flags |
| Main UI | PASS | Browser title HSDES NEXUS Control Center; static app/styles load |
| Safety/status visible | PASS | UI shows HSDES writes OFF, Posting OFF, SSH OFF, Router OFF, Worker isolation OFF, Retrieval cache OFF, Bulk learning OFF |
| CSV mode state | PASS | CSV picker hidden by default, visible only in CSV mode |
| Browser JavaScript pageerror | PASS | No pageerror observed during synthetic preview smoke |

## Bulk user workflow

| Action | Result | Evidence |
|--------|--------|----------|
| Plain list preview | PASS | `1 discovered · 1 duplicate · 1 invalid · 1 requiring analysis` |
| CSV file selection + preview | PASS | Fixture CSV returned 2 unique IDs, 1 duplicate, 1 malformed row |
| Saved-query URL preview | PASS | Mock client call and TestClient coverage; no live query executed |
| EQL preview | PASS | Mock read-only EQL helper and SELECT-only rejection tests |
| Start while bulk flag OFF | PASS | HTTP 409 with actionable `NEXUS_ENABLE_BULK_LEARNING` disabled message; no job launched |
| Pause/resume/stop | PASS (mock job manager) | Checkpoint-preservation lifecycle tests |
| Changed-content resume | PASS (mock article) | Changed revision is analyzed again |
| Backend throttle pause | PASS (mock result) | Five consecutive transient results are checkpointed; status BATCH_PAUSED_BACKEND_THROTTLING |
| Process timeout checkpoint | PASS (mock result) | PARTIAL / INCOMPLETE_RETRIEVAL checkpoint, no fabricated RCA |
| Status/owner isolation | PASS (TestClient) | Other owner receives 404 for job status |

## Single-HSD and evidence workflow

| Workflow | Result | Evidence / limitation |
|----------|--------|-----------------------|
| Offline single-HSD analyze | PASS | Existing analyzer/post-merge, progress, zero-evidence, and router integration tests |
| Manual log text/file helper | PASS | Existing UI FileReader limit 2 MB; existing analyzer fixtures |
| Auto HSDES article/attachments | HOLD_FOR_LATER | No live request in this audit; mock client covers article, EQL, download, partials |
| Bounded attachments | PASS (mock) | Existing concurrency/file/total cap and `[PARTIAL_ATTACHMENT]` tests |
| Autonomous plan rendered in analysis result | PASS (test) | Separate `autonomous_capability_plan`; does not replace legacy evidence |
| RCA_BLOCKED / partial evidence | PASS (tests) | Zero-evidence confidence + process timeout/partial tests |
| Missing evidence / next-action report | PASS (existing unit tests) | Not all states re-exercised through a live browser |
| Report generation/download | PASS (existing tests) | Local report endpoints and HTML renderer tests |
| MCP unavailable/backend circuit/worker UI states | HOLD_FOR_LATER | API/job status fields exist; exhaustive empty-state rendering not exercised through UI |
| Stale state/loading-state/error matrix | HOLD_FOR_LATER | Preview/start/disabled state smoke only; not every toolbox workflow |

Bulk controls update job counts and serialize the full status object, including
knowledge-class counts, selected capabilities, current HSD and checkpoint status.
A browser smoke was deliberately not allowed to start analysis because the feature
flag was false. Existing legacy Batch Analysis, Live Debug, and PythonSV tabs were
not executed because they can contact external systems or execute collection.

## No-live boundary

All HSDES-dependent verification used mocked clients. No saved query/EQL was sent to
HSDES, no ticket analyzed, no bulk job executed, no ticket field/comment changed,
no SSH/PythonSV execution, and no external MCP was called.
