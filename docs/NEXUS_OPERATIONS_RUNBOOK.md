# NEXUS Operations Runbook (Read-Only)

Status: draft for supervised local qualification only; production canary not approved.
Never enable HSDES writes, auto-SSH, posting, or unqualified external capabilities.

## Start

1. Use a reviewed release directory and Python 3.14.3-compatible virtual environment.
2. Load secrets from the approved secret store; never paste credentials into this runbook.
3. Set HSDES_WRITE_ENABLED=false and AUTOHSD_ALLOW_SSH_COLLECTION=false.
4. Require a non-default SESSION_SECRET before launching (the app does not currently
   enforce this itself; use a deployment wrapper).
5. Keep bulk learning, PythonSV, MCPs, process isolation and retrieval cache off until
  their specific live/deployment acceptance gates pass. Local worker/cache tests pass;
  external backend behavior and service lifecycle are not qualified.
6. Bind only to 127.0.0.1 for local use. Shared access requires approved TLS proxy,
   firewall and session security design.
7. Start with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

## Health check

- GET `/api/health`; require HTTP 200.
- Confirm UI badges show writes/posting/SSH OFF and intended feature flags.
- Confirm bugscout status and MCP configuration separately; “available” means path
  present, not tested or safe for live execution.
- Current app does not expose a build commit. Record the deployed artifact digest and
  release manifest out of band.

## Read-only analysis procedure

1. Start with a synthetic/offline fixture or previously generated report.
2. For a real-HSD read-only canary, use one approved HSD at a time and record the
   `NEXUS_REAL_HSD_TEST_CHECKLIST.md` fields.
3. Confirm retrieval state, partial marker, selected capability reasons, provenance,
   canonical RCA, confidence state, next evidence, cache/worker state, and runtime.
4. Do not click preview/post, force, AutoHSD post, live-debug, PythonSV, or any write or
   command-execution control. Bulk learning must remain disabled until a separately
   approved run.
5. Do not convert an assignee, handbook passage, search hit, cache state, timeout,
   historical claim or operational status into current-HSD RCA evidence.

## Kill switch / stop conditions

- Set NEXUS_ENABLE_BULK_LEARNING=false, NEXUS_ENABLE_AUTONOMOUS_ROUTING=false,
  NEXUS_ENABLE_PROCESS_ISOLATION=false, NEXUS_ENABLE_RETRIEVAL_CACHE=false,
  HSDES_WRITE_ENABLED=false and AUTOHSD_ALLOW_SSH_COLLECTION=false, then restart.
- Stop Uvicorn through the service manager/console. For a suspected runaway worker,
  stop the parent service; cancellation cleanup is tested, but application-shutdown
  drain behavior still needs deployment-level verification.
- Stop immediately on any write/SSH/posting attempt, credential exposure, unexplained
  owner/confirmed RCA, repeated backend throttling, worker timeout, or cache inconsistency.
- On circuit-open/throttling, preserve the current checkpoint, stop launching HSDs, and
  do not retry repeatedly. Bulk pause/checkpoint behavior passes mocked tests; verify
  backend state and job status before resuming a real-HSD run.

## Bulk checkpoint recovery

1. Do not edit checkpoint CSV/JSONL files while a job is running.
2. Stop or pause through the owning process API and wait for status to become PAUSED,
   STOPPED, or BATCH_PAUSED_BACKEND_THROTTLING.
3. Back up the entire job directory and record its owner/job ID.
4. Resume only the same source fingerprint after verifying changed-content reanalysis.
5. A checkpoint is not a trusted knowledge promotion. Keep each knowledge namespace
   isolated; bulk qualification is machine-assigned, not human-validated.
6. Do not run two app processes against the same active job directory.

## Knowledge backup and restore

- Local operational KB: use SQLite's backup API or stop the service and copy the DB;
  do not copy a live SQLite file with raw `Copy-Item` and assume consistency.
- Bulk learning: archive the complete job directory (state, checkpoint, Pass-1 snapshots,
  and separate knowledge namespace files). Encrypt and ACL the archive as sensitive HSD data.
- Restore into a staging directory first; validate schema/version and checksum; do not
  merge a namespace into trusted RCA/KB data automatically.
- Retain the previous KB and bulk snapshot until rollback is accepted. Restore/backup
  has not been exercised on an isolated deployment fixture in this phase.

## Incident handling

- Throttling/auth: stop the batch, retain `retrieval_state` and checkpoint, verify the
  HSDES service owner and allowed retry window. Do not interpret as zero attachments.
- Worker timeout/crash: record worker stage/status, preserve already retrieved artifacts,
  confirm no child remains, and mark analysis partial. Do not infer missing owner/cause.
- Security incident: isolate loopback service, revoke affected credentials using the
  approved enterprise process, preserve filenames and audit events, do not copy secret
  values into tickets or logs.
- Bad deployment: rollback using `docs/NEXUS_DEPLOYMENT_READINESS.md`; no DB migration
  should be attempted without an approved backup and compatibility review.

## Logging and retention

Current operational log rotation, structured audit export, report retention, cache purge,
HSD content deletion and backup schedules are not implemented/qualified. Define these
with the data owner before any shared production deployment. Never enable verbose HTTP
headers or log request authorization/cookie values.
