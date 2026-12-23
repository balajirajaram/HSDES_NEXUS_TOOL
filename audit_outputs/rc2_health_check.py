"""Offline rc.2 health check (no HSDES call): release identity, read-only mode, TLS posture, data-root state."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient  # noqa: E402
from app import main  # noqa: E402

h = TestClient(main.app).get("/api/health").json()
keys = ("release_version", "commit_sha", "worktree_dirty", "read_only_mode", "runtime_mode", "posting_enabled",
        "hsdes_write_enabled", "ssh_collection_enabled", "tls_configured", "shared_host_actor_identity",
        "process_isolation_enabled", "autonomous_routing_enabled", "bulk_learning_enabled")
print(json.dumps({k: h.get(k) for k in keys}, indent=1))
root = Path(os.environ["NEXUS_DATA_ROOT"])
files = [p for p in root.rglob("*") if p.is_file()]
print("data_root_files_after_startup:", len(files), [str(p.relative_to(root)) for p in files][:5])
