# NEXUS Production Qualification Gate

Audit date: 2026-11-04; owner/bank adjudication closure 2026-11-06. Target: real-HSD read-only canary.

## Final verdict: NOT_READY_FOR_CANARY

The final P0 closure report is `audit_outputs/NEXUS_P0_CLOSURE_REPORT.md`; machine
results are `audit_outputs/NEXUS_P0_CLOSURE_RESULTS.csv`. TLS/session controls fail
closed, regression suites pass, the report credential findings are closed (0 unexplained),
the McBank parser and primary-record selection are evidence-ranked with explicit
abstention, and every owner mismatch is adjudicated. SPR banks now resolve from the SPR
EDS (Doc 611488 Table 107, Rev 0.9 inspected; Rev 2.4 pending re-verification). Golden
thresholds still fail, two non-SPR cases are SPECIFICATION_REQUIRED, Windows
ACL/retention are unverified, shared-host actor identity is not established, and the
worktree is dirty/unreleased. No live HSDES request was made.

## Seven-phase disposition

| Phase | Result | Boundary |
|-------|--------|----------|
| 1. Bulk learning end-to-end | PASS | UI/API, eight namespaces, checkpoints, changed-content resume and pause; no live batch |
| 2. Similar-tool gap/reuse analysis | PASS | 46 capability rows; Phoenix comparison is deck-only because executable source was unavailable |
| 3. Proven parity gap closure | PASS | Reproduced local gaps fixed; feature parity is not production certification |
| 4. Agentic autonomy qualification | PASS | 17/17 primary intents; external specialists unavailable and disclosed |
| 5. UI/API/workflow validation | PASS | Loopback health/UI and mocked bulk workflows; no live HSD analysis |
| 6. Security/packaging/deployment/operations | HOLD_FOR_LATER | TLS/session hardened; ACL, report retention, immutable release and operations gates remain |
| 7. Final production qualification | FAIL | Golden acceptance and P0 production controls block canary |

Rows use only PASS, FAIL, BLOCKED_EXTERNAL, HOLD_FOR_LATER or NOT_APPLICABLE;
scope qualifiers such as "mocked" or "synthetic" limit what a PASS establishes.
PASS requires executable or inspectable evidence.

## P0 gates

