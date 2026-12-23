# NEXUS Data Isolation and Retention Inventory

Audit date: 2026-11-04. Scope: current workspace implementation and configured paths.
Verdict: **NOT_READY_FOR_CANARY**. No live HSD was read. HSDES writes, posting and
SSH remain disabled. Structural path checks do not prove this machine's Windows ACLs,
BitLocker state, enterprise retention, backup or restore behavior.

## Store Inventory

| Store / location | Purpose and content | Sensitivity | Retention / cleanup | Permissions, user/run isolation, encryption |
|---|---|---|---|---|
| HSD article/comments: process memory in `HSDESClient`/`analyze` | Current article, comments, metadata and decoded text | Intel Confidential ticket content | Request-scoped references; reclaimed with process/request; no explicit zeroization | Network response held by application process. No per-request OS memory boundary. TLS now requires certificate validation. |
| HSD attachments: process memory | Downloaded/decoded attachment bytes/text; caps 8 MB/file and 12 MB total | Intel Confidential logs and system data | In-memory and released after analysis; no persistent attachment directory in this path | Bounds tested. No disk encryption/ACL question for in-memory data; process dump/swap behavior is OS-managed and unverified. |
| Analysis reports: `NEXUS_REPORT_DIR/<sha256(actor)>/` (development default `output/<actor-hash>/`) | Markdown and HTML analysis reports, may contain article text and RCA | Intel Confidential | No automated retention or cleanup; manual deletion only | Writes and downloads use an authenticated actor hash. Under Kerberos, actor identity currently resolves to the process OS user, not a delegated HTTP principal; require single-user loopback operation or an externally verified principal mapping. |
| Operational KB: `KB_DB_PATH` (development default `kb/hsd_kb.sqlite`) | SQLite signatures, derived root-cause/hypothesis, resolution, HSD IDs, provenance and mechanism identity | Intel Confidential derived data | Persistent until operator deletes/backs up the DB; no automatic TTL | Production requires a dedicated operational-KB path under the user data root. SQLite file/WAL ACLs, encryption and backup/restore were not inspected. |
| Retrieval cache: per-client in-memory `RetrievalCache` | Sanitized successful article/attachment retrieval objects and provenance metadata | Intel Confidential while resident | TTL, byte-cap eviction, explicit clear, or process exit; it is not a disk cache | Per-client memory object; no shared static cache. No disk permissions. Memory dump/swap and cross-process behavior are unverified. |
| Bulk jobs: `NEXUS_BULK_LEARNING_DIR/<job_id>/` | `state.json`, per-HSD `checkpoint.csv`, Pass-1 evidence snapshots and machine-class `knowledge/*.jsonl` | Intel Confidential articles, comments, evidence and derived classifications | Persists until operator removes the job directory; no automatic retention/secure erase | Production requires a separate bulk root under a per-user data root. Job ID and API owner checks exist; filesystem ACL and multi-process/shared-root safety are unverified. |
| AutoHSD run artifacts: `AUTOHSD_RUN_ROOT/<hsd>/<run_id>/` | Collected logs, command audit, reports, before/after snapshots and manifest | Intel Confidential; may include node and platform details | Persists until manual cleanup; no schedule | Now configurable to a dedicated run root. Per-run directory is unique; OS ACL, user isolation and encryption were not validated. SSH remains OFF. |
| Axon CLI temporary download: `NEXUS_AXON_TEMP_DIR/axon_<uuid>_*` (OS temp in development) | Temporary record JSON and log files | Intel Confidential logs | `finally` removes the temporary directory; cleanup uses best-effort `rmtree` | Production temp root is configurable under the isolated data root. Filesystem ACL, crash-leftover cleanup and encryption are unverified. |
| BugScout targeted-search cache: `NEXUS_BUGSCOUT_CACHE_DIR` or standalone `option-d-copilot/src/cache_log_search/cache/` | Indexed log chunks and registry metadata | Intel Confidential logs and source paths | Persistent; no TTL/automatic purge in the local searcher | Searcher now honors the configured path. Production requires the path under the isolated user root if the capability is enabled. Default standalone path is not production-safe. Capability remains OFF. |
| Curated historical guidance: `app/knowledge/debug_kb.json` | Packaged, curated reference/debug guidance | Internal reference content | Source-controlled release asset; removed with release | Read-only packaged content, separate from user KB and bulk namespaces. It is guidance, not current-HSD evidence. |
| Trusted/curated corpora: `audit_outputs/trusted_*`, `trusted_cases/` | Candidate, validation, learning and reviewer artifacts | Intel Confidential ticket data and derived labels | Workspace artifacts; no automatic retention/cleanup | Not an application operational store. Exclude from the canary package unless specifically approved; workspace ACL/encryption are unverified. |
| Golden validation cases: `golden_cases/**/*.json` | Expected RCA/owner labels and source evidence for offline benchmark | Sensitive validation truth | Retained for tests in the workspace; no production cleanup policy | Not needed by the service package. Release packaging must exclude Golden fixtures. App historical-repro module has no runtime caller in the active analyzer path. |
| Holdout answer keys: `audit_outputs/rc_offline_holdout_answers.json` | Synthetic expected outputs for blind checks | Validation answer key | Retained in audit workspace; manual cleanup | Not imported by the analyzer or runtime config. Must be kept outside the production package and outside `NEXUS_DATA_ROOT`; validator enforces the latter. |
| Worker output | Allowlisted child results returned by multiprocessing Pipe | Same sensitivity as input evidence | In-memory IPC only; no worker output file is written by `process_worker` | Child environment strips credential-like variables; parent/child are separate processes, not a privilege sandbox. Pipe payloads are transient; process dump/swap unverified. |
| External Batch/Crashdump outputs | User-supplied BugScout CLI input/output directories | May contain logs and HSD content | Controlled by caller/tool; no unified retention | Not covered by NEXUS data-root enforcement. Do not expose these operations in a shared canary without separate authorization and ACL review. |

## Separation Rules

Production-like startup now requires `NEXUS_DATA_ROOT`, `NEXUS_DATA_ACL_VERIFIED=true`,
absolute operational paths contained beneath that root, and disjoint report, SQLite KB,
bulk, run, temporary and enabled BugScout cache roots. Validation data must resolve
outside the operational root. No operational code reads `rc_offline_holdout_answers.json`.
The normal Golden fixture input builder passes only title, description, log text and
machine evidence; a synthetic sentinel test proves expected owner/root-cause fields are
not included in that input.

This policy checks configuration and path overlap. `NEXUS_DATA_ACL_VERIFIED` is an
operator attestation, not an ACL inspection. This audit did not inspect Windows ACL
principals, inherited permissions, BitLocker, NTFS encryption, endpoint backups, or
retention configuration. The `/api/report` endpoint is basename-restricted and actor-
partitioned, but the Kerberos actor is the process identity and does not prove a distinct
human principal. Until ACL/retention are externally verified and the service is
restricted to one approved user, data isolation remains a P0 canary blocker.

## Validation Evidence

- `tests/test_data_isolation.py`: 4 passed; disjoint production roots, overlap rejection,
  synthetic per-user/run separation and answer-key exclusion.
- `tests/test_bulk_learning_api.py`: owner-scoped job access remains covered.
- `tests/test_retrieval_resilience.py`: TTL/eviction and in-memory cache behavior.
- `tests/test_process_isolation.py`: worker environment scrub and no-child cleanup.
- No ACL, encryption, retention, backup/restore, filesystem-crash recovery or production
  deployment test was run.
