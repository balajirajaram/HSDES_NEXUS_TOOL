import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app import analyzer


class TestPostMergeNoneGuard(unittest.TestCase):
    """Regression for the 14027037669 crash: triage_logs emits {"post": None}
    while the ticket narrative carries POST codes, so the merge used to hit
    AttributeError: 'NoneType' object has no attribute 'get'."""

    def test_decoded_post_none_with_ticket_post_codes_degrades_gracefully(self):
        target = {
            "title": "Boot hang on GNR",
            "full_text": "Observed POST code 0xB2 during boot hang",
            "description": "",
            "comments_structured": [],
            "raw": {},
        }
        with patch.object(analyzer, "analyze_log",
                          return_value={"lines_scanned": 1, "signatures": []}), \
             patch.object(analyzer, "triage_logs",
                          return_value={"post": None, "kinds": [], "bios": None, "mca": None}), \
             patch.object(analyzer, "extract_post_codes",
                          return_value=[{"code": "0xB2"}]):
            result = asyncio.run(analyzer.analyze(
                "15000000001", "boot hang",
                target_override=target, offline_mode=True,
                log_text="some attached log text"))
        self.assertIsInstance(result, dict)
        decoded = (result.get("log_findings") or {}).get("decoded") or {}
        post = decoded.get("post") or {}
        codes = post.get("codes") or []
        self.assertTrue(any(c.get("code") == "0xB2" for c in codes))

    def test_evidence_blocked_report_suppresses_rca_confidence_language(self):
        target = {
            "title": "[Cluster][CWF][cs17ca101ls0407][Kernel Panic] failure",
            "full_text": "",
            "description": "",
            "comments_structured": [],
            "raw": {},
            "family": "CWF",
            "tag_metadata": {"failure_type": "Kernel Panic", "node_state": "lost", "available_log_index": "sol"},
        }
        fake_client = type("Client", (), {
            "enabled": False,
            "__init__": lambda self, *_args, **_kwargs: None,
            "attachment_ids": lambda self, *_args, **_kwargs: [],
        })
        with patch.object(analyzer, "HSDESClient", fake_client), \
             patch.object(analyzer, "retrieve_cluster_logs", AsyncMock(return_value={
                 "source": "LOG_EXTRACTOR", "artifact": "LOG_EXTRACTOR", "state": "DOWNLOAD_FAILED",
                 "status": "DOWNLOAD_FAILED", "content": "", "details": "timeout",
             })), \
             patch.object(analyzer, "retrieve_artifact", AsyncMock(return_value={
                 "source": "Kibana SOL", "artifact": "SOL", "state": "ADVERTISED_ONLY",
                 "status": "ADVERTISED_ONLY", "content": "", "details": "not configured",
             })), \
             patch.object(analyzer, "analyze_log", return_value=None):
            result = asyncio.run(analyzer.analyze(
                "14028550515", "Automated triage", target_override=target,
                offline_mode=True, fetch_attachments=False))
        report = result["report_markdown"]
        self.assertIn("Evidence Required", report)
        self.assertIn("NOT ESTABLISHED", report)
        self.assertIn("**Confidence:** N/A", report)
        self.assertNotIn("Likely Cause Identified", report)
        self.assertNotIn("Likely known", report)

    def test_phoenix_sol_retrieval_is_analyzed_in_same_pass(self):
        target = {
            "title": "Kernel panic on CWF",
            "full_text": "",
            "description": "",
            "comments_structured": [],
            "raw": {},
            "tag_metadata": {
                "available_log_index": "sol",
                "failure_type": "Kernel Panic",
                "node_state": "lost",
            },
        }
        seen = {}

        def fake_analyze_log(text):
            seen["log"] = text
            return {"lines_scanned": 1, "signatures": [{"label": "kernel panic", "domain": "OS", "severity": "high", "count": 1}]}

        class FakeClient:
            enabled = False

            def __init__(self, *_args, **_kwargs):
                pass

            async def list_attachments(self, *_args, **_kwargs):
                return []

            def attachment_ids(self, *_args, **_kwargs):
                return []

        with patch.object(analyzer, "HSDESClient", FakeClient), \
             patch.object(analyzer, "retrieve_cluster_logs", AsyncMock(return_value={
                 "source": "LOG_EXTRACTOR", "artifact": "cs17ca101rs1110", "state": "EXTRACTED",
                 "status": "EXTRACTED", "content": "kernel panic stack", "details": "ok",
             })), \
             patch.object(analyzer, "retrieve_artifact", AsyncMock(return_value={
                 "source": "Kibana SOL", "artifact": "SOL", "state": "ADVERTISED_ONLY",
                 "status": "ADVERTISED_ONLY", "content": "", "details": "unused",
             })), \
             patch.object(analyzer, "analyze_log", side_effect=fake_analyze_log), \
             patch.object(analyzer, "triage_logs", return_value={"kinds": ["sol"], "evidence": {"mca_banks": ["4"]}}):
            result = asyncio.run(analyzer.analyze(
                "14000000001", "kernel panic", target_override=target))
        self.assertIn("kernel panic stack", seen["log"])
        retrieval = result.get("artifact_retrieval") or []
        self.assertEqual(retrieval[0]["source"], "LOG_EXTRACTOR")
        self.assertEqual(retrieval[0]["state"], "ANALYZED_EVIDENCE_FOUND")


if __name__ == "__main__":
    unittest.main()