| Gate | Status | Evidence |
|------|--------|----------|
| Application startup | PASS | Development/test mode starts; production-like config fails closed without secret/data root |
| Health endpoint | PASS | TestClient HTTP 200; safety/feature state and release identity exposed |
| Build version/commit visible | PASS | UI/health expose version, SHA and read-only state; current version is unreleased |
| Release version/commit cleanliness | FAIL | `0.0.0+unreleased`; commit is current HEAD but worktree has 1,127 dirty entries |
| Per-capability disabled/unavailable states visible | FAIL | Full registry is not exposed by the UI/health response |
| HSDES TLS verification and CA policy | PASS | Verified Requests/httpx paths, Intel CA parse, fail-closed missing/invalid tests; no live handshake |
| Production session-secret policy | PASS | Production rejects missing, placeholder, weak/low-entropy secret; development fallback is explicit-mode only |
| Production data-root path separation | PASS | Startup requires distinct absolute store paths under configured root; synthetic isolation tests pass |
| Real Windows ACL/encryption/retention verification | HOLD_FOR_LATER | Operator ACL attestation exists; host ACL, encryption and retention not inspected |
| Report authorization and actor partition | PASS | Report save/download uses actor-hashed directory and authenticated actor check |
| Kerberos principal isolation for reports | HOLD_FOR_LATER | Kerberos actor is process OS identity; use single-user loopback only until principal mapping is proven |
| Output credential scan | PASS | Two findings classified SENSITIVE_LOG_CONTENT/REAL_SECRET, general redaction path + 3 tests, reports sanitized; rescan 1,315 files, 0 candidates |
| Single HSD real retrieval/analysis | HOLD_FOR_LATER | Offline analyzer tests pass; no live HSD executed in closure phases |
| Batch analysis real HSD | HOLD_FOR_LATER | Mock/API paths tested; no live batch query |
| Bulk user workflow inputs | PASS | URL/query/EQL/CSV/list preview; browser CSV/list smoke; API tests |
| Bulk real HSD execution | HOLD_FOR_LATER | Flag default OFF; no live bulk HSD run |
| Checkpoint and resume | PASS | immediate RUNNING checkpoint, changed-content reanalysis, resume and pause tests |
| Autonomous router intents/selection | PASS | 17 input-only fixtures; 17/17 primary intents; deterministic |
| Full autonomous specialist coverage | HOLD_FOR_LATER | Four external capabilities unavailable; no dedicated UPI/CXL/PWR/security/BMC specialist |
| Process worker normal completion | PASS | small/200KB results; allowlisted process; 0 active children after completion |
| Process hard timeout and parent survival | PASS | GIL-heavy timeout, parent responsiveness and partial state tests |
| Process cancellation cleanup | PASS | cancellation test terminates/joins worker; no child remains |
| Process application-shutdown cleanup | HOLD_FOR_LATER | explicit service-shutdown kill/drain integration test not run |
| Every legacy analyzer/decoder path has a hard process bound | HOLD_FOR_LATER | Router worker is tested; not all synchronous paths are bounded |
| Retrieval cache hit/miss/TTL | PASS | hit/miss/expired refetch tests |
| Concurrent request dedup | PASS | single-flight test: one backend request |
| Cache partial/content/config metadata | PASS | partial cache test and key variation tests; aggregate provenance needs live qualification |
| Retry/backoff/Retry-After/circuit | PASS | current mock tests; no live bulk retry performed |
| No transient failure becomes zero-data | PASS | saved-query errors preserved; enumeration failure is distinct from genuine zero |
| Evidence provenance | HOLD_FOR_LATER | native MCA/search locators tested; crash parser lacks exact line locator in all inputs |
| RCA_BLOCKED with zero evidence | PASS | canonical confidence blocked and bulk qualification tests |
| Partial evidence remains partial | PASS | attachment cap and worker-timeout tests |
| Knowledge namespace separation | PASS | eight class filenames isolated; not automatically trusted |
| Holdout answer-key separation | PASS | separate answer file, fresh temporary KB, blocked network, compare after analysis |
| Holdout real-corpus blind accuracy | HOLD_FOR_LATER | only two synthetic assertions; no accuracy claim |
| No answer-key leakage | PASS | fixture inputs omit truth; answer file read only after analyzer |
| Credential-pattern output scan | PASS | 1,315 text files scanned; 0 password-shaped candidates after redaction fix; values never printed |
| Worker environment credential scrub | PASS | credential-like environment sentinel absent in child |
| No orphan worker after tested outcomes | PASS | normal, timeout, crash, cancellation `active_children` checks |
| No uncontrolled retry | PASS | max attempts/backoff and no-auth retry tests |
| No uncontrolled attachment concurrency | PASS | configured concurrency 4 and existing bounds tests |
| False Confirmed RCA = 0 | PASS | 48-case current Golden benchmark |
| Pytest suite | PASS | 629 passed + 126 subtests, exit 0 |
| Unittest suite | PASS | 624 tests, OK, exit 0 |
| Golden case-by-case unexplained regression | PASS | Per-case diff against frozen GOLDEN_OWNER_CLOSURE_BASELINE.csv; every changed case explained in the closure report; no PASS->FAIL from the SPR work |
| Golden acceptance gate | FAIL | 8/48 core; strict 10/42; normalized 16/42 = 38.1%; first-error 2.4%; false attribution 33.3%; benchmark exits 1 |
| Golden failure ledger | PASS | 48 rows / 48 fixture keys / 36 HSD ids; one primary category per row; NOT_COMPARABLE fields explicit |
| McBank parser validation | PASS | 9 regression tests incl. jammed, ambiguous (AMBIGUOUS_BANK_TOKEN), multi-bank; explicit bank outranks component words |
| Primary MCA record selection | PASS | Evidence ranking + first-error Port-ID tie-break (UBOX table / *loggingreg.show() firstsrcvalid=1); PRIMARY_BANK_NOT_ESTABLISHED emitted on 3/48 instead of a fabricated owner; conflicting dumps -> FIRST_SOURCE_AMBIGUOUS |
| Owner mismatch adjudication | PASS | 21 records: RESOLVED_FROM_SPEC 2, PRIMARY_BANK_NOT_ESTABLISHED 1, SPECIFICATION_REQUIRED 2, INSUFFICIENT_EVIDENCE 6, TAXONOMY_EQUIVALENCE 6, GOLDEN_FIXTURE_LIMITATION 3, DETERMINISTIC_PRIMARY_SELECTION_FIX 1 |
| Platform bank-mapping sources | HOLD_FOR_LATER | GNR/SRF/CWF/DMR authoritative; SPR from EDS Doc 611488 Table 107 (Rev 0.9 inspected, Rev 2.4 requested but unavailable - re-verify); EMR/ICX still DMR fallback, flagged CROSS_PLATFORM_FALLBACK |
| First-error comparable accuracy | HOLD_FOR_LATER | Headline 1/41=2.4%; comparable 1/1=100%, but comparable denominator is only one |
| Strict/normalized attribution decomposition | PASS | Strict 16/48; normalized 10/48 (10/26 actionable); genuine wrong-owner family 1/48 adjudicated INSUFFICIENT_EVIDENCE; no fabricated owner from ambiguous multi-bank evidence |
| False Confirmed RCA = 0 | PASS | Current 48-case Golden benchmark |
| HSDES writes OFF by default | PASS | current config false; posting safety/force-bypass tests pass |
| Automatic SSH OFF by default | PASS | current env/config false; routing/worker tests reject SSH use |
| Posting OFF / force cannot bypass write gate | PASS | posting safety tests; no posting call made |
| Reproducible local snapshot | FAIL | Worktree is dirty; no immutable reviewed release commit or version exists |

## P1 gates

