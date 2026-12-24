#!/usr/bin/env python3
"""Regression tests: fabric_report batch/compare entrypoint.

Covers folder-name tag parsing, original-mechanism inference, run building from a
directory tree, and the combined analyze/render that ties fabric_scope +
multi_run + fix_validation together (HSD 15019842357 fix-validation flow).
Deterministic; no network. Run: python -m unittest tests.test_fabric_report
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import fabric_report as FR  # noqa: E402

_HEALTHY_UPI = "\n".join(
    f"socket{s}.io0.uncore.upi.upi{p}.upi_regs.ktilll_tx_crd_p0 - 0x00003fe{p}"
    for s in range(4) for p in (0, 1))
_CONGESTED_CHA = ("|0|socket0.compute0.uncore.cha.cha28|4|4|"
                  "{'occ': 257761974, 'inserts': 1056271, 'latency': 244.0}|"
                  "{'occ': 1, 'inserts': 1, 'latency': 1.0}|compute|0|")
_IDLE_MCA = "socket0.compute0.uncore.cha.cha4.util.mc_status = 0x20000000000000"


class TestTagParsing(unittest.TestCase):

    def test_sku_knob_topo_from_folder_name(self):
        tags = FR._tags_from_name(
            "WW39.1_Coherency Stress in 4S Ring Topology_0-1_8C_CreditSelectionEn-Enable")
        self.assertEqual(tags["sku"], "8C")
        self.assertEqual(tags["knob"], "Enable")
        self.assertEqual(tags["topo"], "0-1")


class TestMechanismInference(unittest.TestCase):

    def test_credit_starvation_cue(self):
        self.assertEqual(
            FR.infer_mechanism_from_text("UPI credit starvation, ktilll_tx_crd low"),
            "UPI_CREDIT_STARVATION")

    def test_congestion_cue(self):
        self.assertEqual(
            FR.infer_mechanism_from_text("CHA TOR backpressure / slowness"),
            "COHERENCE_FABRIC_CONGESTION")

    def test_no_cue_returns_none(self):
        self.assertIsNone(FR.infer_mechanism_from_text("unrelated text"))


class TestBuildAndAnalyze(unittest.TestCase):

    def _make_tree(self, root: Path):
        for topo, knob in (("0-0", "Auto"), ("0-1", "Enable")):
            d = root / f"Run_{topo}_8C_CreditSelectionEn-{knob}"
            d.mkdir()
            (d / "pysv_log").write_text(_HEALTHY_UPI, encoding="utf-8")
            (d / "reg-CHA structure occupancy.log").write_text(
                _CONGESTED_CHA, encoding="utf-8")
            (d / "reg-mca.log").write_text(_IDLE_MCA, encoding="utf-8")

    def test_build_runs_from_dir(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_tree(root)
            runs = FR.build_runs_from_dir(str(root))
            self.assertEqual(len(runs), 2)
            self.assertTrue(all(r["fabric"]["verdict"] == "COHERENCE_FABRIC_CONGESTION"
                                for r in runs))
            self.assertEqual(runs[0]["tags"]["sku"], "8C")

    def test_analyze_and_render(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_tree(root)
            runs = FR.build_runs_from_dir(str(root))
            result = FR.analyze_runs(runs, "UPI_CREDIT_STARVATION", fix_present=True)
            self.assertEqual(result["fix_validation"]["verdict"], "NEW_DIFFERENT_ISSUE")
            self.assertTrue(result["comparison"]["all_same_verdict"])
            md = FR.render(result)
            self.assertIn("Fix-Validation Verdict", md)
            self.assertIn("Multi-Run Comparison", md)

    def test_skips_verdict_without_original_mechanism(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_tree(root)
            runs = FR.build_runs_from_dir(str(root))
            result = FR.analyze_runs(runs)
            self.assertIsNone(result["fix_validation"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
