"""RC2 P0-5: platform routing. A family-level name never silently selects a sibling's bank map."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.decoders.bank_map import bank_component, bank_label, map_provenance  # noqa: E402
from platform_taxonomy import normalize_platform, normalize_platform_detail  # noqa: E402

# Sanitized shape of the 16031734105 routing inputs (no host / ticket content).
CANARY_FAMILY = "Birch Stream Platform"
CANARY_TITLE = "[Cluster][CWF_AP B0][node][2S][BKC]"


class TestPlatformRouting(unittest.TestCase):

    def test_cwf_ap_title_beats_longer_family_name(self):
        # Root cause of the canary: the 21-character family alias outranked 'CWF_AP'.
        blob = " ".join([CANARY_FAMILY, CANARY_TITLE])
        self.assertEqual(normalize_platform(blob), "CWF")
        self.assertEqual(normalize_platform_detail(blob)["state"], "RESOLVED")

    def test_family_name_alone_is_flagged_ambiguous(self):
        detail = normalize_platform_detail(CANARY_FAMILY)
        self.assertEqual(detail["state"], "AMBIGUOUS_FAMILY")
        self.assertIn("GNR", detail["candidates"])
        self.assertGreater(len(detail["candidates"]), 1)
        # Back-compat: the taxonomy's declared owner is still returned by normalize_platform,
        # but the analyzer treats the ambiguity as an unverified bank map (see below).
        self.assertEqual(normalize_platform(CANARY_FAMILY), "GNR")

    def test_analyzer_helper_reports_ambiguity_only_for_family_only_text(self):
        from app.analyzer import _platform_family_ambiguous
        self.assertTrue(_platform_family_ambiguous(CANARY_FAMILY))
        self.assertFalse(_platform_family_ambiguous(" ".join([CANARY_FAMILY, CANARY_TITLE])))
        self.assertFalse(_platform_family_ambiguous("[GNR] machine check"))
        self.assertFalse(_platform_family_ambiguous("no platform here"))

    def test_specific_platforms_still_resolve(self):
        self.assertEqual(normalize_platform("[GNR] machine check"), "GNR")
        self.assertEqual(normalize_platform("Granite Rapids failure"), "GNR")
        self.assertEqual(normalize_platform("[SRF] hang"), "SRF")
        self.assertEqual(normalize_platform("Sapphire Rapids"), "SPR")
        self.assertEqual(normalize_platform("Birch Stream Platform GNR bug"), "GNR")

    def test_unknown_text(self):
        self.assertEqual(normalize_platform_detail("nothing here")["state"], "UNKNOWN")

    def test_bank_map_uses_cwf_map_when_unambiguous(self):
        self.assertEqual(map_provenance("CWF")["file"], "app/decoders/bank_mapping_cwf.json")
        self.assertFalse(map_provenance("CWF")["cross_platform_fallback"])
        self.assertEqual(map_provenance("Birch Stream Platform CWF_AP")["file"],
                         "app/decoders/bank_mapping_cwf.json")
        self.assertEqual(bank_component("4", "CWF")["component"], "Ubox")

    def test_family_name_alone_selects_no_map(self):
        prov = map_provenance(CANARY_FAMILY)
        self.assertTrue(prov["cross_platform_fallback"])
        self.assertEqual(prov["state"], "PLATFORM_BANK_MAP_UNVERIFIED")

    def test_ambiguous_multi_family_is_unverified_with_no_silent_gnr_or_dmr(self):
        for product in ("GNR CWF", "CWF SRF", "GNR CWF DMR"):
            prov = map_provenance(product)
            self.assertEqual(prov["state"], "PLATFORM_BANK_MAP_UNVERIFIED", product)
            self.assertIsNone(bank_component("7", product), product)
            self.assertEqual(bank_label("7", product), "", product)

    def test_unknown_platform_is_unverified(self):
        self.assertEqual(map_provenance("")["state"], "PLATFORM_BANK_MAP_UNVERIFIED")

    def test_known_maps_unchanged(self):
        self.assertEqual(bank_component("7", "GNR")["component"], "CHA")
        self.assertEqual(bank_component("7", "SRF")["component"], "CHA")
        self.assertEqual(bank_component("5", "DMR")["component"], "NCU")
        self.assertFalse(map_provenance("Diamond Rapids")["cross_platform_fallback"])


if __name__ == "__main__":
    unittest.main()
