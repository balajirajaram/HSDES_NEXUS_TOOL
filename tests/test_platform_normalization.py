import unittest

from app.cluster_log_extractor import resolve_cluster
from app.products import PLATFORM_TAXONOMY, normalize_platform


class PlatformNormalizationTests(unittest.TestCase):
    def test_every_taxonomy_alias_resolves(self):
        for expected, entry in PLATFORM_TAXONOMY.items():
            values = [entry["official_name"], *(entry.get("codenames") or []), *(entry.get("aliases") or [])]
            for value in values:
                with self.subTest(value=value, expected=expected):
                    self.assertEqual(normalize_platform(value), expected)

    def test_longest_match_and_historical_variants(self):
        cases = {
            "Granite Rapids / Birch Stream Platform": "GNR",
            "[Cluster][FLEX GNR_AP B3]": "GNR",
            "[Cluster][FLEX GNR_SP B0]": "GNR",
            "[Cluster][FLEX SRF_SP C0]": "SRF",
            "[Cluster][CTRLS CWF_AP B0]": "CWF",
            "Clearwater Forest-AP-XDCC": "CWF",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_platform(value), expected)

    def test_historical_platform_strings_regression_corpus(self):
        historical = {
            "[Cluster][FLEX GNR_AP B3]": "GNR",
            "[Cluster][FLEX GNR_SP B0]": "GNR",
            "Granite Rapids-AP-UCC-X3": "GNR",
            "[Cluster][FLEX SRF_AP C0]": "SRF",
            "[Cluster][FLEX SRF_SP C0]": "SRF",
            "Sierra Forest SP LCC": "SRF",
            "[Cluster][CTRLS CWF_AP B0]": "CWF",
            "Clearwater Forest-AP-XDCC": "CWF",
            "Diamond Rapids": "DMR",
            "DMR": "DMR",
            "Coral Rapids": "COR",
            "COR": "COR",
        }
        for value, expected in historical.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_platform(value), expected)

        # SPR is now a recognised platform (EDS Doc 611488 bank map); no cluster is assigned.
        for spr in ("Eagle Stream", "SPR", "[EGS SPR-D0] [Cluster]", "Sapphire Rapids"):
            with self.subTest(value=spr):
                self.assertEqual(normalize_platform(spr), "SPR")
        self.assertEqual(resolve_cluster("Sapphire Rapids"), "")

        for unsupported in ("Mountain Stream", "EMR", "ICX", "CLX"):
            with self.subTest(value=unsupported):
                self.assertIsNone(normalize_platform(unsupported))

    def test_register_field_names_do_not_name_a_platform(self):
        # 'COR' inside bios_kti_err_misc__COR_ERR / 'Multiple ERR_COR Received' is a field, not Coral Rapids.
        self.assertIsNone(normalize_platform("rbfield__bios_kti_err_misc__COR_ERR rbfield__bios_kti_err_st_"))
        self.assertEqual(normalize_platform("[Cluster][GDC SPR E3] ... bios_kti_err_misc__COR_ERR ..."), "SPR")
        self.assertEqual(normalize_platform("[Cluster][EGS SPR A2/B0] mcer (01:01) -- Multiple ERR_COR Received"), "SPR")
        self.assertEqual(normalize_platform("Coral Rapids COR bring-up"), "COR")

    def test_cluster_mapping(self):
        self.assertEqual(resolve_cluster("Granite Rapids / Birch Stream Platform"), "CtrlS1")
        self.assertEqual(resolve_cluster("GNR_AP"), "CtrlS1")
        self.assertEqual(resolve_cluster("Sierra Forest"), "CtrlS1")
        self.assertEqual(resolve_cluster("Clearwater Forest"), "cwf")

    def test_unknown_platform_remains_unsupported(self):
        self.assertIsNone(normalize_platform("Unknown Experimental Platform"))
        self.assertIsNone(normalize_platform("GNRX platform"))
        self.assertEqual(resolve_cluster("Unknown Experimental Platform"), "")


if __name__ == "__main__":
    unittest.main()