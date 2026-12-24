# NEXUS Deployment Readiness

Audit date: 2026-11-03. Status: **NOT READY FOR CANARY**. This document records
known controls and gaps; it is not authorization to deploy outside loopback.

## Runtime and dependencies

- Validated interpreter: Python 3.14.3 in the workspace virtual environment.
- `requirements-production.txt` pins direct server dependencies observed in that
  environment. It is not a hash-pinned transitive lock, and clean-room installation
  was not tested. Before shared deployment, generate a platform-specific wheelhouse
  or fully resolved hash-locked requirements with approved package sources.
- Paramiko and PyWinRM are deliberately excluded from the read-only server set.
  The existing requirements.txt includes live NUC/PythonSV collection dependencies;
  do not install them in the canary environment until separately approved.
- Windows SSPI/Kerberos dependency is conditional. Validate the supported Windows
  build, ticket renewal, and user identity on the target host before operation.

## Startup

Use `config/nexus.production.env.example` as a variable-name guide only. Do not copy
secret placeholders into a real `.env`; inject `SESSION_SECRET` and credentials from
the approved secret store. Production-like app startup rejects missing, placeholder,
short and low-diversity session secrets; the development fallback is allowed only when
`NEXUS_RUNTIME_MODE=development` is explicitly selected.

Read-only local smoke command:

```powershell
$env:HSDES_WRITE_ENABLED = "false"
$env:AUTOHSD_ALLOW_SSH_COLLECTION = "false"
$env:HOST = "127.0.0.1"
$env:PORT = "8000"
$env:KB_DB_PATH = "var/nexus/kb/hsd_kb.sqlite"
$env:NEXUS_ENABLE_BULK_LEARNING = "false"
$env:NEXUS_ENABLE_PROCESS_ISOLATION = "false"
$env:NEXUS_ENABLE_RETRIEVAL_CACHE = "false"
$env:NEXUS_ENABLE_AUTONOMOUS_ROUTING = "false"
$env:PYTHONPATH = (Get-Location).Path
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

This binds loopback only. Do not change to `0.0.0.0` without a reviewed TLS
reverse-proxy, authentication, firewall, CSRF/session-cookie and data-access design.
The current SessionMiddleware configuration has not been verified for secure-cookie
settings under a proxy.

## Secrets and authentication

- No secret values belong in this file, logs, command-line arguments, browser storage,
  reports, job state or source control. `.env.example` contains placeholders and
  documents NUC credentials; keep it non-secret and do not use it as a production file.
- Prefer per-user Kerberos or an approved least-privilege read-only identity.
- HSDES_WRITE_ENABLED and AUTOHSD_ALLOW_SSH_COLLECTION must remain false. Posting
  endpoints must not be used. Force cannot bypass the HSDES write gate.
- PythonSV, MCP gateways, Axon, SharePoint and external skill integrations are off or
  unconfigured for the proposed read-only canary.
- P0: HSDES Requests/httpx paths now require certificate verification and use the
  configured Intel CA bundle. Missing/invalid trust fails closed; no insecure fallback
  remains. A live Kerberos TLS handshake has not been qualified.

## Filesystem and data classification

HSD text, comments, logs, attachments, reports, Pass-1 snapshots, checkpoints, and
local KB content are Intel internal and may contain sensitive system/ticket data.
Production must place them on approved encrypted storage with least-privilege ACLs,
user/job isolation, retention schedule and backup controls. These ACLs, encryption,
retention, cleanup and restore have not been tested on a deployment host.

- KB_DB_PATH points to SQLite; take a consistent SQLite backup before upgrade.
- Reports use an actor-hashed report subdirectory; downloads require the same actor.
  Under Kerberos, the actor currently resolves to the process OS identity, not a
  delegated user principal. Actual ACL/retention validation remains a P0 blocker.
- Bulk checkpoints and knowledge namespaces are persisted under the configured bulk
  directory. Job lifecycle control is single-process; do not run multiple workers
  against one job directory.
- RetrievalCache is currently in-memory; NEXUS_RETRIEVAL_CACHE_DIR is not a durable
  cache backend. Do not assume cache cleanup/permissions have been implemented.
- Temporary extraction, cache, report and log file ACLs/rotation were not verified.

## Health, version and operations

`GET /api/health` responds and reports mode/KB plus current release version, commit,
dirty-worktree/read-only state, write, posting, SSH, router, process, cache and bulk
flags. The UI displays release identity and main safety/feature badges.
The service does not yet expose a reliable build commit/version, readiness/dependency
health, structured rotating audit log, or alerting/metrics contract. The source tree is
dirty and several Golden JSON files are modified; a reproducible release artifact must
be created from a reviewed commit before deployment.

## Rollback

1. Stop the service and prevent new requests.
2. Preserve job checkpoints, reports and a consistent KB backup in approved storage.
3. Switch the service pointer back to the previous immutable release directory and
   restore its reviewed environment configuration; keep writes and SSH false.
4. Restart on loopback or the approved proxy and check `/api/health` plus a synthetic
   offline smoke test.
5. Do not restore newer knowledge namespaces into an older schema without a migration
   review. Preserve the failed release and audit logs for diagnosis.

Rollback has not been executed in a clean deployment environment.

## Readiness blockers

- Production session secret must be mandatory and validated at startup.
- Kerberos TLS certificate verification must not be disabled.
- Output, cache, KB and checkpoint ACL/retention isolation must be deployed and tested.
- Full offline and feature-matrix suites plus Golden acceptance gate must pass; current
  Golden gate exits 1. Worker/cache/bulk regression tests pass locally, but the live
  HSDES and multi-process deployment paths remain unqualified.
- Transitive dependency lock, clean installation, service supervision, readiness checks,
  structured log rotation, backup/restore and rollback drill remain unvalidated.
- External skills/MCPs are unavailable/unconfigured; they must remain disabled.
