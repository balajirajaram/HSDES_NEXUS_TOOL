# Phase 6 Review Baseline (frozen)

_Generated 2026-10-23. This baseline fixes the exact implementation and
configuration that any independent reviewer assessment applies to. No code was
changed in Phase 6. No commit, reset, clean, stash, rebase, or discard was
performed._

## Frozen implementation

| Item | Value |
|---|---|
| Branch | `nexus-tool-import` |
| HEAD commit | `bd4842b2e45a329c2460b3d56d966d670954aee3` |
| Working-tree status | dirty (pre-existing user work present) — 96 tracked-modified, 126 untracked |
| Working-tree fingerprint (SHA-256/16 of `git status --porcelain`) | `d3f10146392d1838` (223 porcelain lines) |
| Python | 3.14.3 |
| release_metrics generated_at | 2026-10-23T06:01:35Z |

## Runtime safety + retrieval settings (measured)

| Setting | Value |
|---|---|
| `HSDES_WRITE_ENABLED` | **false** |
| `AUTOHSD_ALLOW_SSH_COLLECTION` | **false** |
| `NEXUS_ATTACHMENT_MAX_FILE_BYTES` | **8,000,000** (8 MB per-file network cap) |
| `NEXUS_ATTACHMENT_MAX_TOTAL_BYTES` | **12,000,000** (12 MB total ingestion) |
| `NEXUS_ATTACHMENT_MAX_CONCURRENCY` | **4** |

## Test-count baseline

| Suite | Result |
|---|---|
| pytest | 416 passed + 95 subtests |
| unittest | OK |
| Core RCA benchmark | 7/48 |
| normalized owner accuracy | 75.0% (21/28 actionable) |
| strict owner accuracy | 28.6% (8/28 actionable) |
| False Confirmed RCA | 0 |

## Scope note for reviewers

- The nine reviewable NEXUS outputs under review were produced during the Phase 3B
  live shadow pilot on this same commit. The Phase 4/5 changes affect only
  **attachment retrieval performance, bounded transfer, partial-attachment
  marking, and enumeration-failure distinction** — they do **not** change RCA,
  ownership, confidence, timeline, KB, MCP, Golden, or posting behavior. The RCA
  conclusions for the nine completed cases are therefore unaffected.
- Independent reviewer ground truth remains **pending**. No accuracy percentage is
  computed in this phase.
