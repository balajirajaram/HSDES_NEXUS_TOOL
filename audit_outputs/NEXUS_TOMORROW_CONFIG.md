# NEXUS Tomorrow Configuration

Audit date: 2026-11-03. Intended qualification date: 2026-11-04.
Final verdict: **NOT_READY_FOR_CANARY**. No live-HSD run is authorized by
this audit. This configuration is the conservative environment to use only after the
P0 blockers below are independently closed and a reviewer approves one read-only HSD.

## Decision

| Setting | Tomorrow | Basis |
|---------|----------|-------|
| All 15 `NEXUS_ENABLE_*` capability flags | false | Offline behavior tested for some; no real-HSD integration approval |
| `NEXUS_PYTHONSV_RUNTIME_AUTHORIZED` | false | No per-run authorization; no PythonSV collection |
| `NEXUS_LOG_EXTRACTOR_VERIFY_TLS` | true | Keep TLS verification on; unrelated to the HSDES Kerberos client's `verify=False` |
| `HSDES_WRITE_ENABLED` | false | No write/posting path allowed |
| `AUTOHSD_ALLOW_SSH_COLLECTION` | false | No automatic SSH |
| LLM presentation flags | false | Keep analysis deterministic/offline |
| `SHAREPOINT_KB_ENABLED` | false | Not configured |
| Live HSD access | BLOCKED | Golden gate, HSDES TLS, session-secret enforcement, and data-isolation blockers remain |

The 15 capability flags, runtime authorization flag and TLS verification flag make
the 17 boolean NEXUS settings. The 15 capability flags and runtime authorization are
false; TLS verification remains true. Feature flags are listed individually in
`NEXUS_TOMORROW_FEATURE_FLAGS.md`.

## P0 Preconditions

Do not use the application against a real HSD until all are met:

- Golden acceptance passes its declared thresholds or receives an explicit, reviewed waiver.
- HSDES Kerberos transport validates certificates; `NEXUS_LOG_EXTRACTOR_VERIFY_TLS=true`
  does not alter the `verify=False` calls in `app/hsdes_client.py`.
- Startup rejects an absent/default `SESSION_SECRET`; the current app accepts a development fallback.
- Reports, KB, checkpoints and logs use approved storage/ACL/retention.
- An immutable reviewed commit is produced from a clean release worktree.

## Exact Environment (After Approval Only)

Never put credentials in this document or print them. Inject `SESSION_SECRET` and any
approved read-only HSDES authentication from the enterprise secret store. The preflight
must reject an absent or `change-me-dev-secret` session secret without echoing its value.

```powershell
$env:HSDES_WRITE_ENABLED = "false"
$env:AUTOHSD_ALLOW_SSH_COLLECTION = "false"
$env:NEXUS_ENABLE_TARGETED_LOG_SEARCH = "false"
$env:NEXUS_ENABLE_EXTERNAL_CRASH_PARSER = "false"
$env:NEXUS_ENABLE_BIOS_POST_DECODER = "false"
$env:NEXUS_ENABLE_AUTONOMOUS_ROUTING = "false"
$env:NEXUS_ENABLE_MCA_SPECIALIST = "false"
$env:NEXUS_ENABLE_ACPI_SPECIALIST = "false"
$env:NEXUS_ENABLE_PYTHONSV_READONLY = "false"
$env:NEXUS_ENABLE_AXON_SPECIALIST = "false"
$env:NEXUS_ENABLE_CPLD_SPECIALIST = "false"
$env:NEXUS_ENABLE_SECURITY_SPECIALIST = "false"
$env:NEXUS_ENABLE_MANAGEABILITY_SPECIALIST = "false"
$env:NEXUS_ENABLE_HANDBOOK_GUIDANCE = "false"
$env:NEXUS_PYTHONSV_RUNTIME_AUTHORIZED = "false"
$env:NEXUS_ENABLE_PROCESS_ISOLATION = "false"
$env:NEXUS_ENABLE_RETRIEVAL_CACHE = "false"
$env:NEXUS_ENABLE_BULK_LEARNING = "false"
$env:NEXUS_LOG_EXTRACTOR_VERIFY_TLS = "true"
$env:LLM_REPHRASE_ENABLED = "false"
$env:LLM_COMMENT_SUMMARY_ENABLED = "false"
$env:LLM_TEST_SUGGESTION_ENABLED = "false"
$env:SHAREPOINT_KB_ENABLED = "false"
$env:KB_DB_PATH = "<approved isolated per-user path>"
$env:PYTHONPATH = (Get-Location).Path
```

Do not start Uvicorn for live-HSD use until the P0 preconditions are signed off.
Once approved, bind only to `127.0.0.1`, use one HSD at a time, and stop on any
throttle/auth/partial state or safety violation. No bulk, PythonSV, Live Debug,
write, post, or SSH action is authorized by this configuration.
