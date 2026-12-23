"""PythonSV mca.errordump() rows carry the bank id explicitly; never infer it from context."""
import unittest

from app.log_triage import _decoders

_ERRORDUMP = """\
Bank 16 noise mentioned earlier in the ticket
|mcbank_name|mcbank_id|mcbank_index|regpath |mc_status |mc_ctl|mc_ctl2 |mc_addr|mc_misc|error_type|error_signal|desc |
| BUS |0 |0 |socket0.compute0.cpu.module54|0xb200000004010004|0x1de |0x540000001|0x0 |0x0 |UC |MSMI |BUS ERROR |
|MEC |3 |0 |socket0.cpu.module25.core1 |0xbd80000000070135|0x0 |0x0 |0x0 |0x0 |UC |MSMI |MEC ERROR |
|UBOX |4 |0 |socket0.io0.uncore.ubox.ncevents |0xfa0000000002040c|0x1f |0x0 |0x0 |0x0 |UC |MSMI |UBOX ERROR |
|PUNIT |6 |0 |socket0.io0.uncore.punit.ptpcfsms.ptpcfsms|0xb200000000800402|0x0 |0x0 |0x0 |0x0 |UC |MSMI |PUNIT ERROR |
"""


class TestErrordumpBankExtraction(unittest.TestCase):
    def test_bank_id_column_wins_over_context(self):
        dec = _decoders()["mca"]
        rows = {}
        for line in _ERRORDUMP.splitlines()[2:]:
            rows[line.split("|")[1].strip()] = dec._extract_bank(line)
        self.assertEqual(rows, {"BUS": 0, "MEC": 3, "UBOX": 4, "PUNIT": 6})

    def test_parse_log_assigns_row_bank_not_lookback_bank(self):
        dec = _decoders()["mca"]
        records = dec.parse_log(_ERRORDUMP)
        by_status = {r["status"].lower(): r["bank"] for r in records if r.get("status")}
        self.assertEqual(by_status.get("0xb200000004010004"), 0)
        self.assertEqual(by_status.get("0xbd80000000070135"), 3)
        self.assertEqual(by_status.get("0xb200000000800402"), 6)
        self.assertNotIn(16, by_status.values())

    def test_flattened_table_on_one_line_pairs_each_status_with_its_row_bank(self):
        dec = _decoders()["mca"]
        flat = "Bank 16 noise " + " ".join(_ERRORDUMP.splitlines()[1:])
        records = dec.parse_log(flat)
        by_status = {r["status"].lower(): r["bank"] for r in records if r.get("status")}
        self.assertEqual(by_status.get("0xb200000004010004"), 0)
        self.assertEqual(by_status.get("0xbd80000000070135"), 3)
        self.assertEqual(by_status.get("0xb200000000800402"), 6)
        self.assertNotIn(16, by_status.values())


if __name__ == "__main__":
    unittest.main()
