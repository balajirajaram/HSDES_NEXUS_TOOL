# NEXUS Release-Candidate Checklist (Read-Only Qualification)

Verdict legend: PASS / FAIL / BLOCKED_EXTERNAL / HOLD_FOR_LATER / NOT_APPLICABLE

## A. Safety invariants
| Check | Status |
|-------|--------|
| HSDES_WRITE_ENABLED = false | PASS |
| AUTOHSD_ALLOW_SSH_COLLECTION = false | PASS |
| Posting hard-gated (actor+reason+evidence+audit) | PASS |
| Zero-evidence → N/A confidence | PASS |
| Guidance isolated from RCA confidence | PASS |
| False Confirmed RCA = 0 | PASS |
| Partial attachment marked `[PARTIAL_ATTACHMENT]` | PASS |
| Enumeration failure distinct from zero attachments | PASS |
| No secrets in adapter output (scrub + test) | PASS |

## B. Skill integration
| Check | Status |
|-------|--------|
| Each selected capability behind a feature flag | PASS |
| All flags default OFF | PASS |
| Adapters fail-closed when disabled/unavailable | PASS |
| Uniform SkillResult contract + provenance | PASS |
| Adapters NOT wired into analyze() (existing path unchanged) | PASS |
| Live wiring of adapter evidence into RCA decision | HOLD_FOR_LATER |
| BIOS POST decoder (external DAIV) | BLOCKED_EXTERNAL |
| External repos (Silicon-Handbook, Sift-Sense, SkillSearch, DAIV) audited in-env | BLOCKED_EXTERNAL (ACCESS_UNAVAILABLE) |

## C. Regression
| Check | Status |
|-------|--------|
| pytest 432 passed + 95 subtests | PASS |
| unittest 427 OK | PASS |
| RCA benchmark per-case verdicts unchanged | PASS |
| New adapter tests (14) pass; fail-before/pass-after shown | PASS |
| Flag-ON smoke (analyzer imports, no crash/write/ssh) | PASS |

## D. Known blockers (not introduced by this sprint)
| Item | Status |
|------|--------|
| D2 decode CPU-stall (14028673965) needs process-level hard bound | HOLD_FOR_LATER |
| D3 backend auth throttling under sustained load | BLOCKED_EXTERNAL |
| Core accuracy gate intentionally failing (visible) | NOT_APPLICABLE (by design) |
| Shadow-pilot rows unreviewed (accuracy N/A, not fabricated) | HOLD_FOR_LATER |

## Overall
RELEASE_CANDIDATE_FOR_READ_ONLY_QUALIFICATION — integration scaffold is safe, flag-gated,
default OFF, fully tested, and provably non-disruptive to the existing RCA path. No safety
regression. Live wiring and external skills are honestly deferred/blocked.
