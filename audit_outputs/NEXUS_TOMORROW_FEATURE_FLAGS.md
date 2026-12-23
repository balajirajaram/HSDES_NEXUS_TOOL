# NEXUS Tomorrow Feature Flags

Audit: 2026-11-03. Runtime values were read from `rc_20261103_configuration.json`;
current registry snapshot was rebuilt from `app.capability_registry` (11 total,
4 available, 0 enabled). "Validated" means direct offline/mock behavior evidence exists
for the listed scope; it is not release acceptance or permission to enable against HSDES.

| Flag | Default | Validated | Dependency | Safe to enable tomorrow | Reason |
|------|---------|-----------|------------|-------------------------|--------|
| NEXUS_ENABLE_TARGETED_LOG_SEARCH | false | YES | autonomous router; local text | NO | Search threshold/provenance tested offline; no HSD canary or accuracy qualification |
| NEXUS_ENABLE_EXTERNAL_CRASH_PARSER | false | YES | local BugScout parser | NO | Structural parse/fallback tested; some source-line provenance remains incomplete |
| NEXUS_ENABLE_BIOS_POST_DECODER | false | NO | DAIV BIOS decoder | NO | Capability is ACCESS_UNAVAILABLE; POST intent only is tested |
| NEXUS_ENABLE_AUTONOMOUS_ROUTING | false | YES | capability registry and adapters | NO | 17/17 primary intents, deterministic selection/fallback; overall Golden gate and live integration fail |
| NEXUS_ENABLE_MCA_SPECIALIST | false | YES | native `app.log_triage` MCA decoder | NO | Reuses native decoder and provenance; keep new route disabled for real-HSD run |
| NEXUS_ENABLE_ACPI_SPECIALIST | false | NO | external ACPI/power specialist | NO | ACCESS_UNAVAILABLE; handbook fallback is not a specialist |
| NEXUS_ENABLE_PYTHONSV_READONLY | false | NO | PythonSV runtime/tooling and per-run authorization | NO | Tooling/auth not qualified; no automatic collection |
| NEXUS_ENABLE_AXON_SPECIALIST | false | NO | Axon integration and credentials | NO | External capability unavailable/unconfigured |
| NEXUS_ENABLE_CPLD_SPECIALIST | false | NO | PSE CPLD skill | NO | External capability unavailable |
| NEXUS_ENABLE_SECURITY_SPECIALIST | false | NO | PSE security/TDX skill | NO | External capability unavailable |
| NEXUS_ENABLE_MANAGEABILITY_SPECIALIST | false | NO | PSE manageability/BMC skill | NO | External capability unavailable |
| NEXUS_ENABLE_HANDBOOK_GUIDANCE | false | YES | local BugScout HandbookRAG | NO | Autonomous selection and evidence separation tested; guidance is not RCA evidence |
| NEXUS_PYTHONSV_RUNTIME_AUTHORIZED | false | NO | explicit per-run approval + PythonSV tool | NO | Keep false; no live collection authorized |
| NEXUS_ENABLE_PROCESS_ISOLATION | false | YES | allowlisted spawned worker | NO | small/200 KB results, timeout, cancellation and cleanup tested; app shutdown drain not qualified |
| NEXUS_ENABLE_RETRIEVAL_CACHE | false | YES | resilient HSDES retrieval client | NO | TTL, single-flight, partial state, and text redaction tests pass; no live backend qualification |
| NEXUS_ENABLE_BULK_LEARNING | false | YES | HSDES client, analyzer, checkpoints/namespaces | NO | Inputs, resume, changed-content, throttle pause tested; no real-HSD job authorized |
| NEXUS_LOG_EXTRACTOR_VERIFY_TLS | true | NO | Log Extractor CA bundle | YES | No live certificate test; never disable TLS; this does not fix `verify=False` in HSDES Kerberos transport |

The 17 rows above are every boolean `NEXUS_*` setting in the runtime configuration
snapshot. A YES is scoped to the evidence stated and does not override the failed
Golden gate or P0 security controls.

## Related Safety Controls

| Control | Observed default | Tomorrow | Evidence |
|---------|-----------------|----------|----------|
| HSDES_WRITE_ENABLED | false | false | health/config snapshot; write/force-bypass tests |
| AUTOHSD_ALLOW_SSH_COLLECTION | false | false | config snapshot; deny-path tests |
| Posting | false (same server write gate) | not attempted | no independent auto-post flag; posting tests deny force bypass |
| LLM_REPHRASE_ENABLED | false | false | keep off for qualification |
| LLM_COMMENT_SUMMARY_ENABLED | false | false | keep off for qualification |
| LLM_TEST_SUGGESTION_ENABLED | false | false | keep off for qualification |
| SHAREPOINT_KB_ENABLED | false | false | gateway not configured |

## Tunable Defaults (Not Enablement Approval)

Worker wall clock 60 s; retrieval TTL 300 s and memory cap 50,000,000 bytes;
cache is in-memory. Retrieval attempts 3, backoff 1-30 s, circuit threshold/cooldown
5/60 s. Attachments: concurrency 4, file cap 8,000,000 bytes, total 12,000,000 bytes.
Log Extractor timeout/attempts/backoff 900 s / 3 / 2 s; lookback/lookahead 24/24 h.
Values are configuration, not measured performance or availability. Secret values omitted.
