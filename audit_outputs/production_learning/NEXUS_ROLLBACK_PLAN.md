# NEXUS Rollback Plan (untested)

## Build rollback

Frozen worktrees are kept side by side under `%LOCALAPPDATA%\NEXUS\rc`:

| Build | Commit |
|---|---|
| rc.1 | `706f313` |
| rc.2 | `04c48d2` |
| rc.3 | `702b2893e88b6a07a9fc0e4e3aab28d1254cf99d` |

To roll back, point the launcher (`PYTHONPATH` and working directory) at the previous worktree and rerun the preflight. rc.1 and rc.2 are known to carry P0 defects fixed in rc.3, so roll back to them only for comparison, not for use on real HSDs.

## Safety rollback

Set `HSDES_WRITE_ENABLED=false` and `AUTOHSD_ALLOW_SSH_COLLECTION=false`, then stop all `python` processes. Both flags are already false in every qualified configuration, so nothing needs undoing.

## Data rollback

Each run uses its own data root. Discard a bad run by archiving the root under `%LOCALAPPDATA%\NEXUS\canary\archive`. Nothing is written to HSDES, so no upstream state needs reverting.

## Knowledge rollback

No knowledge store has been populated, so there is nothing to restore. When stores exist, snapshot each one before every learning batch and restore by replacing the store files; this has not been tested.

## Validation after rollback

Preflight passes, worktree clean, 0 files in the data root.
