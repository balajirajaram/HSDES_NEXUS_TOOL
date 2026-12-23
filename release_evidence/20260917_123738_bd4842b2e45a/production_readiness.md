# NEXUS Release Readiness

Status: NOT APPROVED

Git branch: nexus-tool-import
Commit: bd4842b2e45a329c2460b3d56d966d670954aee3
Dirty tree: True
Python: 3.14.3
Tests: 175 (exit 1)
Provenance: PASS
Reference cases: 50
Strict Golden cases: 48/30
AutoHSD integration: PASS
Benchmark gate policy: normalized_owner_accuracy_with_all_other_checks_strict
Cases passed (strict): 0/48
Cases passed (normalized): 0/48
First-error accuracy: 2.6%
First-error accuracy measures a different, harder question (earliest register to raise an error) than owner accuracy (which physical unit owns the failure) -- do not average these into one score.
Benchmark: FAIL (0/48)
HSD post-gate: evaluated by existing _post_gate in integration/test paths

## Blockers
- tests failed
- Golden Case benchmark failed
