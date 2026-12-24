#!/usr/bin/env python3
"""Phase 2 (ledger integrity): invariants over the finalization failure ledger.

Validates the generated CSV: exactly 48 rows, one known primary category per row,
required fields present, and summary denominators reconcile. Deterministic; reads
the committed artifact (regenerate via `python -m tools.build_failure_ledger`).

Run: python -m unittest tests.test_failure_ledger_invariants
"""

import csv
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.build_failure_ledger import FIELDS, _PRIMARY_CATEGORIES  # noqa: E402

CSV_PATH = ROOT / "audit_outputs" / "finalization_failure_ledger.csv"


@unittest.skipUnless(CSV_PATH.exists(), "ledger CSV not generated")
class TestLedgerInvariants(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with CSV_PATH.open(encoding="utf-8") as handle:
            cls.rows = list(csv.DictReader(handle))

    def test_exactly_48_rows(self):
        self.assertEqual(len(self.rows), 48)

    def test_all_required_fields_present(self):
        for row in self.rows:
            for field in FIELDS:
                self.assertIn(field, row)

    def test_one_known_primary_category_per_row(self):
        for row in self.rows:
            self.assertIn(row["failure_category"], _PRIMARY_CATEGORIES)

    def test_category_counts_sum_to_48(self):
        counts = Counter(r["failure_category"] for r in self.rows)
        self.assertEqual(sum(counts.values()), 48)

    def test_denominators_reconcile(self):
        actionable = [r for r in self.rows if r["named_owner"] == "True"]
        norm_ok = sum(1 for r in actionable if r["normalized_owner_match"] == "True")
        norm_wrong = sum(1 for r in actionable if r["normalized_owner_match"] == "False")
        strict_ok = sum(1 for r in actionable if r["strict_owner_match"] == "True")
        strict_wrong = sum(1 for r in actionable if r["strict_owner_match"] == "False")
        # actionable = named owner; every actionable owner is labeled here.
        self.assertEqual(norm_ok + norm_wrong, len(actionable))
        self.assertEqual(strict_ok + strict_wrong, len(actionable))
        # Normalized correct must be >= strict correct (normalization is a superset).
        self.assertGreaterEqual(norm_ok, strict_ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
