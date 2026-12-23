# NEXUS Read-Only Release Report

Historical 2026-11-03 release snapshot. Superseded by the authoritative
`NEXUS_PRODUCTION_GATE.md` and `NEXUS_P0_CLOSURE_REPORT.md` (2026-11-04). Its metrics
predate TLS/session/data-root hardening and the corrected owner-family comparator.
Do not use the historical sections below as the current release decision.

## 1. Final Verdict

READ_ONLY_RELEASE_CANDIDATE_FAIL. The Golden gate and P0 security/deployment controls
fail. No real HSD was read or analyzed during this validation.

## 2. Test Counts

pytest: **572 passed + 95 subtests**, exit 0. unittest: **567 tests OK**, exit 0.
Compared with the supplied 524/519 baseline, the current suite contains 48 additional
passing tests. `tools.release_metrics` exits 0. No application source or Golden label
was edited during this audit.

## 3. Golden Benchmark

Core 7/48; actual predictions 42/48; actionable 28/48; normalized owner 75.0%; strict
owner 28.6%; first-error 1/41 = 2.4%; false attribution 20/48 = 41.7%; full-field
pass 0/48; False Confirmed RCA 0/48. Benchmark exit 1. Aggregate metrics match the
recorded baseline. No labels were changed; a prior structured prediction snapshot is
unavailable, so a per-case changed-prediction list cannot be asserted.

## 4. False Confirmed RCA

**0/48** on the current Golden run. This does not offset the failed ownership and
first-error thresholds.

## 5. Autonomous Routing

Offline fixture result: 17/17 primary intents, deterministic selection, zero
unnecessary targeted searches, no user-named Skill/MCP, selection reasons recorded,
local handbook guidance selected separately, and parser failure isolated. Four
external specialists were unavailable/skipped. Dedicated UPI/TOR/CXL/power/security/
manageability and router-level contradiction execution remain absent. No live HSDES
or MCP path was qualified.

## 6. Process Isolation

Small and 200 KB worker results completed in **491 ms** and **429 ms** in the final
probe; worker cleanup showed zero active children and the synthetic credential-like
environment marker was absent. GIL-bound timeout, parent survival, partial state and
cancellation cleanup tests pass. Application-shutdown drain and an OS-level security
sandbox are not established.

## 7. Retrieval Resilience

Mock tests pass for cache hit/miss/TTL, expired refetch, one-call concurrent single-
flight, partial state, credential-like text redaction, bounded retries, throttling,
circuit transitions, recovery and enumeration-vs-zero distinction. No live HSDES
retrieval was executed. Cache hit/miss latency and HTTP-date Retry-After behavior were
not measured in the final probe; the cache remains process-memory only.

## 8. Bulk Learning

Offline/mock validation passes saved-query URL, SELECT-only EQL, CSV and ID-list
preview; deduplication; checkpoint-before-analysis; Pass-1 evidence snapshot; separate
Pass-2 history comparison; Pass-3 machine qualification; changed-content reanalysis;
pause/resume/stop; partial timeout; and throttle-triggered checkpoint/pause. The eight
knowledge classes remain machine classifications, not human truth. No live query or
bulk job was run; execution stays disabled.

## 9. Holdout Isolation

`ANSWER_KEY_EXPOSURE_CHECK = PASS` for two synthetic fixtures. Inputs omit truth;
answers are separate; analysis uses a fresh temporary KB and blocked network; compare
occurs after analysis. **2/2 assertions** matched. This is not RCA accuracy.

## 10. Knowledge Classification

All eight requested classes have separate namespace files: AUTO_VERIFIED_MACHINE_PATTERN,
AUTO_VERIFIED_CONFIGURATION_PATTERN, STRONGLY_SUPPORTED_GUIDANCE,
HISTORICAL_GUIDANCE_ONLY, CONFLICT_RECORD, RCA_BLOCKED_LEARNING, DOMAIN_KNOWLEDGE and
INCOMPLETE_RETRIEVAL. Raw search text/assignee cannot alone qualify verified machine
truth. No automatic merge into trusted RCA was enabled; no human-validation claim.

