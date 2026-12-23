"""Tests for the real-HSDES-export CSV parser and Phoenix tag metadata."""
import unittest

from app.hsdes_csv import extract_hsd_id, parse_phoenix_tag, parse_hsdes_csv
from app.node_triage import (
    classify_failure,
    classify_failure_from_tag,
    should_skip_ssh_for_tag,
)

HYPERLINK = '=HYPERLINK("https://hsdes.intel.com/resource/14027037669","14027037669")'
# Same formula as it appears CSV-escaped inside a quoted cell (inner quotes doubled).
HYPERLINK_CELL = '"=HYPERLINK(""https://hsdes.intel.com/resource/14027037669"",""14027037669"")"'

TAG = ("domain/Cluster,Cluster/MCE Without Reboot,"
       "Cluster_Timestamp/2026-04-01 03:07:33.872000,"
       "Cluster_Content/idle_no_indicators,Cluster/Automation_Framework,"
       "Cluster_Pipeline/UPLR3-DIMM-QUAL-RC32-IO1,"
       "Cluster_ElasticIndex/sol_raw,Cluster_NodeType/lost,cluster_bhs_memory")


class TestIdExtraction(unittest.TestCase):
    def test_hyperlink_last_quoted_value(self):
        self.assertEqual(extract_hsd_id(HYPERLINK), "14027037669")

    def test_plain_numeric_no_regression(self):
        self.assertEqual(extract_hsd_id("14027037669"), "14027037669")

    def test_url_form(self):
        self.assertEqual(
            extract_hsd_id("https://hsdes.intel.com/resource/14028205018"),
            "14028205018")

    def test_unparseable_returns_none(self):
        self.assertIsNone(extract_hsd_id("N/A"))
        self.assertIsNone(extract_hsd_id(""))


class TestTagParsing(unittest.TestCase):
    def test_tag_parsed_into_multiple_fields(self):
        parsed = parse_phoenix_tag(TAG)
        self.assertEqual(parsed["failure_type"], "MCE Without Reboot")
        self.assertEqual(parsed["triggering_workload"], "idle_no_indicators")
        self.assertEqual(parsed["available_log_index"], "sol_raw")
        self.assertEqual(parsed["node_state"], "lost")
        self.assertEqual(parsed["test_pipeline"], "UPLR3-DIMM-QUAL-RC32-IO1")
        self.assertTrue(parsed["node_marked_lost"])


class TestCsvParsing(unittest.TestCase):
    def test_hyperlink_and_tag_row(self):
        text = (
            '"id","title","tag","submitted_date"\n'
            f'{HYPERLINK_CELL},"Kernel oops","{TAG}",'
            '"=TEXT(""2026-02-11 08:54:37"", ""yyyy-mm-dd h:mm:ss"")"\n'
        )
        result = parse_hsdes_csv(text)
        self.assertEqual(result["rejected"], [])
        self.assertEqual(len(result["records"]), 1)
        record = result["records"][0]
        self.assertEqual(record["hsd_id"], "14027037669")
        self.assertEqual(record["tag_metadata"]["failure_type"],
                         "MCE Without Reboot")
        self.assertNotIn("submitted_date", record)

    def test_unparseable_row_flagged_and_run_continues(self):
        text = (
            '"id","title"\n'
            '"not-an-id","broken row"\n'
            f'{HYPERLINK_CELL},"good row"\n'
        )
        result = parse_hsdes_csv(text)
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(len(result["rejected"]), 1)
        self.assertEqual(result["rejected"][0]["row"], 2)
        self.assertIn("not-an-id", result["rejected"][0]["raw"])


class TestTagDrivenBehavior(unittest.TestCase):
    def test_kernel_panic_tag_selects_profile_without_title(self):
        self.assertEqual(
            classify_failure("some unrelated title", failure_type="Kernel Panic"),
            ["kernel_panic"])
        self.assertEqual(classify_failure_from_tag("Kernel Panic"),
                         ["kernel_panic"])

    def test_node_lost_tag_skips_ssh(self):
        parsed = parse_phoenix_tag(TAG)
        skip, reason = should_skip_ssh_for_tag(parsed)
        self.assertTrue(skip)
        self.assertEqual(reason, "node_marked_lost_in_tag")

    def test_healthy_node_does_not_skip_ssh(self):
        parsed = parse_phoenix_tag("Cluster/Kernel Panic,Cluster_NodeType/ready")
        skip, _ = should_skip_ssh_for_tag(parsed)
        self.assertFalse(skip)


if __name__ == "__main__":
    unittest.main()
