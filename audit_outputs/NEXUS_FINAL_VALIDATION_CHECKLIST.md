# NEXUS Final Validation Checklist

Historical checklist snapshot, 2026-11-03. Superseded by the Nov 4 P0 closure:
`NEXUS_P0_CLOSURE_REPORT.md` and `NEXUS_PRODUCTION_GATE.md`.
Current verdict: **NOT_READY_FOR_CANARY**.
Statuses are restricted to PASS, FAIL, BLOCKED_EXTERNAL, HOLD_FOR_LATER and
NOT_APPLICABLE. Evidence is scoped to the mode stated; offline/mock PASS is not live
HSDES qualification. See `NEXUS_PRODUCTION_GATE.md` and `NEXUS_READ_ONLY_RELEASE_REPORT.md`.

| Requirement | Status | Evidence / limitation |
|-------------|--------|-----------------------|
| Application starts without startup exception | PASS | Uvicorn startup complete on loopback; clean shutdown |
| Health endpoint and primary UI load | PASS | HTTP 200; browser static assets and health call passed |
| Build version/commit visible in UI or health | FAIL | No version/commit field in UI or `/api/health`; record externally |
| Read-only and main feature badges visible | PASS | UI shows write/post/SSH/router/worker/cache/bulk flags |
| Per-capability disabled/unavailable states visible in UI | FAIL | Registry data exists, but health/UI do not expose the per-capability inventory |
| Capability registry loads | PASS | Fresh runtime export: 11 total, 4 available, 0 enabled |
| Registry MCA source-path metadata is accurate | FAIL | Registry builder points to `app/mca_decoder.py`; decoder resides under `app/decoders/` |
| All boolean NEXUS flags inventoried | PASS | 17 rows with default, validation scope, dependency and tomorrow decision |
| All-new-capabilities-OFF semantic parity | PASS | 18 A-I analyzer rows; 0 canonical mismatches across two offline fixtures |
| Historical per-case Golden prediction delta | HOLD_FOR_LATER | Aggregate unchanged; no prior structured prediction snapshot for case-by-case diff |
| Autonomous intent detection | PASS | 17/17 primary intents on input-only fixtures; deterministic |
| Autonomous selection reasons and no manual tool naming | PASS | Reasons recorded; fixtures did not specify expected tools to router |
| Disabled/unavailable capability skip and fallback | PASS | Unavailable specialists skipped; parser failure isolated; later evidence retained |
| Router contradiction-engine execution | HOLD_FOR_LATER | Contradiction intent detected, but router itself has no contradiction engine |
| Guidance separated from RCA evidence | PASS | Guidance class remains separate; zero guidance merged as machine RCA evidence |
| Worker normal and large-result transport | PASS | Small and 200 KB results completed in final probe; cleanup zero children |
| GIL-heavy timeout, parent survival and partial state | PASS | Focused process-isolation tests pass |
| Worker cancellation cleanup | PASS | Cancel terminates/joins the child in focused tests |
| Every legacy analyzer/decoder path has a hard process bound | HOLD_FOR_LATER | Router worker path tested; not all synchronous operations have a hard bound |
| Worker application-shutdown drain | HOLD_FOR_LATER | Service lifespan shutdown integration is not fully proven |
| Retrieval cache TTL and concurrent dedup | PASS | Expired entry refetched; concurrent identical calls made one backend request |
| Credential redaction and partial-cache behavior | PASS | Synthetic embedded credential removed; PARTIAL state preserved |
| 429/503/retry/circuit and enumeration distinction | PASS | Mocked resilience tests pass; no live HSDES backend used |
| HTTP-date Retry-After behavior | HOLD_FOR_LATER | No final evidence for HTTP-date variant |
| Bulk saved query/EQL/CSV/ID list and preview | PASS | Mock/API tests; no query sent to HSDES |
| Bulk checkpoint/resume and changed-content reanalysis | PASS | Checkpoint before analysis; changed revision reanalyzed |
| Bulk throttle pause and timeout partial checkpoint | PASS | Mock probes checkpoint and pause; timeout remains incomplete/partial |
| Eight machine knowledge classes and namespace isolation | PASS | Eight classes stored separately; classifications not human-validated |
| Holdout answer-key separation | PASS | `ANSWER_KEY_EXPOSURE_CHECK=PASS`; separate answer file, fresh KB, blocked network |
| Holdout accuracy | NOT_APPLICABLE | Two synthetic assertions only; no RCA accuracy estimate |
| Zero-evidence RCA block and absent confidence | PASS | Empty fixture is EVIDENCE REQUIRED with confidence state BLOCKED/value null |
| Historical/guidance/cache/operational state as RCA evidence | PASS | Isolation tests and eligibility gate; no automatic trusted-KB promotion |
| Owner and first-error accuracy thresholds | FAIL | Normalized owner 75.0%; false attribution 41.7%; first-error 2.4% |
| False Confirmed RCA | PASS | 0/48 in current Golden run |
| MCA/MCE/bank/codes/Punit/Core/Uncore/memory/TOR/UPI/kernel/systemd regressions | PASS | Full pytest/unittest suites; Uncore substring regression covered |
| Dedicated CXL/power/security/manageability specialists | BLOCKED_EXTERNAL | Intent/guidance only; required specialist sources unavailable |
| Registry MCP configured states | PASS | All eight app MCP gateway configured values false in snapshot |
| DAIV/SkillSearch/PSE external acquisition | BLOCKED_EXTERNAL | Prior 404/SSO access results; not claimed integrated |
| Writes, posting, SSH and PythonSV auto-execution disabled | PASS | Config false; write/force and deny-path tests pass |
| Worker has no write/SSH target through allowlist | PASS | Allowlisted callable set excludes these routes; not an OS sandbox |
| Credential-pattern output scan | PASS | 1,473 text artifacts scanned; zero candidate filenames; limited pattern coverage |
| HSDES Kerberos TLS certificate verification | FAIL | `app/hsdes_client.py` uses `verify=False` |
| Mandatory non-default session secret | FAIL | App accepts `change-me-dev-secret` fallback |
| Reports/KB/checkpoint ACL and retention | FAIL | Repository-relative output; deployment ACL/retention not tested |
| Offline timings measured without invented targets | PASS | Exact captured values and unmeasured categories in release report |
| Full integrated A-I matrix including real bulk | HOLD_FOR_LATER | Analyzer matrix is two fixtures; bulk/retrieval probes are separate |
| pytest suite | PASS | 572 passed + 95 subtests, exit 0 |
| unittest suite | PASS | 567 tests, OK, exit 0 |
| Golden benchmark acceptance | FAIL | Exit 1; 7/48 core; first-error 2.4%; false attribution 41.7% |
| Release metrics generation | PASS | `tools.release_metrics` exit 0 |
| Tomorrow configuration and per-HSD capture template | PASS | All capabilities off; safety controls and stop conditions documented |
| Immutable clean implementation release | HOLD_FOR_LATER | Hash manifest verifies 364 files; worktree dirty; no clean release commit |

No live HSDES request, write, post, SSH collection or external MCP call was made.
