#!/usr/bin/env python3
"""Phase 2 (P1): owner-family normalization regression.

Locks in that the PUnit family normalizes to 'punit' (previously
'Punit (CPU Uncore)' leaked to 'core' because the 'core' token matched inside
'unCORE'), while existing Core/Memory classifications are preserved. Deterministic.

Run: python -m unittest tests.test_owner_normalization
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.analyzer import normalize_owner_group as n  # noqa: E402
from tools.rca_benchmark import _normalized_match  # noqa: E402


class TestOwnerNormalization(unittest.TestCase):

    def test_punit_family_normalizes_to_punit(self):
        self.assertEqual(n("PUNIT"), "punit")
        self.assertEqual(n("Punit"), "punit")
        self.assertEqual(n("Punit (CPU Uncore)"), "punit")
        self.assertEqual(n("PCU/PUnit"), "punit")

    def test_core_classifications_preserved(self):
        self.assertEqual(n("MLC (Core)"), "core")
        self.assertEqual(n("Core"), "core")
        self.assertEqual(n("IFU (Core)"), "core")

    def test_memory_owner_preserved(self):
        self.assertEqual(n("DDR_MCCHAN3 (Memory)"), "ddr_mcchan3 (memory)")

    def test_uncore_not_classified_as_core(self):
        # 'core' must not match inside 'uncore' (Phase 9 defect, HSD 14028673943).
        self.assertNotEqual(n("DDR_MCCHAN7 (Memory (Uncore))"), "core")
        self.assertNotEqual(n("Memory (Uncore)"), "core")
        self.assertNotEqual(n("Uncore"), "core")
        self.assertEqual(n("DDR_MCCHAN7 (Memory (Uncore))"), "ddr_mcchan7 (memory (uncore))")
        # Punit uncore stays punit (intentional synonym, not a collision).
        self.assertEqual(n("Punit (CPU Uncore)"), "punit")

    def test_benchmark_family_comparison_does_not_reintroduce_substring_match(self):
        self.assertTrue(_normalized_match("Core", "IFU (Core)"))
        self.assertFalse(_normalized_match("Uncore", "MLC (Core)"))
        self.assertFalse(_normalized_match("Core", "IIO/Ubox/SCF (CPU Uncore)"))
        self.assertFalse(_normalized_match("Core", "CHA (CPU Uncore)"))

    def test_token_boundary_no_false_substring(self):
        # Core-group tokens must match as whole words, not substrings.
        self.assertEqual(n("Core"), "core")
        self.assertEqual(n("MLC (Core)"), "core")
        self.assertEqual(n("IFU (Core)"), "core")

    def test_unproven_equivalences_are_not_collapsed(self):
        # NCU (DMR bank 5: SEMP/SUNPASS/DRNG decodes) is not UPI; CCF is not "RAS".
        self.assertEqual(n("NCU"), "ncu")
        self.assertEqual(n("CCF"), "ccf")
        self.assertFalse(_normalized_match("UPI", "NCU"))
        self.assertFalse(_normalized_match("Mesh/Fabric", "NCU"))
        self.assertFalse(_normalized_match("RAS", "CCF"))
        self.assertEqual(n("MSE"), "mse")
        self.assertEqual(n("UPI Initialization"), "upi")
        self.assertTrue(_normalized_match("UPI", "UPI Initialization"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
