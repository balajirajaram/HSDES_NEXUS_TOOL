"""Build NEXUS_CANARY_BUILD_MANIFEST.json from the clean release-candidate worktree.

Records commit, version, dependency snapshot (fresh venv pip freeze), configuration and
feature-flag snapshot, source manifest and SHA-256 of every tracked file. Secret VALUES
are never read or written: only presence booleans.
"""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RC = Path(sys.argv[1]).resolve()
VENV_PY = Path(sys.argv[2]).resolve()
OUT = Path(sys.argv[3]).resolve()
DEV = Path(__file__).resolve().parents[1]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=RC, capture_output=True, text=True, check=True).stdout.strip()


commit = git("rev-parse", "HEAD")
branch = git("rev-parse", "--abbrev-ref", "HEAD")
dirty = git("status", "--porcelain")
version = (RC / "VERSION").read_text(encoding="utf-8").strip()
tracked = git("ls-files").splitlines()

files = {}
for rel in tracked:
    p = RC / rel
    if p.is_file():
        files[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
tree_digest = hashlib.sha256("\n".join(f"{k}  {v}" for k, v in sorted(files.items())).encode()).hexdigest()

freeze = subprocess.run([str(VENV_PY), "-m", "pip", "freeze", "--all"], capture_output=True, text=True, check=True).stdout.splitlines()
py_version = subprocess.run([str(VENV_PY), "-c", "import sys;print(sys.version.split()[0])"], capture_output=True, text=True, check=True).stdout.strip()

sys.path.insert(0, str(RC))
os.environ.setdefault("PYTHON_DOTENV_DISABLED", "1")
os.environ.setdefault("NEXUS_RUNTIME_MODE", "development")
from app import config as cfg  # noqa: E402

flags = {k: getattr(cfg.config, k) for k in sorted(dir(cfg.config)) if k.startswith("NEXUS_ENABLE_")}
flags["HSDES_WRITE_ENABLED"] = cfg.config.HSDES_WRITE_ENABLED
flags["AUTOHSD_ALLOW_SSH_COLLECTION"] = os.getenv("AUTOHSD_ALLOW_SSH_COLLECTION", "false").lower() in {"true", "1", "yes"}
flags["NEXUS_PYTHONSV_RUNTIME_AUTHORIZED"] = os.getenv("NEXUS_PYTHONSV_RUNTIME_AUTHORIZED", "false").lower() == "true"

canary_env_keys = ["NEXUS_RUNTIME_MODE", "NEXUS_DATA_ROOT", "NEXUS_DATA_ACL_VERIFIED", "NEXUS_REPORT_DIR", "KB_DB_PATH",
                   "NEXUS_BULK_LEARNING_DIR", "AUTOHSD_RUN_ROOT", "NEXUS_AXON_TEMP_DIR", "NEXUS_VALIDATION_DATA_DIR",
                   "NEXUS_HSDES_CA_BUNDLE", "HSDES_AUTH_MODE", "HSDES_BASE_URL", "HSDES_WRITE_ENABLED",
                   "AUTOHSD_ALLOW_SSH_COLLECTION", "NEXUS_RELEASE_VERSION", "NEXUS_COMMIT_SHA"]
ENV_JSON = Path(os.environ.get("CANARY_ENV_JSON", str(DEV / "audit_outputs" / "nexus_canary_env.json")))
canary_config = json.loads(ENV_JSON.read_text(encoding="utf-8")) if ENV_JSON.exists() else {}
_ca_path = Path(canary_config.get("NEXUS_HSDES_CA_BUNDLE", ""))
_ca_sha = hashlib.sha256(_ca_path.read_bytes()).hexdigest() if _ca_path.is_file() else "UNAVAILABLE"
config_fp_input = json.dumps({"version": version, "commit": commit, "flags": flags,
                              "canary_config": {k: canary_config.get(k, "") for k in canary_env_keys if k not in {"SESSION_SECRET"}}},
                             sort_keys=True).encode()
config_fingerprint = hashlib.sha256(config_fp_input).hexdigest()

manifest = {
    "artifact": "NEXUS read-only HSD canary release candidate",
    "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "release_version": version,
    "branch": branch,
    "commit_sha": commit,
    "worktree_clean": not dirty,
    "worktree_path": str(RC),
    "python": py_version,
    "dependency_snapshot": {"source": "pip freeze --all in fresh venv installed from requirements-production.txt + pytest",
                            "packages": freeze},
    "feature_flags": flags,
    "canary_configuration": {k: canary_config.get(k, "") for k in canary_env_keys},
    "secrets_present_only": {"SESSION_SECRET": "supplied out-of-band at launch (value never recorded)",
                             "CA_BUNDLE": f"intel_chain.pem supplied out-of-band; SHA-256 {_ca_sha}"},
    "configuration_fingerprint_sha256": config_fingerprint,
    "source_manifest_count": len(files),
    "source_tree_sha256": tree_digest,
    "source_manifest_sha256": files,
    "excluded_from_release": "audit_outputs/, autohsd_runs/, logs/, output/, kb data, bulk_* validation dirs, release_evidence/, "
                             "HSD_Logs_Details/, health_reports/, samples/, presentation/, root CSV/HTML/TXT/ZIP/JSON exports",
}
OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in manifest.items() if k not in {"source_manifest_sha256", "dependency_snapshot"}}, indent=2))
print("packages:", len(freeze))
