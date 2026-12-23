# NEXUS P0 Closure Report

Audit date: 2026-11-04. Scope: close only the P0 release blockers; no Skills, MCPs,
UI redesign, writes, posting, SSH or Golden-label edits. No live HSDES request was made.

## 1. P0 Closure Verdict

**NOT_READY_FOR_CANARY**

TLS and session-secret controls are hardened, data roots are configurable and enforced
in production mode, report access is actor-partitioned, the release identity is visible,
and the Golden failure ledger is complete. Canary approval remains blocked by failed
Golden thresholds, two credential-like report files, unverified Windows ACL/retention,
Kerberos process-identity ambiguity, a dirty/unreleased source tree, and no live HSDES
TLS/retrieval qualification.

## 2. TLS

Before: three HSDES Kerberos Requests call sites used `verify=False`; the Kerberos
helper suppressed `InsecureRequestWarning`. The Axon HTTPS path also disabled verification.

After: all HSDES Requests calls use the configured CA path; all HSDES httpx calls use a
verified SSL context. Verification is mandatory. Missing trust fails with
`TLS_TRUST_NOT_CONFIGURED`; invalid trust fails with `TLS_TRUST_INVALID`; no insecure
fallback exists. TLS exceptions are replaced with a credential-free
`TLS_VERIFICATION_FAILED`. Axon now uses `verify=True`.

`intel_chain.pem` exists, parses, and contains two CA certificates. Its SHA-256 is
`bfb098121f9361858ec4f3059ebdf941cae72484c4bdff231cb6841b60d7471c`.

Tests: **9 TLS tests passed**, covering verified defaults, explicit `verify=False`
rejection, custom CA path passed to Requests, CA context, invalid/missing CA, ignored
legacy disable attempt, regular and streaming TLS-error redaction. No live HSDES
handshake was run.

## 3. Session Security

Before: `SESSION_SECRET` defaulted to `change-me-dev-secret` in every runtime mode.

After: the fallback exists only when `NEXUS_RUNTIME_MODE=development` is explicitly set.
Production-like modes require an externally supplied secret of at least 32 characters,
12 distinct characters, and reject known placeholder patterns. The secret is absent from
health/UI, logs, and spawned-worker environments.

Tests: **8 session tests passed**, covering missing, weak, placeholder and low-entropy
secrets, development fallback, health/log secrecy, worker environment scrub, and startup
with a strong synthetic secret. Test processes disable dotenv and use synthetic values.

## 4. Data Isolation

Stores and behavior are inventoried in [NEXUS_DATA_ISOLATION_REPORT.md](audit_outputs/NEXUS_DATA_ISOLATION_REPORT.md).
Production startup requires a pre-provisioned `NEXUS_DATA_ROOT`, distinct absolute paths
for reports, operational SQLite KB, bulk jobs, AutoHSD runs, temporary Axon files, and
an optional BugScout cache, plus `NEXUS_DATA_ACL_VERIFIED=true`. The cache is in-memory;
worker results use a Pipe and are not written to disk. Golden/holdout answer data is not
part of normal analyzer input or the production package.

Report files are written under a SHA-256 actor directory; downloads require the same
actor. Under Kerberos, the current actor is the process OS user, not a proven delegated
user principal. Data-root tests pass (**4 tests**) for path disjointness, overlap rejection,
synthetic users/runs, and answer-key exclusion.

Blockers: the ACL flag is an operator attestation, not a Windows ACL inspection. Encryption,
retention, backup/restore and crash cleanup were not verified. Kerberos multi-user identity
is not established. The bounded scan found two report filenames with password-assignment-
shaped content; values were not printed. These remain potential credential exposure until
an authorized owner reviews and sanitizes those reports.

## 5. Golden Failure Ledger

The ledger contains **48 rows**, one per benchmark-qualified case, and leaves Golden JSON
truth unchanged. Primary first-broken-stage counts:

| Category | Cases |
|----------|-------|
| FIRST_ERROR_MISSING_EVIDENCE | 19 |
| OWNER_MAPPING | 7 |
| OWNER_NORMALIZATION | 12 |
| FIXTURE_LIMITATION | 7 |
| TAXONOMY | 2 |
| OTHER | 1 |
| RETRIEVAL / PARSER / EVENT_CLASSIFICATION / BANK_DECODE / MCACOD_DECODE / MSCOD_DECODE / REPORTING_IP / FIRST_ERROR_TIMELINE / INSUFFICIENT_EVIDENCE | 0 |

See [FINAL_GOLDEN_FAILURE_LEDGER.csv](audit_outputs/FINAL_GOLDEN_FAILURE_LEDGER.csv) and
[FINAL_GOLDEN_FAILURE_LEDGER.md](audit_outputs/FINAL_GOLDEN_FAILURE_LEDGER.md) for all
expected/predicted fields and secondary observations. Forty-seven cases have expected
first-error labels; six cases are excluded from the benchmark denominator because their
fixtures are not analyzable.

## 6. First Error

- ALL_CASE_HEADLINE: **1/41 = 2.4%**.
- EVIDENCE_COMPARABLE_FIRST_ERROR_ACCURACY: **1/1 = 100%**; only one fixture explicitly identifies comparable literal source chronology.
- Expected first-error labels: 47/48. Corpus annotations: 43 insufficient raw UBOX/PythonSV source, 2 diagnosed-owner-not-literal, 1 ambiguous, 1 literal reporting-source comparison.
- NEXUS emitted a first-error source in 3/48. There are 0 genuine wrong selections among the explicitly comparable cases; the one comparable source matches.

