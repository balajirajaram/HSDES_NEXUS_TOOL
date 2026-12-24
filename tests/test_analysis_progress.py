import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import analyzer
from app import main


class AnalysisProgressTests(unittest.TestCase):
    def test_fast_analysis_emits_phases_in_order(self):
        events = []

        async def capture(event):
            events.append(event)

        target = {
            "id": "15000000001",
            "title": "GNR test failure",
            "full_text": "Observed failure",
            "description": "",
            "comments_structured": [],
            "raw": {},
            "family": "GNR",
            "tag_metadata": {},
        }
        with patch.object(analyzer.kb, "search", return_value={"confidence": "None", "matches": [], "best_score": 0}), \
             patch.object(analyzer, "analyze_log", return_value={"lines_scanned": 1, "signatures": []}), \
             patch.object(analyzer, "triage_logs", return_value={"kinds": [], "evidence": {}}), \
             patch.object(analyzer.kb, "upsert", return_value={"action": "skipped"}):
            asyncio.run(analyzer.analyze(
                "15000000001", "test failure", target_override=target,
                offline_mode=True, log_text="failure", progress_callback=capture))

        self.assertEqual(
                        [(event["phase"], event["status"]) for event in events],
                        [("recalling_knowledge_base", "started"), ("recalling_knowledge_base", "completed"),
                         ("fetching_ticket", "started"), ("fetching_ticket", "completed"),
                         ("fetching_attachments", "started"), ("fetching_attachments", "completed"),
                         ("enriching_context", "started"), ("enriching_context", "completed"),
                         ("resolving_cluster", "started"), ("resolving_cluster", "completed"),
                         ("retrieving_persisted_logs", "started"), ("retrieving_persisted_logs", "completed"),
                         ("decoding_evidence", "started"), ("decoding_evidence", "completed"),
                         ("validating_evidence", "started"), ("validating_evidence", "completed"),
                         ("generating_report", "started"), ("generating_report", "completed")],
        )
        decode = [event for event in events if event["phase"] == "decoding_evidence" and event["status"] == "completed"][0]
        self.assertEqual(decode["current"], decode["total"])
        self.assertNotIn("percent", events[0])

    def test_progress_callback_is_optional(self):
        target = {"title": "GNR test", "full_text": "", "description": "", "raw": {}}
        with patch.object(analyzer.kb, "search", return_value={"confidence": "None", "matches": [], "best_score": 0}), \
             patch.object(analyzer.kb, "upsert", return_value={"action": "skipped"}):
            result = asyncio.run(analyzer.analyze(
                "15000000002", "test", target_override=target, offline_mode=True))
        self.assertIsInstance(result, dict)

    def test_server_cancel_stops_inflight_job(self):
        calls = []

        async def slow_request(*_args, **_kwargs):
            calls.append("started")
            await asyncio.sleep(60)

        async def scenario():
            request = object()
            body = main.AnalyzeRequest(hsd_id="15000000003", symptoms="cancel test")
            with patch.object(main, "_run_analyze_request", new=slow_request):
                response = await main.api_analyze_stream(request, body)
                stream = response.body_iterator
                first_raw = await stream.__anext__()
                first = json.loads(first_raw.decode() if isinstance(first_raw, bytes) else first_raw)
                await main.api_cancel_analysis(first["job_id"])
                cancelled_raw = await stream.__anext__()
                cancelled = json.loads(cancelled_raw.decode() if isinstance(cancelled_raw, bytes) else cancelled_raw)
                self.assertEqual(cancelled["type"], "cancelled")
                with self.assertRaises(StopAsyncIteration):
                    await stream.__anext__()
                await stream.aclose()
            self.assertEqual(calls, ["started"])

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
