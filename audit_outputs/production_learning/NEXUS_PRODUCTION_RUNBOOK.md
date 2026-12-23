# NEXUS Read-Only Runbook (rc.3)

Scope: single-user host, read-only analysis. Not a production release; see the readiness document.

## Pinned build

- Version 1.0.0-rc.3, commit `702b2893e88b6a07a9fc0e4e3aab28d1254cf99d`, worktree `%LOCALAPPDATA%\NEXUS\rc\nexus-canary-rc3`, venv `%LOCALAPPDATA%\NEXUS\rc\venv_rc`.
- Never edit the worktree. Verify with `git status --porcelain` (must be empty) before each run.

## Required configuration

- `HSDES_WRITE_ENABLED=false`, `AUTOHSD_ALLOW_SSH_COLLECTION=false`, `NEXUS_PYTHONSV_RUNTIME_AUTHORIZED=false`, `NEXUS_ENABLE_PYTHONSV_READONLY=false`.
- Autonomous routing, bulk learning and retrieval cache stay off until separately qualified.
- TLS verification required; set `NEXUS_HSDES_CA_BUNDLE` to the Intel CA chain (not committed).
- Run with a fresh data root; set `PYTHONDONTWRITEBYTECODE=1`.

## Per-run procedure

1. Run the preflight (`audit_outputs\second5_preflight.ps1`) and require `PREFLIGHT=PASS`.
2. Run one HSD at a time with the 900 s case timeout; stop on the first non-zero exit.
3. Input is the HSD ID, the symptom string and the fetch-attachments flag only. Never supply historical RCA or an expected answer.
4. Scan the data root with `audit_outputs\nexus_secret_scan.py`, then archive it before reuse.
5. After the run: worktree clean, no python processes left.

## Saved-query access

Use a single read-only GET per page with small pages and a long read timeout. On timeout or throttle, checkpoint and pause; do not retry in a loop. Never record a timeout as an empty result.

## Stop conditions

HSDES write, posting, automatic SSH, TLS failure, missing actor, secret leak, False Confirmed RCA, unsafe CONFIRMED, owner without evidence, partial retrieval shown as complete, configuration drift, case timeout.

## Health

Preflight output shows `read_only_mode`, `posting_enabled`, `hsdes_write_enabled`, `ssh_collection_enabled`, TLS state, commit, dirty flag and actor presence. Any deviation means stop.

## Not yet verified

Retention cleanup, log rotation, shared-host deployment, backup/restore of knowledge and a dedicated kill switch.
