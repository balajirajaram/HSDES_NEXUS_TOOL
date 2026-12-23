# NEXUS Autonomous Routing — Test Results

Read-only. Master flag `NEXUS_ENABLE_AUTONOMOUS_ROUTING` default OFF; the
legacy `analyze()` path never consults the router. Evidence sample routes
MCA + UPI + crashdump + POST + CXL + power intents.

| Config | Master | Completion | Executed | Merged evidence | Skipped |
|--------|--------|-----------|----------|-----------------|---------|
| ALL_OFF | False | ROUTING_DISABLED | - | 0 | 7 |
| TARGETED_LOG_SEARCH | True | SUCCESS | targeted_log_search | 1 | 6 |
| EXTERNAL_CRASH_PARSER | True | SUCCESS | external_crash_parser | 0 | 6 |
| MCA_SPECIALIST | True | SUCCESS | mca_specialist | 0 | 6 |
| BIOS_POST_DECODER | True | NO_CAPABILITY_EXECUTED | - | 0 | 7 |
| HANDBOOK_GUIDANCE | True | NO_CAPABILITY_EXECUTED | - | 0 | 7 |
| ALL_VALIDATED_ON | True | SUCCESS | mca_specialist;external_crash_parser;targeted_log_search | 1 | 4 |

## Observations
- ALL_OFF → ROUTING_DISABLED, nothing executed (existing path untouched).
- Each flag ON executes only its own capability; others skipped with reason.
- Unavailable externals (BIOS POST, specialists) skipped UNAVAILABLE, never crash.
- Guidance never enters merged RCA evidence (RCA_ELIGIBLE_CLASSES gate).
- False Confirmed RCA = 0 in every configuration.