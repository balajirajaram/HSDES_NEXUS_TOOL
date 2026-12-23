# NEXUS vs Existing Similar Tool: Phoenix AtScale AutoTriage and Advisors

Date: 2026-11-03. Scope: Phase 2 comparison only. The supplied 15-slide
`Phoenix AtScale AutoTriage and Advisors.pptx` is strategy/presentation evidence,
not source code. No Phoenix runtime, API, repository, test suite, or account is
available in this workspace. Accordingly, Phoenix implementation claims are marked
DECK_ONLY and are not represented as executable validation. The local executable
comparison target is `option-d-copilot/src` (BugScout/Option-D) plus NEXUS.
Detailed capability rows: [NEXUS_VS_EXISTING_TOOL.csv](NEXUS_VS_EXISTING_TOOL.csv).

## Evidence inspected

- Phoenix deck: 15 slides. Claims include fleet telemetry ingestion; NGA and iConsole
  metadata; AutoHSD/AutoMerge; same-host and fleet-wide cascade grouping; DKA vector
  matching; GENI summaries; Hard Hang AI triage; and fleet/program/node/symptom UI.
- Phoenix deck identifies Axon MCP integration, GENI next-step recommendations, rule
  mining and recurrence corpus/chatbot as roadmap or future work, not completed features.
- Phoenix deck states Hard Hang scope and reports production metrics, but supplies no
  benchmark script, source, denominator definitions, per-case labels, or test evidence.
  Treat the reported 88% ticket reduction, days-to-under-one-hour, and savings strictly
  as deck claims, not a measured NEXUS comparison.
- Local Option-D README explicitly describes its batch prepare/finalize path as manual
  Copilot-assisted prompt preparation, not automated Step 2 LLM analysis. It includes
  local crashdump parser, HandbookRAG, cache-log indexing/search, live-debug runner,
  reports, and HSDES write scripts. Write scripts are out of scope for NEXUS read-only routing.
- NEXUS local evidence: FastAPI/analyze path, native MCA/fabric/POST decode, BugScout
  bridge, capability registry/router, HSDES client, bulk-job manager/API/UI, tests and
  the 48-case offline Golden benchmark. Current release audit: baseline test totals hold,
  but worker/cache/bulk qualification probes and the Golden acceptance gate fail.

## Comparison summary

| Area | Finding | Classification |
|------|---------|----------------|
| Fleet telemetry, SUT scheduling, VictoriaMetrics/Elastic/NGA/iConsole ingestion | Phoenix deck claims a centralized at-scale fleet platform; NEXUS is HSD-centric and no Phoenix implementation is available to inspect | OTHER_TOOL_STRONGER (deck scope only) |
| AutoHSD/AutoMerge and cascade grouping | Phoenix deck claims production pipeline and same-host/fleet cascade; NEXUS does not create/merge HSD tickets and must not add writes in this closure | OTHER_TOOL_STRONGER for fleet workflow; NOT_COMPARABLE for read-only RCA |
| Program/failure-type/node/fleet UI | Phoenix deck describes fleet dashboards; NEXUS UI is ticket analysis, batch, toolbox and reports | OTHER_TOOL_STRONGER (deck scope only) |
| Single-HSD HSDES retrieval and bounded attachments | NEXUS has inspected REST retrieval, attachment enumeration, byte/concurrency caps and read-only gates; Phoenix input connectors are deck-level | NEXUS_STRONGER on inspectable HSD path; Phoenix scale UNKNOWN |
| MCA/bank/MCACOD/MSCOD decode | NEXUS includes inspectable deterministic decoder tables and focused tests; Phoenix deck says register/Axon decode speedup but gives no field-level output contract | NEXUS_STRONGER on inspectable decode; comparative runtime quality UNKNOWN |
| UPI/TOR/fabric/first error | NEXUS has deterministic local fabric and evidence pipeline; benchmark first-error accuracy is only 2.4% on the current labeled denominator | NEXUS has more inspectable logic; production parity FAIL on first-error quality |
| Crashdump parsing, HandbookRAG and cached local search | Local BugScout provides reusable implementations; NEXUS bridge/adapters exist but search/index side effects and hard execution isolation remain qualification gaps | COMPLEMENTARY; safe adapter reuse candidate |
| Similar-case vector search, Sighting Central/DKA, recurrence corpus | Phoenix deck claims DKA lookup; recurrence corpus is roadmap; NEXUS local KB/MCP paths exist but external gateways are unconfigured | UNKNOWN / COMPLEMENTARY; no source-level Phoenix comparison |
| Skills/MCPs, GENI, CoDesign, Axon | Phoenix describes some live/future integrations; NEXUS has optional config and local adapters but these gateways are not configured in the app environment | COMPLEMENTARY; ACCESS/CONFIGURATION HOLD |
| PythonSV/live register collection | Both ecosystems show or imply live debug collection; NEXUS disables runtime authorization and does not permit automatic SSH | NOT_COMPARABLE under current safety constraints |
| Confidence/evidence provenance | NEXUS exposes canonical RCA fields, evidence gates and provenance tests; its benchmark shows high false-attribution and poor first-error metrics | NEXUS_STRONGER in inspectable safety architecture; quality gap remains |
| Bulk/checkpoint/resume | NEXUS job API/UI and checkpoints are now present with mocked tests; no live bulk run; persistent runtime and error recovery remain unqualified | NEXUS_STRONGER than local Option-D manual batch; Phoenix UNKNOWN |
| Deployment/operations | Phoenix deck claims enterprise cloud platform; NEXUS is a local FastAPI tool with incomplete production packaging/runbook gates | OTHER_TOOL_STRONGER (deck claim, not executable verification) |

