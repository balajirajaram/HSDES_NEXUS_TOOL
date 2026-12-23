# NEXUS Final Validation Checklist (Read-Only Release Candidate — 2026-10-27)

Legend: PASS / FAIL / BLOCKED_EXTERNAL / HOLD_FOR_LATER / NOT_APPLICABLE
PASS requires executable or inspectable evidence (see NEXUS_FINAL_VALIDATION_RESULTS.csv).

## Core metrics (unchanged vs baseline)
- pytest: **524 passed + 95 subtests** — PASS
- unittest: **519 OK** — PASS
- Golden benchmark: Core 7/48, actual 42/48, actionable 28/48, normalized 75.0% (21/28),
  strict 28.6%, **0 changed golden cases** — PASS
- **False Confirmed RCA = 0** — PASS

## Subsystem status
| Area | Status |
|------|--------|
| Startup / health / registry load | PASS |
| Legacy parity (features OFF) | PASS |
| Autonomous router | PASS |
| Process isolation | PASS |
| Retrieval resilience (+ live probe) | PASS |
| Bulk learning (offline) | PASS |
| Knowledge classification + namespace separation | PASS |
| Validation holdout | HOLD_FOR_LATER (no live sweep; ANSWER_KEY_EXPOSURE_CHECK NOT_APPLICABLE) |
| Evidence / RCA safety | PASS |
| Domain decoder regression (incl. Uncore→Core fix) | PASS |
| Skill/MCP registry honesty | PASS |
| Write / SSH governance | PASS |
| Security (no secrets) | PASS |
| Feature matrix A–I | PASS |

## External blockers
- DAIV / SkillSearch / PSE skills — BLOCKED_EXTERNAL (inaccessible from this environment).
- Live bulk sweep + blind holdout accuracy — HOLD_FOR_LATER (D3 backend throttling).
- PythonSV read-only live collection — HOLD_FOR_LATER (tooling + runtime auth absent).
