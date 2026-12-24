import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.config import validate_data_isolation
from tools.rca_benchmark import _fixture_machine_input


class TestNexusDataIsolation(unittest.TestCase):
    def _paths(self, root: Path):
        return SimpleNamespace(
            NEXUS_RUNTIME_MODE="production",
            NEXUS_DATA_ROOT=str(root),
            NEXUS_DATA_ACL_VERIFIED=True,
            NEXUS_ENABLE_TARGETED_LOG_SEARCH=False,
            NEXUS_REPORT_DIR=str(root / "reports"),
            KB_DB_PATH=str(root / "operational-kb" / "hsd.sqlite"),
            NEXUS_BULK_LEARNING_DIR=str(root / "bulk"),
            AUTOHSD_RUN_ROOT=str(root / "runs"),
            NEXUS_AXON_TEMP_DIR=str(root / "temporary"),
            NEXUS_BUGSCOUT_CACHE_DIR=str(root / "bugscout-cache"),
            NEXUS_VALIDATION_DATA_DIR=str(root.parent / (root.name + "-validation")),
        )

    def test_production_store_roots_are_separate_and_contained(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            validate_data_isolation(self._paths(Path(temp_dir).resolve()))

    def test_production_rejects_overlapping_store_roots(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            paths = self._paths(Path(temp_dir).resolve())
            paths.NEXUS_REPORT_DIR = paths.NEXUS_BULK_LEARNING_DIR
            with self.assertRaisesRegex(RuntimeError, "DATA_PATH_OVERLAP"):
                validate_data_isolation(paths)

    def test_synthetic_users_and_runs_have_disjoint_roots(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir).resolve()
            user_a = self._paths(base / "user-a")
            user_b = self._paths(base / "user-b")
            (base / "user-a").mkdir()
            (base / "user-b").mkdir()
            user_a.NEXUS_DATA_ROOT = str(base / "user-a")
            user_b.NEXUS_DATA_ROOT = str(base / "user-b")
            validate_data_isolation(user_a)
            validate_data_isolation(user_b)
            self.assertNotEqual(user_a.NEXUS_REPORT_DIR, user_b.NEXUS_REPORT_DIR)
            self.assertNotEqual(user_a.NEXUS_BULK_LEARNING_DIR, user_b.NEXUS_BULK_LEARNING_DIR)
            self.assertNotEqual(user_a.AUTOHSD_RUN_ROOT, user_b.AUTOHSD_RUN_ROOT)
            a_report = Path(user_a.NEXUS_REPORT_DIR) / "synthetic-user-a.md"
            a_checkpoint = Path(user_a.NEXUS_BULK_LEARNING_DIR) / "synthetic-job" / "checkpoint.csv"
            b_report = Path(user_b.NEXUS_REPORT_DIR) / "synthetic-user-a.md"
            b_checkpoint = Path(user_b.NEXUS_BULK_LEARNING_DIR) / "synthetic-job" / "checkpoint.csv"
            a_report.parent.mkdir(parents=True, exist_ok=True)
            a_checkpoint.parent.mkdir(parents=True, exist_ok=True)
            a_report.write_text("SYNTHETIC_USER_A", encoding="utf-8")
            a_checkpoint.write_text("SYNTHETIC_HSD_A", encoding="utf-8")
            self.assertTrue(a_report.is_file())
            self.assertTrue(a_checkpoint.is_file())
            self.assertFalse(b_report.exists())
            self.assertFalse(b_checkpoint.exists())

    def test_holdout_answer_key_is_not_normal_analysis_input(self):
        sentinel = "ANSWER_KEY_NEVER_FOR_ANALYSIS"
        case = {
            "hsd_id": "99000000001",
            "expected_owner": sentinel,
            "root_cause": sentinel,
            "title": "Synthetic MCA case",
            "description": "MCA bank 6 status 0xBA00000000000402",
            "machine_evidence": {"mca_events": []},
        }
        target, log_text, _ = _fixture_machine_input(case)
        self.assertNotIn(sentinel, json.dumps(target, sort_keys=True) + log_text)


if __name__ == "__main__":
    unittest.main()