## 11. Skill/MCP Status

AVAILABLE_NOT_ENABLED: local BugScout targeted search, crash parser, handbook guidance,
and native MCA route. HOLD_FOR_LATER: BugScout live debug and full UPI/CXL/PWR routes.
NOT_CONFIGURED: Co-Design HSDES, Intel Specs, GENI, Wiki, BIOS, Kernel, Redfish, Axon
MCPs and SharePoint KB. ACCESS_UNAVAILABLE: DAIV skills, SkillSearch and PSE skills.
UNSAFE_DISABLED: PythonSV. Registry snapshot: 11 capabilities, 4 locally available,
0 enabled. The native MCA source-path metadata points to `app/mca_decoder.py`, while
the decoder resides under `app/decoders/`; registry loads, but that metadata is
inaccurate and remains an audit finding. Inaccessible skills are not claimed integrated.

## 12. Security

HSDES writes, posting and automatic SSH remained off; force cannot bypass the write
gate. Credential-pattern scan covered 1,473 text artifacts and found zero candidate
filenames; no secret values were printed. Synthetic embedded-text redaction and
worker-environment scrub tests pass. P0 failures remain: HSDES Kerberos uses
`verify=False`, `SESSION_SECRET` accepts a development fallback, output/KB/checkpoint
ACL and retention are unqualified, and the worker is not an OS sandbox.

## 13. Feature Matrix

The A-I matrix contains **18 analyzer rows** across two synthetic fixtures and has
**0 canonical semantic mismatches** (mechanism, owner/reporting IP, bank, codes,
first-error, verdict, confidence/evidence state and contradiction fields). H/I toggle
analyzer flags; bulk and retrieval were separately probed, not run as one integrated
bulk pipeline. Matrix runtimes are recorded in `NEXUS_RC_A_I_MATRIX.csv`.

## 14. Enabled Features for Tomorrow

No new NEXUS capability is approved for real-HSD use. Retain
`NEXUS_LOG_EXTRACTOR_VERIFY_TLS=true`; this is not a workaround for HSDES
`verify=False`. Use the all-off values in `NEXUS_TOMORROW_CONFIG.md` only after P0
preconditions are closed and approval is granted.

## 15. Disabled Features for Tomorrow

All 15 `NEXUS_ENABLE_*` capability flags, PythonSV runtime authorization, LLM
presentation, SharePoint KB, HSDES writes, posting and automatic SSH remain false.
Do not invoke live debug, PythonSV, bulk learning or external integrations.

## 16. External Blockers

DAIV, SkillSearch and PSE access were unavailable; MCP endpoints/credentials are not
configured. Phoenix comparison is based on the provided presentation and local
BugScout source only; no Phoenix executable repository was available.

## 17. Exact Tomorrow Startup Configuration

See `NEXUS_TOMORROW_CONFIG.md` and `NEXUS_TOMORROW_FEATURE_FLAGS.md`. Live HSD use is
blocked pending Golden acceptance, HSDES certificate validation, mandatory session
secret enforcement, approved data isolation and an immutable clean release snapshot.
Writes, SSH and posting stay off.

## 18. Real-HSD Test Checklist Status

The per-HSD capture template is complete at `NEXUS_REAL_HSD_TEST_CHECKLIST.md`.
Execution status: HOLD_FOR_LATER; no live HSDES request was made.

## 19. Remaining P0 Gaps

Golden acceptance fails (first-error 2.4%, false attribution 41.7%). HSDES Kerberos
certificate verification is disabled; weak session-secret fallback is accepted;
report/KB/checkpoint isolation and retention are untested; no clean immutable release
commit exists; and the live HSD path has not been qualified.

## 20. Remaining P1 Gaps

Application-shutdown worker drain, rotating audit/retention, clean transitive lock and
install, backup/restore and rollback drills, full UI failure-state coverage, cache
hit/miss timing, bulk checkpoint overhead, per-case historical Golden delta and
external specialist/MCP availability remain unqualified.

## Archived Pre-Fix Snapshot

