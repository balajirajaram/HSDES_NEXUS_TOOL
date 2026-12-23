#!/usr/bin/env python3
"""Regression tests: multi-run comparison + cross-ticket fix-validation.

Encodes the HSD 15019842357 reasoning — compare 5 CreditSelectionEn/topology runs
(fix ON vs OFF, 0-0 vs 0-1) and reach the four-way fix-validation call
(NEW_DIFFERENT_ISSUE) from decoded mechanisms rather than comment text.
Deterministic; no network. Run: python -m unittest tests.test_multi_run_fix_validation
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import multi_run as MR  # noqa: E402
from app import fix_validation as FV  # noqa: E402


def _fab(verdict, peak=1000, lat=10.0, depleted=0, valid_mca=0):
    return {
        "present": True, "verdict": verdict, "narrative": [f"{verdict} read."],
        "cha_occupancy": {"rows": 5, "congested": 3 if lat >= 150 else 0,
                          "peak_occ": peak, "peak_cha": "cha28",
                          "max_latency": lat, "max_latency_cha": "cha28"},
        "upi_credits": {"active": 8, "inactive": 4, "depleted": depleted, "links": []},
        "mca_dump": {"status_words": 400, "valid_mca": valid_mca, "distinct_values": ["0x0"]},
    }


_CONG = "COHERENCE_FABRIC_CONGESTION"
_STARV = "UPI_CREDIT_STARVATION"

# The real 5-run matrix (peak TOR occ from decoded status_scope).
_RUNS = [
    {"label": "16C 0-0 Auto", "tags": {"sku": "16C", "knob": "Auto", "topo": "0-0"},
     "fabric": _fab(_CONG, peak=22_543_970, lat=711)},
    {"label": "8C 0-0 Auto", "tags": {"sku": "8C", "knob": "Auto", "topo": "0-0"},
     "fabric": _fab(_CONG, peak=32_991_695, lat=1308)},
    {"label": "8C 0-0 Enable", "tags": {"sku": "8C", "knob": "Enable", "topo": "0-0"},
     "fabric": _fab(_CONG, peak=15_110_946, lat=1536)},
    {"label": "8C 0-1 Enable", "tags": {"sku": "8C", "knob": "Enable", "topo": "0-1"},
     "fabric": _fab(_CONG, peak=257_761_974, lat=244)},
    {"label": "16C 0-1 Auto", "tags": {"sku": "16C", "knob": "Auto", "topo": "0-1"},
     "fabric": _fab(_CONG, peak=53_024_608, lat=8015)},
]


class TestMultiRun(unittest.TestCase):

    def test_all_same_verdict_and_worst(self):
        cmp = MR.compare_fabric_runs(_RUNS)
        self.assertTrue(cmp["all_same_verdict"])
        self.assertEqual(cmp["verdict"], _CONG)
        self.assertEqual(cmp["worst"]["label"], "8C 0-1 Enable")
        self.assertEqual(cmp["worst"]["peak_occ"], 257_761_974)

    def test_knob_has_no_effect_on_verdict(self):
        cmp = MR.compare_fabric_runs(_RUNS)
        knob = next(k for k in cmp["knob_effects"] if k["dimension"] == "knob")
        self.assertFalse(knob["changes_verdict"])  # Auto vs Enable both congest

    def test_needs_two_runs(self):
        self.assertIsNone(MR.compare_fabric_runs(_RUNS[:1]))

    def test_render_has_table_and_narrative(self):
        md = "\n".join(MR.render_comparison(MR.compare_fabric_runs(_RUNS)))
        self.assertIn("Multi-Run Comparison", md)
        self.assertIn("Peak TOR occ", md)
        self.assertIn("does not change the verdict", md)


class TestFixValidation(unittest.TestCase):

    def test_new_different_issue(self):
        fv = FV.classify_fix_validation(
            original_mechanism="UPI_CREDIT_STARVATION",
            failure_fabric=_fab(_CONG, peak=257_761_974, lat=244),
            fix_present=True)
        self.assertEqual(fv["verdict"], "NEW_DIFFERENT_ISSUE")
        self.assertEqual(fv["current_mechanism"], "cha_tor_congestion")

    def test_fix_ineffective_same_mechanism_present(self):
        fv = FV.classify_fix_validation(
            original_mechanism="UPI_CREDIT_STARVATION",
            failure_fabric=_fab(_STARV, depleted=2),
            fix_present=True)
        self.assertEqual(fv["verdict"], "FIX_INEFFECTIVE")

    def test_fix_not_applied_same_mechanism_absent(self):
        fv = FV.classify_fix_validation(
            original_mechanism="UPI_CREDIT_STARVATION",
            failure_fabric=_fab(_STARV, depleted=2),
            fix_present=False)
        self.assertEqual(fv["verdict"], "FIX_NOT_APPLIED")

    def test_test_case_defect_when_not_reproduced(self):
        fv = FV.classify_fix_validation(
            original_mechanism="UPI_CREDIT_STARVATION",
            failure_fabric=_fab(_CONG), fix_present=True, reproduced=False)
        self.assertEqual(fv["verdict"], "TEST_CASE_DEFECT")

    def test_insufficient_when_mechanism_unknown(self):
        fv = FV.classify_fix_validation(
            original_mechanism="UPI_CREDIT_STARVATION",
            failure_fabric=_fab("INSUFFICIENT"), fix_present=True)
        self.assertEqual(fv["verdict"], "INSUFFICIENT_EVIDENCE")

    def test_render(self):
        fv = FV.classify_fix_validation(
            "UPI_CREDIT_STARVATION", _fab(_CONG), fix_present=True)
        md = "\n".join(FV.render_fix_validation(fv))
        self.assertIn("Fix-Validation Verdict", md)
        self.assertIn("NEW_DIFFERENT_ISSUE", md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
