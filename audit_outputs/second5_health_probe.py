"""Health-only probe for the second-five preflight (no HSDES call). Emits one JSON line."""
import getpass, json, os, sys
sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient
from app import main
h = TestClient(main.app).get("/api/health").json()
tls = h.get("tls_configured") or {}
print(json.dumps({"read_only_mode": h.get("read_only_mode"), "posting_enabled": bool(h.get("posting_enabled")),
                  "hsdes_write_enabled": bool(h.get("hsdes_write_enabled")), "ssh_collection_enabled": bool(h.get("ssh_collection_enabled")),
                  "tls_hsdes": bool(tls.get("hsdes")), "tls_extractor": bool(tls.get("log_extractor")),
                  "runtime_mode": h.get("runtime_mode"), "commit_sha": h.get("commit_sha"), "release_version": h.get("release_version"),
                  "worktree_dirty": bool(h.get("worktree_dirty")), "actor_present": bool(getpass.getuser()) and h.get("actor_identity_mode") == "KERBEROS_PROCESS_OS_USER"}))