The following report body is retained as historical evidence only. Its failure details
were reproduced before the later fixes and are superseded by the current sections above.

Audit date: 2026-11-03. Qualification target: 2026-11-04.
Branch: nexus-tool-import. Commit: bd4842b2e45a329c2460b3d56d966d670954aee3.
Dirty working tree: 246 status entries observed during audit; commit alone does not
identify the implementation. No feature, decoder, RCA, owner or Golden-label edits
were made. Evidence and reports only. This report supersedes the earlier PASS report.

## 1. Final Verdict

READ_ONLY_RELEASE_CANDIDATE_FAIL

The legacy regression baseline is stable, but the complete integrated acceptance
criteria fail on reproduced worker, cache, bulk and qualification behavior.
No live HSD retrieval, bulk run, posting, SSH or external skill invocation was used.

## 2. Test Counts

pytest: 524 passed + 95 subtests in 15.00 s. unittest: 519 OK in 9.629 s;
the terminal wrapper reports exit 1 and ResourceWarnings for unclosed test files.
Those warnings/status are retained, not called a clean zero-exit run.
Focused existing regressions: 130 passed in 5.89 s. Audit probes are separate from
these counts and include failures; no feature tests were silently rewritten.

## 3. Golden Benchmark

Core 7/48; actual 42/48; actionable 28/48; normalized owner 21/28 = 75.0%;
strict owner 8/28 = 28.6%; no analyzer errors or benchmark timeouts.
Totals match the supplied baseline. Full-field pass 0/48; first-error accuracy
1/41 = 2.4%; false attribution 20/48 = 41.7%. Gate exits 1: FAIL, not waived.
Every current case prediction is in rc_20261103_benchmark.txt. No prior structured
case-prediction snapshot was available, so exact historical changed-case count is
UNVERIFIED; the prior blanket "zero changed cases" assertion is withdrawn.
release_metrics completed and retained its source-generated timestamp; machine UTC
reported 2026-11-02 while the session audit date is 2026-11-03.

## 4. False Confirmed RCA

0 in the 48-case Golden run. This does not imply owner or first-error accuracy passes.

## 5. Autonomous Routing

Eight offline routing inputs exercised large log, crashdump, MCA, POST/MRC,
UPI/coherency, CXL/PCIe, power/reset and insufficient evidence. No skill was named
by the user in those inputs. Existing disabled/unavailable/exception tests pass.
FAIL: handbook supported intents are never detected; MCA specialist is a no-op;
selected entries have no positive selection rationale; crash source_line is null;
search source_file is a placeholder. Retrieval operational states are not passed
from analyzer to router plan. Synchronous adapters lack a hard execution deadline.
Search is NEXUS in-memory search, not BugScout cached-index execution.

## 6. Process Isolation

Small worker completed in 315 ms. Existing GIL-timeout/parent-survival tests pass;
audit cleanup reported zero active children. FAIL: fast builtins.bytes(200000)
returned PROCESS_TIMEOUT after 2034 ms because the parent joins before draining
the result queue. Synthetic environment marker reached the child. Arbitrary
dotted functions are accepted: this is not a security sandbox. triage_logs and
router execution remain outside the bounded worker. Cancellation/shutdown cleanup
and actual checkpointed CPU-stall replay are not established by this audit.

## 7. Retrieval Resilience

Existing mock success, numeric Retry-After, transient classification, circuit
transition and enumeration tests pass. FAIL: expired cached content survives in
dedup (one backend call after expiry); two concurrent identical requests produce
two backend calls; embedded synthetic credential text remains in the cache.
Client cache records use partial=false even for cap-reached bytes and have no
source revision identity. Cached content may differ after key-based redaction.
The circuit/context is client-scoped, not a shared process-wide backend breaker.
HTTP-date Retry-After, cache-exception fallback and cancellation-safe HALF_OPEN
probe release are not fully validated. No live probe was run in this audit.

## 8. Bulk Learning

