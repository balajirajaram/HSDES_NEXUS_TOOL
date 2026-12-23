import unittest

from app.evidence_triage import build_artifact_lifecycle, build_evidence_plan, render_evidence_plan
from tools.bulk_query_analysis import QUEUE_FIELDS, _row_from_result


class TestEvidenceTriage(unittest.TestCase):
    def test_kernel_panic_lost_node_has_collection_plan(self):
        plan = build_evidence_plan({"tag_metadata": {"failure_type": "Kernel Panic", "node_state": "lost"}}, 0, 0)
        self.assertEqual(plan["failure_type"], "Kernel Panic")
        self.assertEqual(plan["failure_type_source"], "Phoenix tag")
        self.assertTrue(plan["rca_blocked"])
        self.assertTrue(any("journalctl -k" in item for item in plan["suggested_commands"]))
        self.assertIn("unavailable", plan["suggested_next_collection"].lower())
        self.assertIn("Prioritize persisted evidence", plan["suggested_next_collection"])
        self.assertTrue(all(command.startswith("Run after node recovery:")
                    for command in plan["suggested_commands"]))
        self.assertIn("RCA Block Reason: missing required evidence", render_evidence_plan(plan))

    def test_mce_and_upi_requirements_are_different(self):
        mce = build_evidence_plan({"tag_metadata": {"failure_type": "MCE Without Reboot"}}, 0, 0)
        upi = build_evidence_plan({"tag_metadata": {"failure_type": "UPI"}}, 0, 0)
        self.assertTrue(any("MCA_RAS" in item for item in mce["required_artifacts"]))
        self.assertIn("MC_ADDR", mce["required_artifacts"])
        self.assertTrue(any("UPI_FABRIC" in item for item in upi["required_artifacts"]))
        self.assertIn("UPI counters", upi["required_artifacts"])

    def test_bulk_queue_has_evidence_columns(self):
        for field in ("rca_block_reason", "missing_artifacts", "required_artifacts", "suggested_commands", "workload", "available_evidence", "artifact_lifecycle", "persisted_retrieval_state", "downloaded_artifacts", "failed_artifacts", "analyzed_artifacts", "evidence_found_artifacts"):
            self.assertIn(field, QUEUE_FIELDS)

    def test_artifact_lifecycle_states_and_summary(self):
        lifecycle = build_artifact_lifecycle({"tag_metadata": {"available_log_index": "sol"}}, 0, 1, 0)
        self.assertEqual(lifecycle[0]["state"], "ADVERTISED_ONLY")
        self.assertEqual(lifecycle[1]["state"], "DOWNLOAD_FAILED")
        self.assertEqual(build_artifact_lifecycle({}, 0, 0, 0)[0]["state"], "NOT_AVAILABLE")
        analyzed = build_artifact_lifecycle({}, 0, 1, 1)
        self.assertEqual(analyzed[0]["state"], "ANALYZED_NO_RELEVANT_EVIDENCE")
        found = build_artifact_lifecycle({}, 25, 1, 1)
        self.assertEqual(found[0]["state"], "ANALYZED_EVIDENCE_FOUND")
        overrides = build_artifact_lifecycle({}, 0, 0, 0, [
            {"artifact": "eventlog", "source": "attachment", "state": "EMPTY"},
            {"artifact": "pipeline", "source": "archive", "state": "UNSUPPORTED"},
        ])
        self.assertEqual([item["state"] for item in overrides], ["NOT_AVAILABLE", "EMPTY", "UNSUPPORTED"])

    def test_retrieval_status_is_preserved_in_plan(self):
        plan = build_evidence_plan({}, 0, 1, 0, artifact_retrieval=[
            {"artifact": "crashdump", "source": "HSDES attachment", "status": "DOWNLOAD_FAILED", "details": "timeout"}
        ])
        self.assertEqual(plan["artifact_lifecycle"][-1]["state"], "DOWNLOAD_FAILED")
        self.assertIn("HSDES attachment", plan["failed_artifacts"])

    def test_lifecycle_progression_records_download_and_analysis(self):
        downloaded = build_evidence_plan({}, 0, 0, 0, artifact_retrieval=[
            {"artifact": "crashdump", "source": "HSDES", "state": "DOWNLOADED"}
        ])
        analyzed = build_evidence_plan({}, 25, 0, 0, artifact_retrieval=[
            {"artifact": "crashdump", "source": "HSDES", "state": "ANALYZED_EVIDENCE_FOUND"}
        ])
        self.assertEqual(downloaded["artifact_lifecycle"][-1]["state"], "DOWNLOADED")
        self.assertEqual(analyzed["artifact_lifecycle"][-1]["state"], "ANALYZED_EVIDENCE_FOUND")
        self.assertIn("crashdump", analyzed["evidence_found_artifacts"])

    def test_persisted_log_index_replaces_generic_missing_log_row(self):
        lifecycle = build_artifact_lifecycle(
            {"tag_metadata": {"available_log_index": "sol"}}, 0, 0, 0,
            [{"artifact": "SOL", "source": "Kibana SOL", "state": "ADVERTISED_ONLY"}],
        )
        self.assertEqual(lifecycle, [
            {"artifact": "SOL", "source": "Kibana SOL", "state": "ADVERTISED_ONLY", "details": ""}
        ])

    def test_log_extractor_header_only_summary_reports_retrieval_without_evidence(self):
        plan = build_evidence_plan({}, 0, 0, 0, artifact_retrieval=[{
            "source": "LOG_EXTRACTOR",
            "artifact": "LOG_EXTRACTOR",
            "state": "ANALYZED_NO_RELEVANT_EVIDENCE",
            "evidence_found": False,
            "extracted_files": [
                {"file": "bmc-eventlog.txt"},
                {"file": "bmc-journal.txt"},
                {"file": "bmc-raw-serial-console.txt"},
                {"file": "bmc-serial-console.txt"},
                {"file": "operating-system.txt"},
            ],
        }])
        self.assertEqual(plan["downloaded_artifacts"], "LOG_EXTRACTOR ZIP")
        self.assertIn("bmc-eventlog.txt", plan["analyzed_artifacts"])
        self.assertEqual(plan["evidence_found_artifacts"], "")
        self.assertIn("No meaningful records", plan["retrieval_explanation"])

    def test_bulk_row_marks_missing_evidence_for_review(self):
        result = {"report_markdown": "## RCA Scorecard\n**RCA completeness: 0%**",
                  "target": {"tag_metadata": {"failure_type": "Kernel Panic", "node_state": "lost"}},
                  "log_findings": {}, "family": "GNR", "attachments": []}
        row = _row_from_result("1", result, "", record=result["target"])
        self.assertEqual(row["verdict"], "RCA Blocked")
        self.assertIn("missing required evidence", row["review_reason"])
        self.assertTrue(row["required_artifacts"])


if __name__ == "__main__":
    unittest.main()