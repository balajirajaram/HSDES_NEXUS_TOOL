"""Bank-map provenance lock: no silent cross-platform fallback, every map carries provenance."""
import json
import unittest
from pathlib import Path

from app.decoders.bank_map import bank_component, map_provenance
from app.log_triage import _extract_evidence

ROOT = Path(__file__).resolve().parents[1]
FATAL = "0xBA00000000400405"


def _rec(bank, status=FATAL, mcacod=0x405, mscod=0x40):
    return {"bank": bank, "status": status, "mcacod": mcacod, "mscod": mscod, "matches": [], "context": ""}


class TestBankMapProvenanceLock(unittest.TestCase):
    def test_every_platform_map_has_provenance(self):
        for product, expected_file in (("GNR", "bank_mapping_gnr.json"), ("SRF", "bank_mapping_srf.json"),
                                       ("CWF", "bank_mapping_cwf.json"), ("DMR", "bank_mapping.json"),
                                       ("SPR", "bank_mapping_spr.json")):
            with self.subTest(product=product):
                prov = map_provenance(product)
                self.assertTrue(prov["file"].endswith(expected_file))
                self.assertTrue(prov["source"], f"{product} map has no source")
                self.assertFalse(prov["cross_platform_fallback"])
                self.assertEqual(prov["authoritative_for"], product)

    def test_spr_map_marks_rev_2_4_reverification(self):
        meta = json.loads((ROOT / "app/decoders/bank_mapping_spr.json").read_text(encoding="utf-8"))["_meta"]
        self.assertEqual(meta["revision_inspected"].split()[0], "0.9")
        self.assertTrue(meta["revision_requested"].startswith("2.4"))
        self.assertTrue(meta["reverification_required"])
        prov = map_provenance("SPR")
        self.assertTrue(prov["reverification_required"])
        self.assertEqual(prov["revision"].split()[0], "0.9")

    def test_unknown_or_unmapped_platform_is_flagged_not_silently_mapped(self):
        for product in ("", "EMR", "ICX", "Emerald Rapids"):
            with self.subTest(product=product):
                prov = map_provenance(product)
                self.assertTrue(prov["cross_platform_fallback"])
                self.assertEqual(prov["state"], "PLATFORM_BANK_MAP_UNVERIFIED")

    def test_fallback_never_yields_a_deterministic_owner(self):
        recs = [_rec(5), _rec(5)]
        ev = _extract_evidence("", recs, [], None, [], product="EMR")
        self.assertNotIn("bank_units", ev)
        self.assertEqual(ev["mc_status"]["bank"], "5")
        self.assertEqual(ev["mc_status"]["bank_unit"], "")
        self.assertEqual(ev["bank_map_state"]["state"], "PLATFORM_BANK_MAP_UNVERIFIED")
        self.assertEqual(ev["bank_map_state"]["banks"], ["5"])
        # A verified platform still maps the same bank.
        ev = _extract_evidence("", recs, [], None, [], product="SPR")
        self.assertEqual(ev["mc_status"]["bank_unit"], "UPI (CPU Uncore)")
        self.assertEqual(ev["bank_map_source"]["document_number"], "611488")
        # DMR itself is not a fallback.
        self.assertIsNotNone(bank_component("5", "DMR"))
        self.assertFalse(map_provenance("Diamond Rapids")["cross_platform_fallback"])


if __name__ == "__main__":
    unittest.main()
