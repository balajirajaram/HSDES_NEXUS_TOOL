# NEXUS Canary Configuration (read-only HSD canary, 5-10 HSDs)

Build: `1.0.0-rc.1` / `706f3134949a8466124ab72d756886fc3c8bacca` / branch `release/nexus-canary-rc1`
Worktree: `%LOCALAPPDATA%\NEXUS\rc\nexus-canary-rc1` (clean, committed). Runtime: `%LOCALAPPDATA%\NEXUS\rc\venv_rc`.
Configuration fingerprint (SHA-256 of version+commit+flags+non-secret canary env): see
`NEXUS_CANARY_BUILD_MANIFEST.json -> configuration_fingerprint_sha256`.

## Principle

Start from the minimum validated feature set: the legacy deterministic analyzer path (HSDES read,
attachment decode, MCA/bank/first-error evidence, report) with every optional/autonomous capability OFF.
A capability is enabled only if it passed *integrated* qualification from the clean RC; unit tests alone
do not enable anything.

## Mandatory (non-negotiable)

| Variable | Value | Enforcement |
|----------|-------|-------------|
| HSDES_WRITE_ENABLED | false | config + posting-safety tests; `/api/health.hsdes_write_enabled=false` |
| posting | false (follows HSDES_WRITE_ENABLED) | `posting_enabled=false` |
| AUTOHSD_ALLOW_SSH_COLLECTION | false | routing/worker tests reject SSH; `ssh_collection_enabled=false` |
| NEXUS_PYTHONSV_RUNTIME_AUTHORIZED | false | PythonSV automatic execution disabled |
| NEXUS_ENABLE_* (all specialists, routing, process isolation, retrieval cache, bulk learning, targeted log search, external crash parser, BIOS POST decoder, handbook guidance) | false | unqualified external capabilities stay NOT_CONFIGURED (fail-closed) |
| NEXUS_RUNTIME_MODE | production | strong SESSION_SECRET required; dev fallback disabled; TLS trust required |
| NEXUS_HSDES_CA_BUNDLE | out-of-band path to `intel_chain.pem` (SHA-256 bfb098121f9361858ec4f3059ebdf941cae72484c4bdff231cb6841b60d7471c) | fails closed if missing/invalid |
| SESSION_SECRET | out-of-band, >=32 chars, >=12 distinct, no placeholder | never written to disk or recorded |
| NEXUS_DATA_ROOT / *_DIR | `%LOCALAPPDATA%\NEXUS\canary\data` (reports, kb, bulk, runs, temporary\axon, logs) | ACL restricted to operator + SYSTEM (`NEXUS_PRODUCTION_STORAGE_QUALIFICATION.md`) |
| NEXUS_DATA_ACL_VERIFIED | true | attestation backed by the storage qualification run on this host |
| NEXUS_VALIDATION_DATA_DIR | RC `golden_cases` (outside the data root) | answer-key separation enforced at startup |
| PYTHON_DOTENV_DISABLED | 1 | no `.env` is read in the canary |

Full non-secret environment: `audit_outputs/nexus_canary_env.json`.

## Enabled for the canary

- Single-HSD read-only analysis via `/api/analyze` (Kerberos SSO read; actor = process OS user on a single-user host).
- Native decoders: MCA (incl. errordump rows, jammed McBank, ambiguity limitation), EWL/RC-Fatal, POST, fabric scope.
- Platform bank maps GNR/SRF/CWF/DMR/SPR with provenance; cross-platform fallback disabled (PLATFORM_BANK_MAP_UNVERIFIED).
- Evidence-ranked primary bank selection with PRIMARY_BANK_NOT_ESTABLISHED abstention; UBOX first-error Port-ID evidence.
- Credential redaction of ticket text; actor-partitioned report storage; release identity in `/api/health`.

## Disabled for the canary

Autonomous routing and all specialists; process isolation worker; retrieval cache; bulk learning; targeted
log search / BugScout cache; external crash parser; BIOS POST decoder adapter; handbook guidance; external
MCP/Geni/Co-Design enrichment (no URLs/tokens configured); PythonSV automatic execution; SSH collection;
LLM presentation layer (offline deterministic mode unless `LLM_*` is deliberately configured - keep OFF).

## Scope limits

Single-user Windows host only (`shared_host_actor_identity=SHARED_HOST_ACTOR_IDENTITY_BLOCKED` for anything
else). No retention policy exists - delete the canary data root after review. SPR bank map is from EDS
Rev 0.9 and marked `reverification_required=true` until Rev 2.4 is inspected.