## Top Phoenix capabilities NEXUS lacks

1. Fleet-wide telemetry ingestion and SUT/system scheduling across NGA, iConsole,
   ElasticSearch, VictoriaMetrics and BMC sources.
2. Cause-effect cascade grouping across same-host and fleet incidents and system-level
   failure-spread/severity dashboards.
3. AutoHSD/AutoMerge ticket creation and disposition workflow. This is intentionally
   excluded from current NEXUS scope because writes are disabled.
4. Fleet/program/node drill-down UI and fleet health/stability views.

These are scope differences, not Phase 3 implementation targets. The deck is not enough
source evidence to reproduce Phoenix rules, data contracts, or operational controls.

## Top capabilities NEXUS does better (verified locally)

1. Read-only HSD analysis with explicit write/SSH gates and force-bypass tests.
2. Inspectable deterministic MCA/MCE bank/MCACOD/MSCOD and fabric parsing with local
   fixtures and provenance fields.
3. Bounded HSD attachment retrieval, explicit partial/enumeration states, and a local
   Golden benchmark with per-case output.
4. Separate historical/guidance evidence classes and an explicit RCA_BLOCKED path.

Caveat: the current Golden gate fails; first-error accuracy is 2.4%, false attribution
is 41.7%, while False Confirmed RCA is 0. Passing the safety claim is not an accuracy pass.

## Safe reuse candidates

- Reuse BugScout pure `parse_crashdump_text` and `HandbookRAG.retrieve` behind a hard
  bounded worker. Guidance must remain DOMAIN_GUIDANCE and cannot set owner/confidence.
- Reuse BugScout cached-log search only through a read-only adapter that preserves source
  file, line locator, index version, and partial/full state. Do not enable its cache-index
  writing path in the default analysis route.
- Reuse local report/render components only where they preserve NEXUS evidence gates.
- Do not import `_write_hsd.py`, `write_single_response.py`, `write_batch_responses.py`,
  SSH/NUC live-debug, AutoMerge, or ticket posting into the NEXUS normal route.

## Duplicates and merge decisions

NEXUS native MCA decode is stronger and more complete than the available BugScout crash
summary for MCACOD/MSCOD. Keep it authoritative; BugScout crash parsing is only structural
corroboration. NEXUS targeted in-memory search overlaps BugScout cache search; keep one
router-visible capability with provenance rather than two competing searches. Handbook
RAG complements deterministic decode and must stay a separate namespace. Existing NEXUS
and Option-D batch systems have different contracts: Option-D's is manual prompt workflow;
NEXUS bulk is autonomous and checkpointed. Do not merge their write-enabled paths.

## Phase 3 gap selection

Only the following proven local defects are implementation candidates; no Phoenix-only
feature is selected:

- **P0:** retrieval cache TTL is bypassed by permanent request dedup; concurrent same-key
  requests duplicate backend calls; embedded credential text survives cache sanitization.
- **P0:** worker joins before draining large queue output (fast 200 KB result falsely times
  out); subprocess inherits environment and accepts arbitrary dotted function names.
- **P0:** bulk throttle/error cases may be marked as completed instead of pausing; changed
  content resume must reanalyze; owner assignment must never qualify as root-cause history.
- **P1:** integrate saved-query/EQL/CSV/list preview with visible checkpoint/resume state;
  autonomous handbook routing and valid MCA execution must be demonstrated, not only registered.
- **P1:** expose version/read-only/router/retrieval/bulk status in UI/health; verify operations,
  deployment, rollback, backup and kill-switch behaviors.

## Single recommended implementation batch

Complete and test the user-facing bulk lifecycle and its eight isolated qualification
namespaces; repair only proven worker/cache/throttle/qualification defects; then execute
router/autonomy and UI/API fixtures. Keep HSDES writes, SSH, posting, AutoMerge, and external
Phoenix actions disabled. Phase 7 must remain NOT_READY_FOR_CANARY until these tests and the
Golden acceptance gate are addressed. No Phoenix code was copied because none was accessible.
