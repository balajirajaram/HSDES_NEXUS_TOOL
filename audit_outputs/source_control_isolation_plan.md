# Source-Control Isolation Plan (Phase 2F)

_Generated 2026-10-22. **No destructive git was performed.** The working tree is
heavily dirty with pre-existing, unrelated user work; this plan isolates only the
NEXUS finalization changes so they can be reviewed/committed without touching that
work._

## Working-tree snapshot

- Branch: `nexus-tool-import` (baseline `bd4842b`).
- Total changes: **218** (96 tracked-modified, 121 untracked, +1 N/A).
- The vast majority are **pre-existing user work and generated outputs**, not
  NEXUS finalization changes.

## File categories

| Category | Files | Action |
|---|---|---|
| `PHASE2_PUNIT_FIX` | `app/analyzer.py` (OWNER_SYNONYM_GROUPS + P0 work), `tests/test_owner_normalization.py` | Isolate into patch; review before commit |
| `PHASE2_LEDGER` | `tools/build_failure_ledger.py`, `tests/test_failure_ledger_invariants.py` | Isolate into patch |
| `PHASE2_ARTIFACTS` | `audit_outputs/*.md`, `audit_outputs/*.csv`, `audit_outputs/patches/*` | Review outputs; commit separately or keep untracked |
| `PRE_EXISTING_USER_WORK` | the other ~90 tracked-modified files | **Do not touch** |
| `GENERATED_OUTPUT` | `*.csv`, `*.html`, `*.txt` dashboards/exports at repo root | Leave as-is / gitignore candidate |
| `CACHE_OR_TEMPORARY` | `__pycache__`, `.pytest_cache`, debug logs | Leave as-is |
| `UNKNOWN` | remaining untracked | Leave for the user to adjudicate |

> Note: `app/analyzer.py` is a **single file carrying accumulated P0 + Phase 2
> edits**. Its patch (`audit_outputs/patches/analyzer_nexus.patch`) must be
> reviewed as a whole before any commit; do not assume it contains only the Punit
> change.

## Options

### OPTION A — Scoped patch (recommended)
Export only the NEXUS changes as patches (done, see below), review, and apply on a
clean branch. Non-destructive; preserves all user work in place.

### OPTION B — New branch + selective `git add`
Create a fresh branch off `bd4842b`, `git add` only the NEXUS files, commit. Leaves
the user's dirty tree untouched. Requires care to not stage user files.

### OPTION C — Defer
Leave everything as-is and hand the patch set to the user. Zero git mutation.

**Recommendation: OPTION A** — generate and hand over scoped patches; let the user
decide when/where to apply them.

## Generated patches (verified)

Written under `audit_outputs/patches/`:

- `new_nexus_files.patch` (486 lines) — `tools/build_failure_ledger.py`,
  `tests/test_owner_normalization.py`, `tests/test_failure_ledger_invariants.py`.
- `analyzer_nexus.patch` (2032 lines) — `app/analyzer.py` (P0 + Phase 2; review
  as a whole).

**Secret scan:** the only matches are (1) a code comment, (2) the string
"secret-free" in a docstring, and (3) `HSDESClient(hsdes_token, username,
password)` — a call passing **variable references**, not literal credentials. No
hardcoded secrets, keys, tokens, or passwords are present in the patches.

## Guardrails honored

- No `reset --hard`, no `clean`, no force-push, no branch deletion, no amend.
- No user file was staged, discarded, or overwritten.
- Patches are additive artifacts; applying them is the user's decision.
