# NEXUS Release Readiness

Status: NOT APPROVED

Git branch: nexus-tool-import
Commit: bd4842b2e45a329c2460b3d56d966d670954aee3
Dirty tree: True
Python: 3.14.3
Tests: 180 (exit 0)
Provenance: PASS
Reference cases: 50
Strict Golden cases: 48/30
AutoHSD integration: PASS
Benchmark gate tier: core
Core RCA pass: 5/48
Full-field pass: 0/48
Benchmark: FAIL (5/48)

## Known accuracy gaps (tracked, not gating)
Socket accuracy: 0/2 -- under investigation, may be a field-format or comparison defect rather than an analyzer weakness.
First-error accuracy: 1/38 -- identifies the earliest register to raise an error, a harder forensic question than owner identification.
HSD post-gate: evaluated by existing _post_gate in integration/test paths

## Blockers
- Golden Case benchmark failed
