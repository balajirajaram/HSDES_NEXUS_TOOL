"""RC2 P0-6: MCA severity follows decoded MCi_STATUS bits (UC/PCC), not the first record."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.log_triage import classify_mca_status, triage_logs  # noqa: E402

CORRECTED = "8000000000000100"      # VAL only: corrected
UC_ONLY = "A000000000000402"        # VAL + UC (no PCC)
FATAL_UC_PCC = "BA0000004A000402"   # VAL + UC + EN + MISCV + PCC


def _hyp_text(decoded):
    return " ".join(h["text"] for h in decoded["hypotheses"])


class TestStatusBits(unittest.TestCase):

    def test_bits_drive_severity(self):
        self.assertEqual(classify_mca_status(int(CORRECTED, 16))["severity"], "CORRECTED")
        self.assertEqual(classify_mca_status(int(UC_ONLY, 16))["severity"], "UNCORRECTED")
        fatal = classify_mca_status(int(FATAL_UC_PCC, 16))
        self.assertEqual(fatal["severity"], "UNCORRECTED_FATAL")
        self.assertTrue(fatal["flags"]["UC"] and fatal["flags"]["PCC"])


class TestMechanismWording(unittest.TestCase):

    def test_leading_corrected_record_does_not_mask_later_fatal_uc_pcc(self):
        text = f"Bank 0: {CORRECTED}\nBank 6: {FATAL_UC_PCC}\n"
        decoded = triage_logs(text)
        self.assertIsNotNone(decoded)
        self.assertTrue(decoded["mca"]["uncorrected"])
        self.assertTrue(decoded["mca"]["fatal"])
        self.assertEqual(decoded["mca"]["severity"], "UNCORRECTED_FATAL")
        hyp = _hyp_text(decoded)
        self.assertNotIn("Corrected machine-check", hyp)
        self.assertIn("Uncorrected machine-check", hyp)
        self.assertIn("UC+PCC", hyp)
        self.assertEqual(decoded["top_severity"], "fatal")

    def test_fatal_first_still_fatal(self):
        decoded = triage_logs(f"Bank 6: {FATAL_UC_PCC}\nBank 0: {CORRECTED}\n")
        self.assertEqual(decoded["mca"]["severity"], "UNCORRECTED_FATAL")
        self.assertNotIn("Corrected machine-check", _hyp_text(decoded))

    def test_only_corrected_records_stay_corrected(self):
        decoded = triage_logs(f"Bank 0: {CORRECTED}\n")
        self.assertFalse(decoded["mca"]["uncorrected"])
        self.assertEqual(decoded["mca"]["severity"], "CORRECTED")
        self.assertIn("Corrected machine-check", _hyp_text(decoded))

    def test_uc_without_pcc_is_uncorrected_not_fatal(self):
        decoded = triage_logs(f"Bank 0: {CORRECTED}\nBank 4: {UC_ONLY}\n")
        self.assertTrue(decoded["mca"]["uncorrected"])
        self.assertFalse(decoded["mca"]["fatal"])
        self.assertEqual(decoded["mca"]["severity"], "UNCORRECTED")
        self.assertNotIn("Corrected machine-check", _hyp_text(decoded))


if __name__ == "__main__":
    unittest.main()