FAIL: run_bulk ignores query_ids; no EQL integration; completed IDs skip changed
content; backend-open error results are recorded as DONE/INCOMPLETE and batch
continues to COMPLETED. Checkpoint is after processing, not before each HSD;
no durable independent PASS1 evidence freeze exists. The bulk circuit does not
share client failures. The H/I analyzer matrix only toggles the bulk flag; separate
mocked bulk probes are not a full combined pipeline qualification.

## 9. Holdout Isolation

ANSWER_KEY_EXPOSURE_CHECK = PASS for two synthetic offline fixtures.
rc_offline_holdout_inputs.json excludes truth; answers are in a separate file.
The actual analyzer runs with an empty temporary KB and blocked network. Answers
are read for comparison only after execution. Two checks match: empty evidence
blocks confidence; MCA fixture resolves bank 6. This is 2/2 assertions, NOT a valid
estimate of RCA/owner accuracy and not a bulk-learned holdout mechanism.

## 10. Knowledge Classification

FAIL. Current seven labels do not implement the required eight-way taxonomy:

| Required class | Current behavior |
|----------------|------------------|
| AUTO_VERIFIED_MACHINE_PATTERN | Only broad AUTO_VERIFIED; raw hit can qualify |
| AUTO_VERIFIED_CONFIGURATION_PATTERN | No independent class |
| STRONGLY_SUPPORTED_GUIDANCE | PROVISIONAL_GUIDANCE exists but guidance list is never populated |
| HISTORICAL_GUIDANCE_ONLY | HISTORICAL_CLAIM uses ticket assignee as historical owner |
| CONFLICT_RECORD | CONFLICT uses substring disagreement, not independent causal evidence |
| RCA_BLOCKED_LEARNING | Broader RCA_BLOCKED label |
| DOMAIN_KNOWLEDGE | Present; arbitrary sources can trigger it |
| INCOMPLETE_RETRIEVAL | Broader INCOMPLETE label |

Existing files are separate and labeled not human-validated, but that does not make
qualification sound. A service-description search hit became AUTO_VERIFIED in the
audit. analyze() also performs a local KB upsert before bulk qualification.

## 11. Skill / MCP Status

| Capability | Status | Limitation |
|------------|--------|------------|
| NEXUS targeted search (not BugScout cached search) | AVAILABLE_NOT_ENABLED | Standalone query matching, not verified cause |
| BugScout cached log search | HOLD_FOR_LATER | Local path exists; not the router adapter |
| BugScout crash parser | AVAILABLE_NOT_ENABLED | Structural parse; incomplete locator support |
| BugScout handbook | AVAILABLE_NOT_ENABLED | Local source present; autonomous selection fails |
| BugScout live debug | HOLD_FOR_LATER | Local bridge present; no execution authorized or tested |
| Native MCA decoder | AVAILABLE | Legacy path; specialist adapter is not another decoder |
| Co-Design HSDES MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| Intel Specs MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| GENI MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| Wiki MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| BIOS MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| Kernel MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| Redfish MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| Axon MCP | NOT_CONFIGURED | Gateway URL/token pair absent |
| SharePoint KB | NOT_CONFIGURED | Feature currently false |
| PythonSV read-only | UNSAFE_DISABLED | Per-run authorization false; tooling unavailable |
| DAIV skills | ACCESS_UNAVAILABLE | Prior 404; not reacquired in this audit |
| SkillSearch candidates | ACCESS_UNAVAILABLE | Prior SSO wall; no catalog enumeration |
| PSE skills | ACCESS_UNAVAILABLE | Prior access report; not enumerated in this audit |

Agent-session MCP availability is not NEXUS application integration. No inaccessible
implementation is claimed integrated. Registry has 11 entries / 4 available paths.

## 12. Security

HSDES writes and automatic SSH are false. Posting force cannot bypass the disabled
gate in existing tests. No real HSD was posted or updated. Normal router dispatch
does not reference BugScout posting functions. PythonSV remains disabled.
935 output/report/cache text files were scanned with credential-literal patterns:
zero candidate filenames (rc_20261103_security_scan.json). No real secret values
are printed. FAIL: synthetic credential embedded in full_text is retained by cache;
worker inherits environment and is not privilege-restricted. No claim that a clean
pattern scan proves absence of all secrets. Scope excludes binary/oversized files.

