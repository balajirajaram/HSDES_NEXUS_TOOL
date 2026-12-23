import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from tools import bulk_query_analysis as bulk


class TestBulkQueryAnalysis(unittest.TestCase):
    def _records(self):
        return [{"id": str(index), "title": f"GNR ticket {index}"} for index in range(1, 6)]

    def _result(self, hsd_id):
        return {
            "family": "GNR",
            "target": {"title": f"GNR ticket {hsd_id}", "failure_mechanism": "MCA"},
            "report_markdown": (
                "## Engineer Verdict Audit\n"
                "- **Verdict type:** LIKELY ROOT CAUSE\n"
                "## Root-Cause Confidence\n"
                "- **Confidence:** 80%\n"
                "## RCA Scorecard\n"
                "**RCA completeness: 80%**\n"
            ),
        }

    def test_five_ids_create_queue_and_summary_with_one_failure(self):
        async def exporter(**_kwargs):
            return self._records()

        async def analyzer(hsd_id, *_args, **_kwargs):
            if hsd_id == "3":
                raise RuntimeError("simulated analyzer failure")
            return self._result(hsd_id)

        ownership = {
            "owning_ip": "Core", "verdict": "LIKELY ROOT CAUSE", "confidence": 80,
            "contradiction": False, "decoder_state": "",
        }
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(bulk, "extract_ownership", return_value=ownership):
            result = asyncio.run(bulk.run_bulk(
                ["query-1"], 5, Path(tmp), exporter=exporter, analyzer=analyzer))
            rows = result["rows"]
            self.assertEqual(len(rows), 5)
            self.assertEqual(sum(row["status"] == "failed" for row in rows), 1)
            self.assertTrue(Path(result["queue_path"]).exists())
            self.assertTrue(Path(result["summary_path"]).exists())
            self.assertEqual(len(Path(result["queue_path"]).read_text(encoding="utf-8").splitlines()), 6)
            self.assertIn("Contradictions", Path(result["summary_path"]).read_text(encoding="utf-8"))

    def test_resume_skips_completed_ids(self):
        calls = []

        async def exporter(**_kwargs):
            return self._records()

        async def analyzer(hsd_id, *_args, **_kwargs):
            calls.append(hsd_id)
            return self._result(hsd_id)

        ownership = {
            "owning_ip": "Core", "verdict": "LIKELY ROOT CAUSE", "confidence": 80,
            "contradiction": False, "decoder_state": "",
        }
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(bulk, "extract_ownership", return_value=ownership):
            asyncio.run(bulk.run_bulk(["query-1"], 5, Path(tmp), exporter=exporter, analyzer=analyzer))
            first_calls = len(calls)
            asyncio.run(bulk.run_bulk(["query-1"], 5, Path(tmp), resume=True, exporter=exporter, analyzer=analyzer))
            self.assertEqual(first_calls, 5)
            self.assertEqual(len(calls), first_calls)

    def test_bulk_never_calls_update_hsd_report_even_when_writes_enabled(self):
        async def exporter(**_kwargs):
            return [{"id": "1"}]

        async def analyzer(_hsd_id, *_args, **_kwargs):
            return self._result("1")

        ownership = {
            "owning_ip": "Core", "verdict": "CONFIRMED ROOT CAUSE", "confidence": 90,
            "contradiction": False, "decoder_state": "",
        }
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(os.environ, {"HSDES_WRITE_ENABLED": "true"}), \
             patch.object(bulk, "extract_ownership", return_value=ownership), \
             patch("app.analyzer.update_hsd_report", new=AsyncMock()) as update:
            asyncio.run(bulk.run_bulk(["query-1"], 1, Path(tmp), exporter=exporter, analyzer=analyzer))
            update.assert_not_awaited()

    def test_contradiction_and_clean_high_confidence_review_priority(self):
        async def exporter(**_kwargs):
            return [{"id": "1"}, {"id": "2"}]

        async def analyzer(hsd_id, *_args, **_kwargs):
            return self._result(hsd_id)

        def ownership(result):
            return {
                "owning_ip": "Core", "verdict": "LIKELY ROOT CAUSE",
                "confidence": 80 if result["target"]["title"].endswith("1") else 95,
                "contradiction": result["target"]["title"].endswith("1"),
                "decoder_state": ""}

        with tempfile.TemporaryDirectory() as tmp, patch.object(bulk, "extract_ownership", side_effect=ownership):
            result = asyncio.run(bulk.run_bulk(["query-1"], 2, Path(tmp), exporter=exporter, analyzer=analyzer))
            self.assertEqual([row["needs_human_review"] for row in result["rows"]], ["Y", "Y"])

    def test_query_mode_rows_carry_tag_metadata_and_skip_ssh_when_lost(self):
        tag_meta = {
            "failure_type": "MCE Without Reboot",
            "triggering_workload": "idle_no_indicators",
            "available_log_index": "sol_raw",
            "node_state": "lost",
            "node_marked_lost": True,
        }

        async def exporter(**_kwargs):
            return [{"id": "1", "title": "GNR", "tag_metadata": tag_meta}]

        async def analyzer(hsd_id, *_args, **_kwargs):
            return self._result(hsd_id)

        ownership = {
            "owning_ip": "Core", "verdict": "LIKELY ROOT CAUSE", "confidence": 80,
            "contradiction": False, "decoder_state": "",
        }
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(bulk, "extract_ownership", return_value=ownership):
            result = asyncio.run(bulk.run_bulk(
                ["query-1"], 1, Path(tmp), exporter=exporter, analyzer=analyzer))
            row = result["rows"][0]
            self.assertEqual(row["tag_failure_type"], "MCE Without Reboot")
            self.assertEqual(row["triggering_workload"], "idle_no_indicators")
            self.assertEqual(row["available_log_index"], "sol_raw")
            self.assertEqual(row["node_state"], "lost")
            self.assertEqual(row["skipped_ssh_reason"], "node_marked_lost_in_tag")

    def test_ceiling_info_parses_pre_ceiling_and_reason(self):
        md = ("- **Ceiling applied:** capped at 60% (pre-ceiling 75%) \u2014 "
              "decoder source provenance is not fully audited. Raising it requires that data.")
        info = bulk._ceiling_info(md, 60)
        self.assertEqual(info["raw_confidence"], 75)
        self.assertEqual(info["ceiling_applied"], "decoder source provenance is not fully audited")

    def test_ceiling_info_blank_when_not_capped(self):
        info = bulk._ceiling_info("no ceiling line present", 54)
        self.assertEqual(info["raw_confidence"], 54)
        self.assertEqual(info["ceiling_applied"], "")

    def test_capped_case_populates_raw_and_ceiling_columns(self):
        md = (
            "## Root-Cause Confidence\n"
            "**Likely (60%)** \u2014 based on 5/10 key hardware/firmware facts decoded.\n"
            "- **Ceiling applied:** capped at 60% (pre-ceiling 75%) \u2014 "
            "decoder source provenance is not fully audited. Raising it requires that data.\n"
        )
        ownership = {"owning_ip": "SCA", "verdict": "WORKING HYPOTHESIS", "confidence": 60,
                     "contradiction": False, "decoder_state": ""}
        with patch.object(bulk, "extract_ownership", return_value=ownership):
            row = bulk._row_from_result("1", {"report_markdown": md, "target": {}}, "")
        self.assertEqual(row["confidence"], 60)
        self.assertEqual(row["raw_confidence"], 75)
        self.assertEqual(row["ceiling_applied"], "decoder source provenance is not fully audited")

    def test_queue_uses_reporting_owner_confidence_and_tag_mechanism(self):
        ownership = {
            "owning_ip": "HSF", "verdict": "WORKING HYPOTHESIS", "confidence": 60,
            "contradiction": False, "decoder_state": "",
        }
        record = {"tag_metadata": {"failure_type": "MCE Without Reboot"}}
        report = "- **Ownership Confidence:** MEDIUM — bank-derived"
        with patch.object(bulk, "extract_ownership", return_value=ownership):
            row = bulk._row_from_result("1", {"report_markdown": report, "target": {}}, "", record)
        self.assertEqual(row["reporting_ip_decoded"], "HSF")
        self.assertEqual(row["ownership_confidence"], "MEDIUM")
        self.assertEqual(row["failure_mechanism"], "mce/mca")
        self.assertNotIn("owning_ip", row)

    def test_queue_contradiction_categories_are_distinct(self):
        ownership = {
            "owning_ip": "D2D", "verdict": "WORKING HYPOTHESIS", "confidence": 60,
            "contradiction": True, "decoder_state": "",
        }
        with patch.object(bulk, "extract_ownership", return_value=ownership):
            actual = bulk._row_from_result(
                "1", {"report_markdown": "TEXTUAL_OWNERSHIP_MENTION_CONFLICT", "target": {}}, "")
            victim = bulk._row_from_result(
                "2", {"report_markdown": "OWNERSHIP_EVIDENCE_CONFLICT\n"
                       "First IERR/MCERR from **PUNIT** differs from reporting bank **CCF**",
                       "target": {}}, "")
            provenance = bulk._row_from_result(
                "3", {"report_markdown": "SOURCE_PROVENANCE_UNKNOWN", "target": {}}, "")
            boilerplate = bulk._row_from_result(
                "4", {"report_markdown": "SOURCE_PROVENANCE_UNKNOWN\n"
                       "Hypothesis B: machine checks may be logged at the victim rather than the source",
                       "target": {}}, "")
        self.assertEqual(actual["contradictions_found"], "ACTUAL_EVIDENCE_CONFLICT")
        self.assertEqual(victim["contradictions_found"], "VICTIM_SOURCE_AMBIGUITY")
        self.assertEqual(provenance["contradictions_found"], "SOURCE_UNCONFIRMED")
        self.assertEqual(boilerplate["contradictions_found"], "SOURCE_UNCONFIRMED")
        self.assertIn("origin unconfirmed", provenance["review_reason"])

    def test_insufficient_verdict_requires_human_review(self):
        ownership = {
            "owning_ip": "", "verdict": "couldn't be analyzed", "confidence": 0,
            "contradiction": False, "decoder_state": "",
        }
        with patch.object(bulk, "extract_ownership", return_value=ownership):
            row = bulk._row_from_result("1", {"report_markdown": "", "target": {}}, "")
        self.assertEqual(row["needs_human_review"], "Y")
        self.assertIn("insufficient evidence", row["review_reason"])

    def test_zero_evidence_requires_log_collection_review(self):
        ownership = {
            "owning_ip": "", "verdict": "WORKING HYPOTHESIS", "confidence": 20,
            "contradiction": False, "decoder_state": "",
        }
        record = {"tag_metadata": {"node_state": "lost"}}
        with patch.object(bulk, "extract_ownership", return_value=ownership):
            row = bulk._row_from_result("1", {"report_markdown": "", "target": {}}, "", record)
        self.assertEqual(row["needs_human_review"], "Y")
        self.assertIn("no attachments, node lost -- needs log collection", row["review_reason"])

    def test_missing_owner_with_evidence_requires_review(self):
        ownership = {
            "owning_ip": "", "verdict": "WORKING HYPOTHESIS", "confidence": 80,
            "contradiction": False, "decoder_state": "",
        }
        report = "**RCA completeness: 40%**"
        with patch.object(bulk, "extract_ownership", return_value=ownership):
            row = bulk._row_from_result("1", {"report_markdown": report, "target": {}}, "")
        self.assertEqual(row["needs_human_review"], "Y")
        self.assertIn("no owning IP identified", row["review_reason"])

    def test_failed_row_requires_review_with_crash_reason(self):
        row = bulk._failure_row("1", RuntimeError("boom"))
        self.assertEqual(row["needs_human_review"], "Y")
        self.assertEqual(row["review_reason"], "analysis crashed")

    def test_failure_records_full_traceback(self):
        async def exporter(**_kwargs):
            return [{"id": "1"}]

        async def analyzer(_hsd_id, *_args, **_kwargs):
            raise RuntimeError("boom")

        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(bulk, "extract_ownership", return_value={}):
            result = asyncio.run(bulk.run_bulk(
                ["query-1"], 1, Path(tmp), exporter=exporter, analyzer=analyzer))
            row = result["rows"][0]
            self.assertEqual(row["status"], "failed")
            self.assertIn("RuntimeError: boom", row["error"])
            self.assertIn("Traceback", row["error_trace"])
            self.assertTrue(Path(row["error_trace_path"]).exists())
            state = json.loads((Path(tmp) / "bulk_state.json").read_text(encoding="utf-8"))
            self.assertIn("Traceback", state["completed"]["1"]["error_trace"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
