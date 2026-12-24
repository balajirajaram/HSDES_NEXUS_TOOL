# Two-Day Validation Results

## Regression (flags OFF — existing path unchanged)

| Suite | Result | Baseline | Delta |
|-------|--------|----------|-------|
| pytest `tests/` | 432 passed + 95 subtests | 418 + 95 | +14 (new adapter tests only) |
| unittest discover | 427 OK | 413 OK | +14 (new adapter tests only) |
| RCA benchmark (core, --no-attachments) | per-case verdicts identical; False Confirmed RCA = 0; 0 analyzer errors; 0 timeouts; 0 overconfident | identical | 0 (RCA path untouched) |

The only test-count delta equals the 14 newly added adapter tests. No pre-existing test
changed outcome. `app/analyzer.py` has zero references to the adapters (grep-verified), so
the benchmark numbers are unchanged by construction.

## New-capability tests (fail-before / pass-after)

`tests/test_skill_adapters.py` — 14 tests, all passing. Before this sprint the module did
not exist (import error = fail-before). Coverage:

- Flag defaults OFF; disabled adapters return `NOT_CONFIGURED`.
- Status report exposes no credentials/token/cookie.
- Targeted search: matches carry integer `source_line`; no-match → `NO_MATCH_IN_RETRIEVED_WINDOW`;
  bounded + `partial` on truncation; secret value scrubbed from output; bad regex → `FAILED`.
- Crash parser: extracts bank/status with parser provenance; malformed/empty input does not
  crash (PARTIAL/FAILED); never infers owner or numeric confidence.
- BIOS POST: honestly `ACCESS_UNAVAILABLE` when enabled.
- Adapter source contains no `add_comment/_put_json/_post_json/subprocess/paramiko/ssh/HSDES_WRITE`.
- No adapter result carries a numeric confidence field.

## Flag-ON smoke test

With all three flags `true`: `app.config` reloads flags True/True/True, `app.analyzer`
imports cleanly, and `adapter_status()` reports targeted_log_search available,
external_crash_parser available (local BugScout present), bios_post_decoder unavailable
(DAIV:ACCESS_UNAVAILABLE). No crash, no write, no SSH.

## Safety invariants re-verified

- `HSDES_WRITE_ENABLED=false`, `AUTOHSD_ALLOW_SSH_COLLECTION=false`.
- Zero-evidence → N/A confidence preserved.
- Guidance (DOMAIN/HISTORICAL) cannot raise RCA confidence — adapters carry no confidence.
- Posting still hard-gated (actor+reason+evidence+audit).
- False Confirmed RCA = 0.
- Partial attachments still marked `[PARTIAL_ATTACHMENT]`; no fabricated completeness.

## Case comparison

See `skill_integration_case_comparison.csv`. For cases 14028673943 / 14028674006 /
14028674018 / 14028674027: with adapters OFF and unwired, trust tiers are unchanged
(B/B/B/E) and no new owner-grade evidence is created. Honest net change: **none** — this RC
ships the integration scaffold, not a re-tiering.
