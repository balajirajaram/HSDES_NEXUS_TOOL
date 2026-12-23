# NEXUS P0 Remediation — Phase 0 Safety Baseline

Captured before any code modification. Read-only. No production writes, no SSH collection,
no credential/token output.

## Git state

- Branch: `nexus-tool-import`
- Commit: `bd4842b2e45a329c2460b3d56d966d670954aee3`
- Working tree: dirty — 186 changed/untracked paths (PRESERVED; not reset/reverted/overwritten)

## Active configuration (safety-relevant)

- `HSDES_WRITE_ENABLED = False` (writes disabled — preserved throughout)
- `HSDES_AUTH_MODE = auto` (Kerberos SSO; no password prompt)
- Automatic SSH collection: disabled (`AUTOHSD_ALLOW_SSH_COLLECTION` default false)
- MCP backends (Geni, Co-Design, Specs, Wiki, BIOS, Kernel, Redfish, Axon): all NOT_CONFIGURED
- No credentials or tokens were printed during baseline capture.

## Baseline commands and results

### 1. `python -m pytest tests/ -q --no-header -p no:cacheprovider`

```
312 passed, 95 subtests passed in 7.28s
```

### 2. `python -m unittest discover -s tests -p "test_*.py"`

```
Ran 307 tests
OK
```

### 3. `python -m tools.rca_benchmark --dir golden_cases --no-attachments --gate-tier core`

```
Core RCA pass            : 7/48
Full-field pass          : 0/48
Owning-IP accuracy (strict)      : 28.6%   (8/28 actionable predictions)
Owning-IP accuracy (normalized)  : 71.4%   (20/28 actionable predictions)
First-error accuracy     : 2.4%   (target > 90%)
False-attribution rate   : 41.7%  (target < 10%)
Actionable owner preds   : 28/48
Insufficient evidence    : 6/48
Gate tier used           : core   (exit code 1 — core gate not met, expected)
```

## Known zero-evidence confidence defect (to fix in Phase 1)

Direct probe reproduced **30%** confidence with `lines_scanned=0`, an `EXTRACTED` artifact with
`evidence_found=false`, one fetched attachment, and a human root-cause claim. Root cause:
`_presentation_evidence_blocked` (app/analyzer.py) short-circuits on `attachments_fetched`, and the
`_render_causality_sections` confidence base (`score = 30 + ...`) renders a number anyway.

## Accuracy honesty note

Benchmark accuracy is below production thresholds (normalized owner 71.4% among actionable, 47.6%
across non-blocked cases; strict 28.6%). These are reported as-is. No thresholds, labels,
normalization, fixtures, expected owners, or denominators were altered to make metrics pass.
