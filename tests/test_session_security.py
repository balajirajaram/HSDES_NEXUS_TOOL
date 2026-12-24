import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app import process_worker

ROOT = Path(__file__).resolve().parents[1]
_STRONG_TEST_SECRET = "synthetic-session-secret-for-subprocess-test-only-0001"


def _run_config_probe(mode: str, secret: str | None):
    with tempfile.TemporaryDirectory() as data_root:
        root = Path(data_root).resolve()
        env = os.environ.copy()
        env.update({
            "NEXUS_RUNTIME_MODE": mode,
            "PYTHONPATH": str(ROOT),
            "PYTHON_DOTENV_DISABLED": "1",
            "NEXUS_DATA_ROOT": str(root),
            "NEXUS_REPORT_DIR": str(root / "reports"),
            "KB_DB_PATH": str(root / "operational-kb" / "hsd.sqlite"),
            "NEXUS_BULK_LEARNING_DIR": str(root / "bulk"),
            "AUTOHSD_RUN_ROOT": str(root / "runs"),
            "NEXUS_AXON_TEMP_DIR": str(root / "temporary" / "axon"),
            "NEXUS_DATA_ACL_VERIFIED": "true",
            "NEXUS_VALIDATION_DATA_DIR": str(root.parent / (root.name + "-validation")),
        })
        for flag in (
            "NEXUS_ENABLE_TARGETED_LOG_SEARCH", "NEXUS_ENABLE_EXTERNAL_CRASH_PARSER",
            "NEXUS_ENABLE_BIOS_POST_DECODER", "NEXUS_ENABLE_AUTONOMOUS_ROUTING",
            "NEXUS_ENABLE_MCA_SPECIALIST", "NEXUS_ENABLE_ACPI_SPECIALIST",
            "NEXUS_ENABLE_PYTHONSV_READONLY", "NEXUS_ENABLE_AXON_SPECIALIST",
            "NEXUS_ENABLE_CPLD_SPECIALIST", "NEXUS_ENABLE_SECURITY_SPECIALIST",
            "NEXUS_ENABLE_MANAGEABILITY_SPECIALIST", "NEXUS_ENABLE_HANDBOOK_GUIDANCE",
            "NEXUS_ENABLE_PROCESS_ISOLATION", "NEXUS_ENABLE_RETRIEVAL_CACHE",
            "NEXUS_ENABLE_BULK_LEARNING",
        ):
            env[flag] = "false"
        env.pop("SESSION_SECRET", None)
        if secret is not None:
            env["SESSION_SECRET"] = secret
        return subprocess.run(
            [sys.executable, "-c", "import app.main"], cwd=ROOT, env=env,
            capture_output=True, text=True, check=False,
        )


class TestSessionSecretSecurity(unittest.TestCase):
    def test_missing_production_secret_fails_configuration(self):
        result = _run_config_probe("production", None)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SESSION_SECRET_REQUIRED", result.stderr)

    def test_development_mode_permits_isolated_fallback(self):
        env = os.environ.copy()
        env["NEXUS_RUNTIME_MODE"] = "development"
        env["PYTHON_DOTENV_DISABLED"] = "1"
        env["PYTHONPATH"] = str(ROOT)
        env.pop("SESSION_SECRET", None)
        result = subprocess.run(
            [sys.executable, "-c", "from app.config import config; print(config.SESSION_SECRET == 'change-me-dev-secret')"],
            cwd=ROOT,
            env=env,
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("True", result.stdout)

    def test_production_mode_rejects_development_fallback(self):
        result = _run_config_probe("production", "change-me-dev-secret")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SESSION_SECRET_WEAK", result.stderr)
        self.assertNotIn("change-me-dev-secret", result.stdout + result.stderr)

    def test_production_mode_rejects_example_placeholder(self):
        result = _run_config_probe("production", "change-me-to-a-long-random-string")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SESSION_SECRET_WEAK", result.stderr)
        self.assertNotIn("change-me-to-a-long-random-string", result.stdout + result.stderr)

    def test_production_mode_rejects_low_entropy_secret(self):
        result = _run_config_probe("production", "A" * 64)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SESSION_SECRET_WEAK", result.stderr)
        self.assertNotIn("A" * 64, result.stdout + result.stderr)

    def test_production_mode_requires_data_root_and_acl_attestation(self):
        env = os.environ.copy()
        env["NEXUS_RUNTIME_MODE"] = "production"
        env["PYTHONPATH"] = str(ROOT)
        env["PYTHON_DOTENV_DISABLED"] = "1"
        env["SESSION_SECRET"] = _STRONG_TEST_SECRET
        env.pop("NEXUS_DATA_ROOT", None)
        result = subprocess.run([sys.executable, "-c", "import app.main"], cwd=ROOT,
                                env=env, capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DATA_ROOT_REQUIRED", result.stderr)

    def test_strong_secret_is_not_logged_or_exposed_by_health(self):
        response = TestClient(app).get("/api/health")
        self.assertEqual(response.status_code, 200)
        health = response.json()
        self.assertTrue(health["release_version"])
        self.assertTrue(health["commit_sha"])
        self.assertTrue(health["read_only_mode"])
        self.assertNotIn(os.environ["SESSION_SECRET"], response.text)
        page = TestClient(app).get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="badge-release"', page.text)

        result = _run_config_probe("production", _STRONG_TEST_SECRET)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(_STRONG_TEST_SECRET, result.stdout + result.stderr)

    def test_session_secret_not_inherited_by_analysis_worker(self):
        with patch.dict(os.environ, {"SESSION_SECRET": _STRONG_TEST_SECRET}):
            result = process_worker.run_bounded(
                "app.process_worker._op_env", ("SESSION_SECRET",), None, 10, "session_secret_check")
        self.assertEqual(result.status, process_worker.SUCCESS)
        self.assertIsNone(result.value)


if __name__ == "__main__":
    unittest.main()