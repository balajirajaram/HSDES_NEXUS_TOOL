# NEXUS Production Storage Qualification

Generated 2026-11-21 11:37 by $me = GAR\rbalaji (admin shell: False). Host: SOC-5CG52405C2.
Canary data root: `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data` (LOCALAPPDATA; outside OneDrive sync). The development stores under the
repository (output/, kb/, autohsd_runs/, audit_outputs/) are NOT the canary stores; they live under a
OneDrive-synchronised path and are reported here only for comparison.

## Canary runtime stores (writable, per-user root)

| Store | Path | Exists | Owner | Non-owner principals (other than SYSTEM/Administrators) | Inherited ACEs | Write/read probe | Cleanup | Retention | Backup | Sensitive content |
|-------|------|--------|-------|-------------------------------------------------------|----------------|------------------|---------|-----------|--------|-------------------|
| reports | `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data\reports` | True | GAR\rbalaji | none | 0 | True | none automatic (reports persist) | NONE CONFIGURED - operator policy required | operator (contains HSD text; redacted credential values) | HSD ticket text + decoded logs; credentials redacted at ingest |
| operational_kb | `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data\kb` | True | GAR\rbalaji | none | 0 | True | none automatic | NONE CONFIGURED | operator (learned KB sqlite) | ticket-derived signatures |
| bulk_checkpoints | `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data\bulk` | True | GAR\rbalaji | none | 0 | True | job-scoped; checkpoints persist | NONE CONFIGURED | operator | HSD ids + status; no credentials |
| run_artifacts | `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data\runs` | True | GAR\rbalaji | none | 0 | True | none automatic | NONE CONFIGURED | operator | collected logs (may contain hostnames/usernames) |
| temporary_worker | `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data\temporary\axon` | True | GAR\rbalaji | none | 0 | True | deleted in finally (axon_record.rmtree); worker Pipe not disk | transient | not required | downloaded recordings |
| logs | `C:\Users\rbalaji\AppData\Local\NEXUS\production_learning\data\logs` | True | GAR\rbalaji | none | 0 | True | none automatic | NONE CONFIGURED | operator | no secrets: TLS errors replaced by TLS_VERIFICATION_FAILED |

## Read-only inputs (repository-resident)

| Input | Path | Exists | Owner | Non-owner principals | Note |
|-------|------|--------|-------|----------------------|------|
| trusted_knowledge | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\app\knowledge` | True | GAR\rbalaji | Everyone | shipped with the release |
| historical_guidance_kb | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\kb` | True | GAR\rbalaji | Everyone | development KB; canary uses operational_kb under the data root |
| validation_answer_key | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\golden_cases` | True | GAR\rbalaji | Everyone | must stay outside NEXUS_DATA_ROOT (config.validate_data_isolation VALIDATION_DATA_MUST_BE_SEPARATE) |
| retrieval_cache | (in-memory only; config.NEXUS_ENABLE_RETRIEVAL_CACHE, no disk path) | n/a | n/a | n/a | not persisted |

## Development stores (comparison only, OneDrive-synchronised)

| Store | Path | Non-owner principals | Inherited ACEs |
|-------|------|----------------------|----------------|
| output | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\output` | Everyone | 4 |
| kb | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\kb` | Everyone | 4 |
| autohsd_runs | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\autohsd_runs` | Everyone | 4 |
| audit_outputs | `C:\Users\rbalaji\OneDrive - Intel Corporation\Documents\Intel\projects_GHCP\Auto_HSD_analyser_RDT and UPI\audit_outputs` | Everyone | 4 |

## Findings

- Effective ACL on the canary root is restricted to `GAR\rbalaji` and `NT AUTHORITY\SYSTEM` with inheritance removed (icacls /inheritance:r). Administrators of the host retain takeover ability by design of Windows; this is not a per-user guarantee against local administrators.
- Actor/run separation: reports are written under a SHA-256(actor) directory and downloads require the same actor; bulk jobs record owner; run_id is attached to every analysis result.
- Encryption: NOT VERIFIED. No BitLocker/EFS inspection was performed by this script; do not claim encryption at rest.
- Retention: NO automatic retention/cleanup exists for reports, KB, bulk checkpoints, runs or logs; temporary worker downloads are removed deterministically. An operator retention policy is required before any multi-week canary.
- Backup: not configured; the canary root is disposable test data owned by the operator.
- Shared-host scope: the ACL above isolates the OS user, not individual humans behind a shared service account. Multi-user hosting remains SHARED_HOST_ACTOR_IDENTITY_BLOCKED.

## Verdict: DATA_ISOLATION_QUALIFIED_SINGLE_USER_HOST

Scope of the verdict: a single-user Windows host where the canary operator is the only interactive user of the data root, with the NEXUS service running as that same user. It does not qualify shared/multi-user hosting, encryption at rest, or retention.