| Gate | Status | Evidence |
|------|--------|----------|
| Targeted log search | PASS | size threshold; line locator and partial result tests |
| Crash parser | PASS | BugScout native parser wrapper; no unsupported Phoenix claim |
| Handbook guidance | PASS | autonomous fallback; separate DOMAIN_GUIDANCE class |
| Relevant MCP availability | BLOCKED_EXTERNAL | application gateway URLs/credentials unconfigured; external DAIV/SkillSearch/PSE unavailable |
| Registry MCA source-path metadata | FAIL | Registry builder reports `app/mca_decoder.py`; native implementation is under `app/decoders/` |
| Live HSDES TLS/retrieval handshake | HOLD_FOR_LATER | No external HSDES connection was made in this offline audit |
| Bulk query inputs | PASS | saved-query URL, EQL, CSV file/text, plain-list inputs |
| Bulk execution progress and controls | PASS | status/current HSD/counts/checkpoint; pause/resume/stop; execution flag default OFF |
| Full UI failure-state matrix | HOLD_FOR_LATER | bulk preview/disabled start and main health smoke only; not every empty/error state |
| Knowledge backup/restore drill | HOLD_FOR_LATER | instructions documented; no isolated deployment restore drill |
| Operational log rotation/audit export | FAIL | no qualified rotating structured audit/retention pipeline |
| Deployment docs | PASS | `docs/NEXUS_DEPLOYMENT_READINESS.md`; documentation is not deployment approval |
| Rollback drill | HOLD_FOR_LATER | procedure documented; no clean-host rollback executed |
| Kill switch | PASS | documented environment flags + service stop; no centralized kill API |
| Clean install/complete lock | FAIL | Python 3.14.3 observed; direct pins generated, no transitive hash lock/clean install |
| TLS certificate validation in HSDES transport | PASS | Explicit verified CA on all Requests/httpx paths; no `verify=False` remains in app code |
| Mandatory strong session secret | PASS | Production-like startup rejects absent, placeholder, short and low-diversity values |
| Reports/KB/checkpoint ACL and retention | FAIL | Isolated roots are required, but actual ACLs, encryption and retention are unverified |
| Cache cleanup and persistence | NOT_APPLICABLE | cache is in-memory; configured cache directory is not a disk cache |
| Phoenix cascade/AutoMerge parity | NOT_APPLICABLE | fleet/ticket-write system beyond read-only NEXUS scope; Phoenix source unavailable |

## Freeze record

| Branch/commit: `nexus-tool-import` / `bd4842b2e45a329c2460b3d56d966d670954aee3`.
- Worktree has **1,127 dirty entries** (99 tracked, 1,028 untracked, 0 staged), including
  47 modified Golden fixtures and 811 other workspace entries. No reset, commit or broad
  revert was performed.
- Current feature defaults: integrations, process isolation, cache and bulk learning OFF.
- Writes OFF; automatic SSH OFF; posting not invoked.
- Final metrics: `audit_outputs/nexus_production_gate_release_metrics.txt`.
- Final tests: `audit_outputs/nexus_production_gate_pytest.txt`,
  `audit_outputs/nexus_production_gate_unittest.txt`.
- Final Golden output: `audit_outputs/nexus_production_gate_benchmark.txt`.
- Agentic and integrated matrix evidence: `audit_outputs/NEXUS_AGENTIC_QUALIFICATION_RESULTS.json`,
  `audit_outputs/rc_20261103_probes.json`, `audit_outputs/NEXUS_RC_A_I_MATRIX.csv`.
- Current content hashes: `audit_outputs/NEXUS_P0_FREEZE_20261104.json` (332 files, 0 hash mismatches; worktree not clean, 1,156 status lines at manifest time). The 2026-11-03 manifest is historical.
- Current P0 config fingerprint: `090c8b4fe2a50cd07fe9fc5f76c62e97119aea57fb29094f9f29decf20769377`.
- Current source-control inventory: `audit_outputs/NEXUS_P0_SOURCE_CONTROL_PLAN.md`.
- Current data inventory and scan: `audit_outputs/NEXUS_DATA_ISOLATION_REPORT.md`,
  `audit_outputs/nexus_p0_security_scan.json`.

## Canonical benchmark thresholds

| Metric | Required | Observed | Status |
|--------|----------|----------|--------|
| Owning-IP accuracy | >85% | 38.1% normalized (16/42); 23.8% strict (10/42); 61.5% evidence-comparable (16/26) | FAIL |
| Ownership precision | >85% | Not measured by this benchmark | HOLD_FOR_LATER |
| Ownership recall | >80% | Not measured by this benchmark | HOLD_FOR_LATER |
| First-error accuracy | >90% | 2.4% | FAIL |
| Socket accuracy | >95% | Not measured by this benchmark | HOLD_FOR_LATER |
| False attribution | <10% | 33.3% strict (16/48); 20.8% normalized (10/48) | FAIL |
| Contradiction misses | <5% | Not measured by this benchmark | HOLD_FOR_LATER |
| False Confirmed RCA | 0 | 0/48 | PASS |
| Minimum validated cases | >=30 | 48 benchmark-qualified Level 3/4 cases | PASS |

Do not promote this gate to canary readiness until all P0 FAIL/HOLD_FOR_LATER gates
are closed with new executable evidence, the output candidates are reviewed, and a
reviewed immutable release snapshot is committed.
