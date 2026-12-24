"""Two-day sprint: reusable-skill adapter safety + behavior tests."""
import inspect
import unittest

from app import skill_adapters as sa
from app.config import Config


class TestFeatureFlagsDefaultOff(unittest.TestCase):
    def test_all_flags_default_off(self):
        self.assertFalse(Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH)
        self.assertFalse(Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER)
        self.assertFalse(Config.NEXUS_ENABLE_BIOS_POST_DECODER)

    def test_disabled_adapters_return_not_configured(self):
        self.assertEqual(sa.targeted_log_search("x", "y", enabled=False).execution_status, sa.NOT_CONFIGURED)
        self.assertEqual(sa.external_crash_parser("x", enabled=False).execution_status, sa.NOT_CONFIGURED)
        self.assertEqual(sa.bios_post_decoder("0x00", enabled=False).execution_status, sa.NOT_CONFIGURED)

    def test_status_report_has_no_credentials(self):
        s = str(sa.adapter_status()).lower()
        for secret in ("token", "password", "bearer", "cookie"):
            self.assertNotIn(secret, s)


class TestTargetedLogSearch(unittest.TestCase):
    LOG = "boot start\nMCA bank 20 status 0x90\nidle\nMCA bank 20 again\n"

    def test_match_has_source_locator(self):
        r = sa.targeted_log_search(r"mca bank 20", self.LOG, enabled=True)
        self.assertEqual(r.execution_status, sa.SUCCESS)
        self.assertTrue(r.evidence_records)
        self.assertIn("source_line", r.evidence_records[0])
        self.assertIsInstance(r.evidence_records[0]["source_line"], int)

    def test_no_match_reports_window_not_no_error(self):
        r = sa.targeted_log_search(r"this_never_matches", self.LOG, enabled=True)
        self.assertIn("NO_MATCH_IN_RETRIEVED_WINDOW", r.warnings)
        self.assertNotIn("NO_ERROR", str(r.warnings).upper().replace("NO_MATCH", ""))

    def test_bounded_and_partial_marked(self):
        r = sa.targeted_log_search(r"x", "x\n" * 100, enabled=True, max_hits=5)
        self.assertTrue(r.partial)
        self.assertEqual(len(r.evidence_records), 5)

    def test_secret_scrubbed(self):
        r = sa.targeted_log_search(r"authorization", "Authorization: Bearer SECRETXYZ\n", enabled=True)
        self.assertNotIn("SECRETXYZ", str(r.to_dict()))

    def test_bad_query_fails_closed(self):
        r = sa.targeted_log_search(r"(unclosed", "abc", enabled=True)
        self.assertEqual(r.execution_status, sa.FAILED)


class TestExternalCrashParser(unittest.TestCase):
    def test_extracts_bank_with_provenance(self):
        r = sa.external_crash_parser("MCA Bank 20 Status=0x9000000000000090", "synthetic", enabled=True)
        self.assertIn(r.execution_status, (sa.SUCCESS, sa.PARTIAL))
        if r.execution_status == sa.SUCCESS:
            self.assertTrue(r.evidence_records)
            self.assertEqual(r.evidence_records[0]["parser"], "bugscout.crashdump_router")

    def test_malformed_input_does_not_crash(self):
        r = sa.external_crash_parser("", "empty", enabled=True)
        self.assertIn(r.execution_status, (sa.PARTIAL, sa.SUCCESS, sa.FAILED))

    def test_parser_never_infers_owner_or_confidence(self):
        r = sa.external_crash_parser("MCA Bank 20 Status=0x90", enabled=True)
        d = r.to_dict()
        self.assertNotIn("owner", str(d).lower().split("owner inference")[0] if "owner inference" in str(d).lower() else str(d).lower())
        self.assertNotIn("confidence_value", d)  # no numeric RCA confidence field
        self.assertIn(r.evidence_class, (sa.DERIVED_FROM_MACHINE_EVIDENCE, sa.UNKNOWN))


class TestBiosPostHeld(unittest.TestCase):
    def test_bios_post_access_unavailable_when_enabled(self):
        r = sa.bios_post_decoder("0x00", enabled=True)
        self.assertEqual(r.execution_status, sa.ACCESS_UNAVAILABLE)
        self.assertEqual(r.evidence_class, sa.DOMAIN_GUIDANCE)


class TestAdapterSafetySource(unittest.TestCase):
    def test_no_write_ssh_or_hsdes_in_adapters(self):
        src = inspect.getsource(sa)
        for forbidden in ("add_comment", "_put_json", "_post_json", "subprocess", "paramiko", "ssh ", "HSDES_WRITE"):
            self.assertNotIn(forbidden, src)

    def test_guidance_cannot_carry_numeric_confidence(self):
        # No adapter result exposes a numeric confidence anywhere.
        for r in (sa.bios_post_decoder("x", enabled=True),
                  sa.external_crash_parser("MCA Bank 1 Status=0x1", enabled=True),
                  sa.targeted_log_search("x", "x", enabled=True)):
            self.assertNotIn("confidence_value", r.to_dict())


if __name__ == "__main__":
    unittest.main()
