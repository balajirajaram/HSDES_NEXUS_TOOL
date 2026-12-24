"""Primary MCA record selection must be evidence-ranked and never fabricate a bank."""
import unittest

from app.log_triage import _extract_evidence


def _rec(bank, status, mcacod, mscod, matches=None):
    return {"bank": bank, "status": status, "mcacod": mcacod, "mscod": mscod,
            "matches": matches or [], "context": f"bank {bank} {status}"}


FATAL = 0xBA00000000400405      # VAL UC EN MISCV PCC
UC_ONLY = 0xA000000000400405    # VAL UC, no PCC
CORRECTED = 0x8800000000400405  # VAL only


class TestPrimaryBankSelection(unittest.TestCase):
    def test_equally_ranked_distinct_fatal_banks_are_not_established(self):
        recs = [_rec(8, f"0x{FATAL:016X}", 0x405, 0x40),
                _rec(3, f"0x{FATAL ^ 0x0800000000000000:016X}", 0x405, 0x40,
                     matches=[{"decode": "SQDB parity"}]),
                _rec(7, f"0x{FATAL:016X}", 0x405, 0x40)]
        ev = _extract_evidence("", recs, [], None, [], product="SPR")
        state = ev.get("primary_bank_state") or {}
        self.assertEqual(state.get("state"), "PRIMARY_BANK_NOT_ESTABLISHED")
        self.assertEqual(sorted(state.get("candidate_banks") or []), ["3", "7", "8"])
        self.assertIsNone(ev["mc_status"].get("bank"))
        self.assertEqual(ev["mc_status"].get("bank_unit"), "")
        # Shared codes are still reported because every candidate agrees on them.
        self.assertEqual(ev["mc_status"].get("mcacod"), "0x0405")

    def test_db_match_or_record_order_does_not_break_a_tie(self):
        recs = [_rec(6, f"0x{FATAL:016X}", 0x402, 0x80, matches=[{"decode": "x"}]),
                _rec(0, f"0x{FATAL:016X}", 0x4, 0x401)]
        ev = _extract_evidence("", recs, [], None, [], product="GNR")
        self.assertEqual((ev.get("primary_bank_state") or {}).get("state"), "PRIMARY_BANK_NOT_ESTABLISHED")
        recs.reverse()
        ev = _extract_evidence("", recs, [], None, [], product="GNR")
        self.assertEqual((ev.get("primary_bank_state") or {}).get("state"), "PRIMARY_BANK_NOT_ESTABLISHED")

    def test_severity_breaks_a_tie_between_banks(self):
        recs = [_rec(4, f"0x{CORRECTED:016X}", 0x40C, 0x2),
                _rec(0, f"0x{FATAL:016X}", 0x4, 0x401)]
        ev = _extract_evidence("", recs, [], None, [], product="GNR")
        self.assertEqual(ev["mc_status"]["bank"], "0")
        self.assertEqual((ev.get("primary_bank_state") or {}).get("state"), "PRIMARY_BANK_ESTABLISHED")

    def test_explicit_first_error_source_breaks_a_tie(self):
        recs = [_rec(6, f"0x{FATAL:016X}", 0x402, 0x80),
                _rec(0, f"0x{FATAL:016X}", 0x4, 0x401)]
        ierr = [{"source_unit": "IFU", "note": "first error"}]
        ev = _extract_evidence("", recs, [], None, ierr, product="GNR")
        self.assertEqual(ev["mc_status"]["bank"], "0")
        self.assertEqual((ev.get("primary_bank_state") or {}).get("reason"), "first_error_source_matches_bank_unit")

    def test_core_register_path_first_error_selects_the_core_candidate(self):
        recs = [_rec(6, f"0x{FATAL:016X}", 0x402, 0x80),
                _rec(4, f"0x{FATAL:016X}", 0x40C, 0x2),
                _rec(0, f"0x{FATAL:016X}", 0x4, 0x401)]
        ierr = [{"source_unit": "compute0:core_coregp.0.cpucore.54",
                 "note": "Ierr logged from compute0:core_coregp.0.cpucore.54"}]
        ev = _extract_evidence("", recs, [], None, ierr, product="SRF")
        self.assertEqual(ev["mc_status"]["bank"], "0")
        self.assertEqual(ev["mc_status"]["bank_unit"], "IFU (Core)")
        # An uncore first-error source must not pick the core bank.
        ierr = [{"source_unit": "UBOX", "note": "first error"}]
        ev = _extract_evidence("", recs, [], None, ierr, product="SRF")
        self.assertEqual(ev["mc_status"]["bank"], "4")

    def test_single_bank_with_many_records_is_established(self):
        recs = [_rec(5, f"0x{FATAL:016X}", 0xE0F, 0x13), _rec(5, f"0x{UC_ONLY:016X}", 0xE0F, 0x13)]
        ev = _extract_evidence("", recs, [], None, [], product="GNR")
        self.assertEqual(ev["mc_status"]["bank"], "5")
        self.assertEqual((ev.get("primary_bank_state") or {}).get("state"), "PRIMARY_BANK_ESTABLISHED")


if __name__ == "__main__":
    unittest.main()
