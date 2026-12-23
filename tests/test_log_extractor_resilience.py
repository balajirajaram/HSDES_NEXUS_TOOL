#!/usr/bin/env python3
"""Phase 5 (P0): bounded, safe Log Extractor resilience.

Retry only transient failures (timeout / transient connection / transient HTTP);
never retry auth failures, invalid requests, or a confirmed header-only success.
Record every attempt. Offer preview-only alternative windows for warm/older data
without executing them. Deterministic; no network.

Run: python -m unittest tests.test_log_extractor_resilience
"""

import asyncio
import io
import sys
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import cluster_log_extractor as C  # noqa: E402
from app.cluster_log_extractor import LogExtractorHTTPError, retrieve_cluster_logs  # noqa: E402
from app.config import config  # noqa: E402

_TARGET = {"title": "[Cluster][CWF][cs17ca101rs1110] hang",
           "tag_metadata": {"failure_timestamp": "2026-09-21 12:00:00"}}


def _zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buf.getvalue()


_VALID_ZIP = _zip_bytes({"bmc-eventlog.txt": "collection_time,bmc_time,message\n1,2,real event\n"})
_HEADER_ONLY_ZIP = _zip_bytes({"bmc-eventlog.txt": "collection_time,bmc_time,message\n"})
_INVALID_ZIP = b"not a zip at all"


class _FlakyClient:
    def __init__(self, behaviors):
        self.behaviors = list(behaviors)
        self.calls = 0

    async def fetch_cluster_logs(self, *_args, **_kwargs):
        behavior = self.behaviors[min(self.calls, len(self.behaviors) - 1)]
        self.calls += 1
        if isinstance(behavior, BaseException):
            raise behavior
        return behavior


def _run(client):
    with patch.object(config, "NEXUS_LOG_EXTRACTOR_RETRY_BACKOFF_SECONDS", 0.0), \
         patch.object(config, "NEXUS_LOG_EXTRACTOR_MAX_ATTEMPTS", 3):
        return asyncio.run(retrieve_cluster_logs("CWF", _TARGET, client=client))


class TestLogExtractorResilience(unittest.TestCase):

    def test_timeout_then_success(self):
        client = _FlakyClient([TimeoutError("timed out"), _VALID_ZIP])
        result = _run(client)
        self.assertEqual(result["state"], "EXTRACTED")
        self.assertTrue(result["evidence_found"])
        self.assertEqual(client.calls, 2)
        self.assertEqual([a["result"] for a in result["attempts"]], ["FAILED", "OK"])

    def test_repeated_timeout_exhausts_attempts_and_suggests_windows(self):
        client = _FlakyClient([TimeoutError("timed out"),
                               TimeoutError("timed out"),
                               TimeoutError("timed out")])
        result = _run(client)
        self.assertEqual(result["state"], "DOWNLOAD_FAILED")
        self.assertEqual(result["failure_category"], "TIMEOUT")
        self.assertEqual(client.calls, 3)
        self.assertEqual(len(result["attempts"]), 3)
        alt = result["alternative_windows"]
        self.assertTrue(alt["candidates"])
        self.assertIn("not executed automatically", alt["note"].lower())
        self.assertEqual(alt["original"]["tstart"][:10], "2026-09-20")

    def test_authentication_failure_is_not_retried(self):
        client = _FlakyClient([LogExtractorHTTPError(401, {}, "login required")])
        result = _run(client)
        self.assertEqual(result["state"], "DOWNLOAD_FAILED")
        self.assertEqual(result["failure_category"], "AUTH_REQUIRED")
        self.assertEqual(client.calls, 1)

    def test_header_only_success_is_not_retried(self):
        client = _FlakyClient([_HEADER_ONLY_ZIP, _VALID_ZIP])
        result = _run(client)
        self.assertEqual(result["state"], "EXTRACTED")
        self.assertFalse(result["evidence_found"])
        self.assertEqual(client.calls, 1)

    def test_invalid_zip_is_not_retried(self):
        client = _FlakyClient([_INVALID_ZIP, _VALID_ZIP])
        result = _run(client)
        self.assertEqual(result["state"], "ZIP_INVALID")
        self.assertEqual(client.calls, 1)
        self.assertIn("attempts", result)

    def test_alternative_window_suggestion_is_preview_only(self):
        from datetime import datetime, timezone
        start = datetime(2026, 9, 21, 10, 0, tzinfo=timezone.utc)
        end = datetime(2026, 9, 21, 14, 0, tzinfo=timezone.utc)
        block = C._alt_window_block(start, end, "hsd_time_range", "")
        self.assertEqual(len(block["candidates"]), 3)
        self.assertIn("not executed automatically", block["note"].lower())
        self.assertEqual(block["original"]["tstart"], "2026-09-21 10:00:00+00:00")

    def test_non_retryable_marker_tls_failure(self):
        self.assertFalse(C._is_retryable(RuntimeError("SSL certificate verify failed")))
        self.assertTrue(C._is_retryable(TimeoutError("timed out")))
        self.assertTrue(C._is_retryable(LogExtractorHTTPError(503, {}, "unavailable")))
        self.assertFalse(C._is_retryable(LogExtractorHTTPError(400, {}, "bad request")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
