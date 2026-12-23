# Final Change Inventory (Phases 1–5)

_Generated 2026-10-23. Machine-readable rows: `final_change_inventory.csv`. **No
commit, reset, clean, stash, or discard was performed.** The working tree contains
extensive pre-existing user work and prior-session P0 work that is **not cleanly
separable** from the Phase 1–5 finalization changes._

## Directly attributable finalization changes

### PRODUCTION_CODE (required for a clean production commit)
- `app/hsdes_client.py` — Phase 4 (bounded-parallel + total ingestion) + Phase 5
  (streaming per-file cap, partial marking, `enumeration_state`).
- `app/config.py` — Phase 4/5 attachment caps (`MAX_CONCURRENCY`,
  `MAX_TOTAL_BYTES`, `MAX_FILE_BYTES`).
- `app/analyzer.py` — Phase 2 Punit normalization group + Phase 5
  `attachment_enumeration_state` (also carries prior-session P0 edits).

### TEST (required)
- `tests/test_owner_normalization.py` (P2), `tests/test_failure_ledger_invariants.py`
  (P2), `tests/test_attachment_retrieval_bounds.py` (P4),
  `tests/test_large_attachment_bounds.py` (P5).

### DIAGNOSTIC_TOOL (supporting, not required for commit)
- `tools/build_failure_ledger.py`, `tools/build_shadow_pilot_selection.py`,
  `tools/run_shadow_pilot.py`, `tools/diag_retrieval_timing.py`.

### AUDIT_ARTIFACT / GENERATED_ARTIFACT
- `audit_outputs/` (31 files): phase analyses, pilot results, reviewer packet,
  escalation package, regenerated `release_metrics.json` and failure ledger.

## Not cleanly attributable (adjudicate before any commit)

- **PRODUCTION_CODE (P0, prior sessions):** `app/post_audit.py`,
  `app/system_routing.py`, `app/kb_adapter.py`, `app/mcp_routing.py`,
  `app/evidence_triage.py`, `app/cluster_log_extractor.py`,
  `app/artifact_retrieval.py`, and other new `app/*.py` — part of the NEXUS
  feature but added in earlier sessions; verify before committing.
- **PRE_EXISTING_USER_WORK:** ~90 additional modified/untracked files
  (`app/static/*`, `app/decoders/*`, `app/products*`, `app/main.py`, presentation
  decks, candidate CSVs, etc.) are entangled pre-existing work and generated
  outputs. These must be adjudicated by the user; do not auto-commit.

## Recommendation for a future clean commit

Commit only the **required** rows (3 production files + 4 test files) plus the
intended audit artifacts, after the user confirms the P0 prior-session files and
excludes pre-existing user work. The scoped patches under
`audit_outputs/patches/` can seed this. No commit is performed here.