## 13. Feature Matrix

NEXUS_RC_A_I_MATRIX.csv has 18 actual analyzer rows: A all OFF, B router, C search,
D crash, E handbook, F process, G retrieval, H bulk flag offline, I combined.
Compared owning/reporting IP, bank, MCACOD, MSCOD, first error, verdict, confidence
state/value, evidence state, contradiction and root-cause status: no differences
on the two inputs. Runtime, intents, selected capabilities, evidence, sources,
warnings, worker and partial states are retained. Empty fixture is EVIDENCE REQUIRED
with confidence_value=null; MCA is Punit / bank 6 / 0x0402 / 0x4A00, hypothesis 57.
Mechanism/full chronology and a full combined bulk/retrieval run are not established
by these two fixtures. Stable output does not approve unexecuted capability paths.

## 14. Enabled Features For Tomorrow

No new integration is approved for complete-system qualification. Retain TLS
verification, attachment bounds, native legacy decoding and server-side write deny.
Only a supervised, short, prechecked legacy replay/demo is recommended.

## 15. Disabled Features For Tomorrow

All NEXUS_ENABLE_* integrations, PythonSV runtime authorization, LLM presentation
flags, SharePoint publication, HSDES writes and automatic SSH. No posting invocation.
Do not present the controlled fallback as release approval.

## 16. External Blockers

Optional MCP gateways/tooling unconfigured. DAIV/SkillSearch/PSE not acquired.
Prior backend-throttle issue remains unqualified; no live calls tested its current
health. These do not excuse the reproduced local failures.

## 17. Exact Tomorrow Startup Configuration

See NEXUS_TOMORROW_CONFIG.md: explicit false values for every integration, separate
demo KB, unchanged 4 / 8 MB / 12 MB attachment caps, loopback-only server command.
Legacy CPU work remains unbounded: no large unknown input or live bulk sweep.

## 18. Real-HSD Test Checklist

NEXUS_REAL_HSD_TEST_CHECKLIST.md includes all requested capture fields and stop rules.
The package is ready for capture, but integrated real-HSD qualification is on HOLD.

## 19. Remaining P0 Gaps

For complete-system approval: sound knowledge qualification (search hits are not
verified truth); cache sanitization; credential-isolated allowlisted worker execution;
reliable result transport and complete CPU/cancellation bounds. Automatic trusted
promotion or external actions must remain disabled. No fixes made during this audit.

## 20. Remaining P1 Gaps

TTL/dedup and version/partial metadata correctness; concurrent dedup; shared circuit
and bulk throttle propagation; query/EQL discovery; changed-content resume; durable
pre-analysis checkpoint/PASS1 freeze; eight-class taxonomy; genuine handbook routing;
positive selection reasons and complete locators; UI version/safety/status display;
full-feature domain/holdout qualification; historical case-level comparison snapshot.

## Measured Offline Smoke

| Operation | Measured value | Scope |
|-----------|----------------|-------|
| Module import initialization | 355.404 ms | Warm audit process; not cold service startup |
| Health HTTP request | 14 ms | Browser loopback fetch |
| Normal MCA analysis | 128.585 ms | A baseline; temporary KB; network blocked |
| Large-log route | 145.415 ms | 10000 boot lines plus fatal line; route overhead included |
| Crashdump route | 13.364 ms | Synthetic text; route overhead included |
| Cache miss lookup | 0.007 ms | In-memory API; not network retrieval |
| Cache hit lookup | 0.004 ms | In-memory API; not network retrieval |
| Large-result worker timeout | 2034 ms | Configured 2 s; unexpected failure of fast result transport |
| Checkpoint write | 3.511 ms | One row in a temporary CSV |

Cold process startup timing was not instrumented. No invented performance target.
Raw evidence: rc_20261103_*.txt/json, NEXUS_RC_A_I_MATRIX.csv and audit-only
validate_rc_20261103.py. Implementation stays frozen pending a separately authorized
remediation phase; no fixes or new features were applied to obtain this verdict.
