"""Read-only build identity for health and UI diagnostics."""

from __future__ import annotations

import os
import subprocess
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def get_release_identity() -> dict[str, str | bool]:
    root = Path(__file__).resolve().parents[1]
    version = os.getenv("NEXUS_RELEASE_VERSION", "").strip()
    if not version:
        # Committed release marker; absent in development checkouts.
        try:
            version = (root / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            version = ""
    version = version or "0.0.0+unreleased"
    commit = os.getenv("NEXUS_COMMIT_SHA", "").strip()
    dirty = True
    try:
        if not commit:
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root,
                capture_output=True, text=True, timeout=2, check=True,
            ).stdout.strip()
        dirty = bool(subprocess.run(
            ["git", "status", "--porcelain"], cwd=root,
            capture_output=True, text=True, timeout=3, check=True,
        ).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        commit = commit or "unknown"
    return {"release_version": version or "unreleased", "commit_sha": commit, "worktree_dirty": dirty}