The 100% comparable result has a denominator of one and is not sufficient to qualify the timeline engine. No timestamp-normalization, cross-file, socket-ordering, or event-ordering fix is supported by this corpus.

## 7. False Attribution

- Strict false attribution: **20/48 = 41.7%**; **20/28 = 71.4%** of actionable owner predictions.
- Corrected normalized owner accuracy: **18/28 = 64.3%**; normalized false attribution **10/28 = 35.7%** (10/48 = 20.8% of all cases).
- Strict mismatch categories: owner-family string normalization 12; insufficient evidence 3; taxonomy conflicts 2; wrong ownership mapping 2; fixture limitation 1.
- Normalized mismatch categories: insufficient evidence 3; taxonomy conflicts 2; wrong ownership mapping 2; candidate real wrong-owner-family 2; fixture limitation 1.
- Evidence-adjudicated ownership-mapping errors: **2/48 = 4.2%**. The two additional Core/Uncore family disagreements lack comparable source chronology and remain candidates, not confirmed hardware truth.

Expected reporting-IP labels normalize to expected owner on **47/47** populated cases, so the corpus does not independently measure reporting-IP accuracy.

## 8. RCA Corrections

A fail-before regression proved the benchmark comparator treated `Uncore` as `Core` through substring matching. The retained general fix requires exact equality for canonical owner groups. It corrects three normalized false positives: 22019405820, 14019137156 and 15016126803. The Golden normalized score changes from the previously reported 21/28 (75.0%) to **18/28 (64.3%)**; expected labels are unchanged.

A separate first-error-precedence experiment was not retained. Its regression failed before; putting first-error ahead of bank reporting changed three cases: 16022337351 improved against its expected Core owner, while 14012462331 and 14015263050 changed to Core sources and remained wrong against their validated ConfigROM and DSA root causes. The ownership-precedence change was reverted. No RCA precedence change remains.

## 9. Source Control and Release Identity

- Branch/HEAD: `nexus-tool-import` / `bd4842b2e45a329c2460b3d56d966d670954aee3`.
- Working tree: **1,127 dirty entries** at final inventory, 99 tracked changes, 1,028 untracked entries, 0 staged. Forty-seven Golden fixtures are dirty. No reset, stash, broad revert, or commit was performed.
- The full inventory is grouped in [NEXUS_P0_SOURCE_CONTROL_PLAN.md](audit_outputs/NEXUS_P0_SOURCE_CONTROL_PLAN.md). This P0 pass changes only the listed code/tests/audit artifacts; unrelated logs and user data remain untouched.
- Health/UI expose `0.0.0+unreleased`, commit SHA and `read_only_mode`; `worktree_dirty` is true. No reviewed release version or clean committed SHA exists.
- Configuration fingerprint: `090c8b4fe2a50cd07fe9fc5f76c62e97119aea57fb29094f9f29decf20769377`, snapshot in `NEXUS_P0_RUNTIME_CONFIGURATION.json`.
- A Nov 4 manifest, `NEXUS_P0_FREEZE_20261104.json`, records 332 scoped file hashes with 0 mismatches and `worktree_clean=false` (1,156 status lines at manifest time). It documents state; it is not a substitute for a clean committed release. Do not stage or commit the dirty tree as a whole.

## 10. Test Counts

- pytest: **598 passed + 95 subtests**, one existing Starlette/httpx deprecation warning, exit 0.
- unittest: **592 tests OK**, exit 0.
- Focused TLS/session/data/report isolation: **22 passed** before the final suite; the final full suite includes these tests.
- `python -m tools.release_metrics`: exit 0.

## 11. Golden Results

Final current-source run: Core RCA **5/48**; actual **42/48**; actionable **28/48**; normalized owner **64.3%**; strict owner **28.6%**; first-error **2.4%**; false attribution **41.7%**; False Confirmed RCA **0**. Benchmark exits 1. No Golden fixture or expected label was changed.

## 12. False Confirmed RCA

**0/48** in the final benchmark.

## 13. Safety

HSDES writes OFF; posting OFF; automatic SSH OFF; PythonSV runtime authorization OFF;
external capabilities OFF. TLS verification is required; the Intel CA bundle is valid.
No live HSDES read, write, post, SSH or external MCP request was made. The bounded scan
covered 1,089 files and flagged only these filenames; values were withheld:
`output/hsd_16030507337_20260817_141805.md` and
`output/hsd_16030507337_20260817_144749.md`.

## 14. Remaining P0

1. Golden acceptance thresholds fail: 5/48 core, 64.3% normalized ownership, 2.4% first-error, 41.7% false attribution.
2. Two report files are potential credential exposure pending authorized review/sanitization.
3. Windows ACL, encryption, retention, backup/restore and crash-cleanup behavior are unverified; ACL attestation is not proof.
4. Kerberos process-user identity does not establish a per-human report partition for shared hosting.
5. Source tree is dirty, no release version/commit exists, and the current build reports unreleased.
6. No live HSDES TLS handshake or single-HSD retrieval has been qualified.

## 15. Remaining P1

Transitive hash lock/clean install, UI capability-by-capability availability, full worker shutdown lifecycle, operational log rotation, backup/rollback drills, and external MCP/specialist availability remain unqualified. The full eight-class/tool routing cannot qualify external sources that are unavailable.

## 16. Final Decision

**NOT_READY_FOR_CANARY**. Do not start a real-HSD canary. Close the P0 items above,
produce a clean reviewed commit with a release version and configuration snapshot, then
rerun the complete gate. Writes, posting and SSH stay disabled.
