import unittest
from pathlib import Path

from tools.rca_benchmark import _field_ratio, _passes_tier


class TestBenchmarkTiers(unittest.TestCase):
    def _row(self, **overrides):
        row = {
            "normalized_owner_ok": True, "reporting_ok": None, "bank_ok": True,
            "mcacod_ok": True, "mscod_ok": True, "fe_ok": True, "socket_ok": None,
            "verdict_ok": True, "conf_ok": True, "decoder_ok": None,
        }
        row.update(overrides)
        return row

    def test_core_pass_survives_first_error_failure_but_full_does_not(self):
        row = self._row(fe_ok=False)
        self.assertTrue(_passes_tier(row, "core"))
        self.assertFalse(_passes_tier(row, "full"))

    def test_bank_failure_fails_both_tiers(self):
        row = self._row(bank_ok=False)
        self.assertFalse(_passes_tier(row, "core"))
        self.assertFalse(_passes_tier(row, "full"))

    def test_labeled_decoder_state_failure_fails_both_tiers(self):
        row = self._row(decoder_ok=False)
        self.assertFalse(_passes_tier(row, "core"))
        self.assertFalse(_passes_tier(row, "full"))

    def test_unlabeled_socket_is_not_in_denominator_or_a_failure(self):
        rows = [self._row(socket_ok=None), self._row(socket_ok=False)]
        self.assertEqual(_field_ratio(rows, "socket_ok"), (0, 1))
        self.assertTrue(_passes_tier(rows[0], "full"))

    def test_core_and_full_tiers_can_produce_distinct_gate_results(self):
        rows = [self._row(fe_ok=False)]
        self.assertTrue(all(_passes_tier(row, "core") for row in rows))
        self.assertFalse(all(_passes_tier(row, "full") for row in rows))

    def test_release_gate_records_both_tiers_and_rationale(self):
        source = Path("tools/release_gate.py").read_text(encoding="utf-8")
        self.assertIn('"core_rca_pass"', source)
        self.assertIn('"full_field_pass"', source)
        self.assertIn('"gate_tier_used"', source)
        self.assertIn('"gate_policy_rationale"', source)
        self.assertIn('"known_accuracy_gaps"', source)


if __name__ == "__main__":
    unittest.main()