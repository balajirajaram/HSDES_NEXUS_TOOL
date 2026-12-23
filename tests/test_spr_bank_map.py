"""SPR bank map must come from the SPR EDS (Doc 611488), never from the DMR fallback."""
import json
import unittest
from pathlib import Path

from app.decoders.bank_map import bank_component, bank_label

ROOT = Path(__file__).resolve().parents[1]


class TestSprBankMap(unittest.TestCase):
    def test_spr_banks_resolve_per_eds_table_107(self):
        expected = {
            "0": "IFU", "1": "DCU", "2": "DTLB", "3": "MLC", "4": "PCU", "5": "UPI",
            "6": "UBOX", "7": "MDF", "8": "MDF", "9": "CHA", "10": "CHA", "11": "CHA",
            "12": "M2Mem", "13": "IMC0_Ch0", "20": "IMC3-Ch1", "30": "HBM-M2m",
        }
        for bank, component in expected.items():
            with self.subTest(bank=bank):
                info = bank_component(bank, "SPR")
                self.assertIsNotNone(info, f"SPR bank {bank} unmapped")
                self.assertEqual(info["component"], component)
                self.assertIn("611488", info["source"])
        self.assertIsNone(bank_component("29", "SPR"))  # "Not used" in Table 107

    def test_spr_does_not_inherit_dmr_labels(self):
        # DMR map says 5=NCU, 6=CCF, 7=D2D, 12=HA/MVF; none of these is an SPR unit.
        for bank, dmr_label in (("5", "NCU"), ("6", "CCF"), ("7", "D2D"), ("12", "HA/MVF")):
            with self.subTest(bank=bank):
                self.assertNotEqual(bank_component(bank, "SPR")["component"], dmr_label)
        for alias in ("SPR", "Sapphire Rapids", "[EGS SPR-D0]", "Eagle Stream"):
            self.assertEqual(bank_component("5", alias)["component"], "UPI", alias)

    def test_spr_labels_carry_core_category_and_merged_flags(self):
        self.assertEqual(bank_label("3", "SPR"), "MLC (Core)")
        self.assertEqual(bank_label("5", "SPR"), "UPI (CPU Uncore)")
        self.assertTrue(bank_component("7", "SPR")["merged"])
        self.assertTrue(bank_component("9", "SPR")["merged"])
        self.assertFalse(bank_component("5", "SPR")["merged"])
        self.assertEqual(bank_component("5", "SPR")["eds_name"], "Intel UPI0")

    def test_spr_map_file_has_exact_provenance(self):
        meta = json.loads((ROOT / "app/decoders/bank_mapping_spr.json").read_text(encoding="utf-8"))["_meta"]
        self.assertEqual(meta["document_number"], "611488")
        self.assertIn("Table 107", meta["table"])
        self.assertTrue(meta["revision_inspected"])
        self.assertIn("sha256", meta)

    def test_other_platform_maps_unchanged(self):
        self.assertEqual(bank_component("5", "DMR")["component"], "NCU")
        self.assertEqual(bank_component("7", "GNR")["component"], "CHA")
        self.assertEqual(bank_component("7", "SRF")["component"], "CHA")
        self.assertEqual(bank_component("4", "CWF")["component"], "Ubox")


if __name__ == "__main__":
    unittest.main()
