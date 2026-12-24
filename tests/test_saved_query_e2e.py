#!/usr/bin/env python3
"""Phase 7 (P0): saved-query ingestion end-to-end regression.

Covers: saved-query URL -> preview parsing -> owner filtering -> normalized HSD
records -> batch ingestion -> per-ticket run state -> report link generation.
Fixtures/mocks only; never contacts production HSDES.

Run: python -m unittest tests.test_saved_query_e2e
"""

import asyncio
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import main  # noqa: E402

_SAVED_QUERY_URL = ("https://hsdes.intel.com/appstore/generalapps/#/pages/community/"
                    "1509078794?queryId=16031669746&articleId=14028550515")


class _QueryClient:
    """Mock HSDES client returning saved-query rows, including a duplicate and
    non-matching owners."""

    def __init__(self):
        self.query_id = None

    async def get_query_records(self, query_id):
        self.query_id = query_id
        return [
            {"hsd_id": "14028481455", "owner": "rbalaji", "co_owner": "",
             "title": "Kernel panic", "tag": "Cluster/Kernel Panic,Cluster_Content/ras-unified",
             "tag_metadata": {"failure_type": "Kernel Panic", "triggering_workload": "ras-unified"}},
            {"hsd_id": "14028481455", "owner": "rbalaji", "co_owner": ""},  # duplicate id
            {"hsd_id": "14028481456", "owner": "other", "co_owner": "rbalaji"},
            {"hsd_id": "14028481457", "owner": "other", "co_owner": ""},   # filtered out
        ]


class TestSavedQueryEndToEnd(unittest.TestCase):

    def test_saved_query_url_through_batch_run(self):
        client = _QueryClient()
        # 1) URL -> preview parsing -> owner filtering -> normalized records.
        preview = asyncio.run(main._batch_input_preview(_SAVED_QUERY_URL, "rbalaji", client))
        self.assertEqual(client.query_id, "16031669746")          # URL metadata not lost
        self.assertEqual(preview["interpretation"], "saved_query")
        self.assertTrue(preview["article_id_ignored"])
        self.assertEqual(preview["all_ids"], ["14028481455", "14028481456"])  # owner-filtered + deduped
        self.assertEqual(preview["duplicates_removed"], 1)                     # duplicate id collapsed
        self.assertEqual(preview["owner_co_owner_matches"], 1)
        self.assertGreaterEqual(preview["owner_primary_matches"], 1)
        records = preview["all_records"]
        self.assertEqual(records[0]["failure_type"], "Kernel Panic")

        # 2) Normalized records -> batch ingestion -> per-ticket run state -> report link.
        request = type("Request", (), {"session": {}})()
        analyze_results = {rid: {"report_markdown": f"report-{rid}", "log_findings": {},
                                 "suggested_repro": {}} for rid in preview["all_ids"]}

        async def fake_analyze(hsd_id, *_args, **_kwargs):
            return analyze_results[hsd_id]

        async def run():
            with patch.object(main, "_kerberos", return_value=True), \
                 patch.object(main, "analyze", new=AsyncMock(side_effect=fake_analyze)), \
                 patch.object(main, "extract_ownership",
                              return_value={"verdict": "WORKING HYPOTHESIS", "confidence": 0, "owning_ip": ""}), \
                 patch.object(main, "_save_report", return_value=("report.md", "report.html")), \
                 patch.object(main, "update_hsd_report",
                              new=AsyncMock(return_value={"dry_run": True, "draft_only": True,
                                                          "gate": {"allow": False}})):
                response = await main.api_batch_analyze(
                    request, main.BatchAnalyzeRequest(hsd_ids=preview["all_ids"],
                                                      hsd_records=records))
                return [json.loads(line) async for line in response.body_iterator]

        lines = asyncio.run(run())
        done = [line for line in lines if line["status"] == "Done"]
        self.assertEqual([line["hsd_id"] for line in done], preview["all_ids"])  # per-ticket run state
        for line in done:
            self.assertEqual(line["report_url"], "/api/report/report.html")       # report link
            self.assertEqual(line["action"], "Draft")                             # batch never posts

    def test_duplicate_ids_are_deterministic(self):
        self.assertEqual(
            main._dedupe_batch_ids(["14028481455", "14028481455", "14028481456"]),
            ["14028481455", "14028481456"])

    def test_empty_saved_query_fails_clearly(self):
        class _EmptyClient:
            async def get_query_records(self, _query_id):
                return []

        preview = asyncio.run(main._batch_input_preview(
            "https://hsdes.intel.com/community?queryId=16031669746", "", _EmptyClient()))
        self.assertEqual(preview["interpretation"], "saved_query")
        self.assertEqual(preview["all_ids"], [])
        self.assertEqual(preview["source_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
