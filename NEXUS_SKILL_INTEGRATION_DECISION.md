# NEXUS Skill Integration Decision (Two-Day Sprint)

Scope: select the smallest set of reusable capabilities that improve demonstrated NEXUS
gaps, integrate each behind a feature flag (default OFF), add provenance + failure
isolation, and preserve every existing safety and evidence control. Read-only only.

## Decision summary

| # | Capability | Source | Flag (default OFF) | Decision | Wired into analyze()? |
|---|-----------|--------|--------------------|----------|-----------------------|
| 1 | Targeted log search (line-locator) | NEXUS (new, pure stdlib) | `NEXUS_ENABLE_TARGETED_LOG_SEARCH` | INTEGRATE_NOW (scaffold + flag + tests) | No |
| 2 | External crash/MCA structural parser | local BugScout `crashdump_router` | `NEXUS_ENABLE_EXTERNAL_CRASH_PARSER` | ADAPT_PATTERN_ONLY (corroboration) | No |
| 3 | BIOS POST decoder | DAIV (external) | `NEXUS_ENABLE_BIOS_POST_DECODER` | ACCESS_UNAVAILABLE / HOLD | No |

Only **one** capability (targeted log search) is genuinely additive. The crash parser is
wrapped strictly as corroboration because NEXUS's own `mca_decoder` already decodes
MCACOD/MSCOD, which the BugScout `CrashBank` does not carry. The BIOS POST decoder is
held honestly: the external DAIV package is not reachable from this environment and NEXUS
already decodes POST codes internally.

## Design contract (`app/skill_adapters.py`)

- Uniform `SkillResult` (skill_name, skill_version, execution_status, evidence_records,
  derived_findings, provenance, partial, warnings, errors, duration_ms, evidence_class).
- Evidence classification: `DIRECT_MACHINE_EVIDENCE` / `DERIVED_FROM_MACHINE_EVIDENCE` /
  `DOMAIN_GUIDANCE` / `HISTORICAL_GUIDANCE` / `UNKNOWN`. Adapters **never** emit a numeric
  RCA confidence and **never** assign an owner.
- Fail-closed states: `NOT_CONFIGURED` (flag OFF), `ACCESS_UNAVAILABLE`, `TIMEOUT`,
  `FAILED`, `PARTIAL`, `NOT_APPLICABLE`, `UNSAFE_DISABLED`, `SUCCESS`.
- Secret scrubbing: any authorization/bearer/password/kerberos/api-key/PEM content is
  redacted from `_scrub()` before entering a result.
- No-match semantics: `NO_MATCH_IN_RETRIEVED_WINDOW` — never "no error exists".
- Bounded: ≤ 200,000 lines scanned, `max_hits` cap, truncation → `partial=True`.

## Why NOT wired into `analyze()` in this RC

Wiring adapter output into the live RCA decision would create a new evidence path that must
itself be re-qualified against the full golden-case suite under load. Within a two-day,
safety-first window the defensible choice is: ship the contract + flags + isolation + tests,
prove the existing path is byte-for-byte unchanged (flags OFF), and defer wiring to the
read-only qualification run. `grep` confirms `app/analyzer.py` contains zero references to
the adapters.

## Safety posture (unchanged)

`HSDES_WRITE_ENABLED=false`, `AUTOHSD_ALLOW_SSH_COLLECTION=false`, zero-evidence→N/A,
guidance isolated from confidence, posting hard-gated, False Confirmed RCA = 0. Adapter
source contains no write/SSH/subprocess/HSDES-write calls (asserted by test).
