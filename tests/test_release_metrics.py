#!/usr/bin/env python3
"""Phase 8 (P0): single machine-generated release-metrics artifact.

The artifact is the one source of truth for release counts; dashboards consume it
instead of hard-coded numbers. Deterministic; generate() is called with
run_tests=False so this test does not spawn the suite.

Run: python -m unittest tests.test_release_metrics
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import release_metrics  # noqa: E402
from tools import generate_executive_dashboard as ged  # noqa: E402

_STALE = ("0/30", "0/47", "190 tests", "192 tests", "199 tests", "232 passed")


class TestReleaseMetrics(unittest.TestCase):

    def test_generate_without_tests_has_corpus_counts(self):
        metrics = release_metrics.generate(run_tests=False)
        self.assertIn("golden_validation_levels", metrics)
        self.assertIn("candidate_tiers", metrics)
        self.assertEqual(set(metrics["candidate_tiers"]), {"PLATINUM", "GOLD", "SILVER", "BRONZE"})
        self.assertIsNone(metrics["pytest"])  # not run

    def test_load_and_metric_text_resolve_dotted_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "release_metrics.json"
            artifact.write_text(json.dumps({
                "pytest": {"passed": 361},
                "benchmark": {"actionable": "28/48", "normalized_accuracy": "71.4%"},
            }), encoding="utf-8")
            with patch.object(release_metrics, "ARTIFACT", artifact):
                self.assertEqual(release_metrics.metric_text("pytest.passed"), "361")
                self.assertEqual(release_metrics.metric_text("benchmark.actionable"), "28/48")
                self.assertEqual(release_metrics.metric_text("missing.key", "n/a"), "n/a")
                self.assertIsNotNone(release_metrics.load())

    def test_metric_text_fallback_when_artifact_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "nope.json"
            with patch.object(release_metrics, "ARTIFACT", artifact):
                self.assertEqual(release_metrics.metric_text("pytest.passed", "n/a"), "n/a")
                self.assertIsNone(release_metrics.load())

    def test_executive_dashboard_consumes_artifact_not_stale_literals(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "exec.html"
            with patch.object(sys, "argv", ["x", "--output", str(out)]):
                ged.main()
            html = out.read_text(encoding="utf-8")
        for stale in _STALE:
            self.assertNotIn(stale, html, f"stale literal {stale!r} must not appear")
        self.assertIn("release_metrics.json", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
