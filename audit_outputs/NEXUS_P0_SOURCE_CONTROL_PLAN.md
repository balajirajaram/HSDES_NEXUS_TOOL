# NEXUS P0 Source-Control and Release Identity Plan

Audit date: 2026-11-04. No commit, stage, stash, reset, clean, rebase or checkout was
performed. Existing workspace content was preserved.

## Current Identity

- Branch: `nexus-tool-import`.
- HEAD: `bd4842b2e45a329c2460b3d56d966d670954aee3`.
- Release version: `0.0.0+unreleased`.
- Health/UI show version, commit SHA, dirty state in health, and read-only state.
- Configuration fingerprint: `090c8b4fe2a50cd07fe9fc5f76c62e97119aea57fb29094f9f29decf20769377`.
- Feature snapshot: `audit_outputs/NEXUS_P0_RUNTIME_CONFIGURATION.json`.
- P0 freeze hash inventory: `audit_outputs/NEXUS_P0_FREEZE_20261104.json` (332 files, 0 mismatches, `worktree_clean=false`). The 2026-11-03 manifest is historical.

## Worktree Inventory

`git status --porcelain -uall` at audit time:

| Area | Entries |
|------|---------|
| Total dirty | 1,127 |
| Tracked modified/deleted | 99 |
| Untracked | 1,028 |
| Staged | 0 |
| `app/` | 52 |
| `tests/` | 61 |
| `audit_outputs/` | 139 |
| `golden_cases/` | 47 |
| Docs/config/dependencies | 17 |
| Other workspace content, including logs/data/tooling | 811 |

All 47 Golden fixture paths are dirty in the starting workspace; this audit did not edit
Golden files or labels. The 811 other entries and much of the pre-existing app/test state
were not authored in this P0 pass and are not safe to stage wholesale. Some P0 files were
already dirty before this pass; ownership of individual pre-existing hunks is not fully
recoverable from the current status alone.

## P0 Files Touched This Pass

Production code: `app/config.py`, `app/hsdes_client.py`, `app/tls_security.py`,
`app/main.py`, `app/release_identity.py`, `app/axon_record.py`, `app/node_triage.py`,
`app/analyzer.py` (temporary owner-precedence experiment reverted; report text only),
`option-d-copilot/src/cache_log_search/searcher.py`, and `tools/rca_benchmark.py`.
Tests: TLS, session, data isolation, report isolation, runtime test configuration, owner
normalization and canonical parity test files. Audit files include the closure report,
ledger generator/outputs, scan, runtime snapshot, and this plan.

## Safe Release-Candidate Sequence

1. Do not stage or commit from the current 1,127-entry worktree.
2. Have the repository owner review the full dirty-state inventory and identify the
   intended base commit plus all user-owned changes to preserve.
3. Create a separate release worktree from an approved base; port only reviewed P0
   source/tests and the minimal required release metadata. Do not copy Golden labels or
   generated reports as a metric fix.
4. Review the exact diff, run the final full gate, assign a release version, and commit
   that reviewed tree. Record the new commit SHA and configuration fingerprint.
5. Generate a SHA-256 manifest from the committed release plus approved config/dependency
   artifacts; require a clean worktree and verify every manifest hash.
6. Configure a per-user data root with externally inspected ACLs, encryption and retention;
   set a high-entropy secret and approved CA path out of band. Do not store secret values
   in this repository or in the manifest.

The current source is not committed/clean and must not be declared a frozen release build.
A clean separate release worktree is the safe alternative to destructive cleanup here.
