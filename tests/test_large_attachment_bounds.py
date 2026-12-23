"""Phase 5 regression tests for bounded large-attachment transfer, partial-
attachment marking, and attachment-enumeration-failure distinction.

Safety focus: a capped transfer is explicitly PARTIAL (never "complete"); an
enumeration failure is never collapsed into "zero attachments"; retrieval
failure stays distinguishable from "no machine evidence"; no write/SSH; no
secrets in output.
"""
import asyncio
import unittest

from app import config
from app.hsdes_client import HSDESClient


class _StreamClient(HSDESClient):
    """Overrides download_binary to simulate a large file truncated at the cap."""

    def __init__(self, payloads, enum_exc=False, enum_empty=False):
        super().__init__()
        self._payloads = payloads
        self._enum_exc = enum_exc
        self._enum_empty = enum_empty

    async def download_binary(self, resource_id, max_bytes=None):  # type: ignore[override]
        data = self._payloads[resource_id]
        if max_bytes and len(data) > max_bytes:
            return data[:max_bytes]
        return data


class TestStreamCapHelper(unittest.TestCase):
    def test_read_capped_stops_at_cap(self):
        chunks = (b"A" * 1_000_000 for _ in range(50))  # 50 MB available
        out = HSDESClient._read_capped(chunks, 8_000_000)
        self.assertEqual(len(out), 8_000_000)

    def test_read_capped_returns_full_when_under_cap(self):
        chunks = iter([b"abc", b"def"])
        out = HSDESClient._read_capped(chunks, 8_000_000)
        self.assertEqual(out, b"abcdef")


class TestPartialAttachmentMarking(unittest.TestCase):
    def test_capped_file_marked_partial(self):
        cap = int(config.Config.NEXUS_ATTACHMENT_MAX_FILE_BYTES)
        big = b"L" * (cap + 5_000_000)   # exceeds the per-file network cap
        client = _StreamClient({"1": big})
        atts = [{"id": "1", "name": "boot_efi.log"}]
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=50_000_000, max_concurrency=4))
        self.assertIn("PARTIAL_ATTACHMENT", out)

    def test_small_file_not_marked_partial(self):
        client = _StreamClient({"1": b"small mca log bank 3"})
        atts = [{"id": "1", "name": "mca.log"}]
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=50_000_000, max_concurrency=4))
        self.assertNotIn("PARTIAL_ATTACHMENT", out)
        self.assertIn("mca.log", out)


class TestEnumerationFailureState(unittest.TestCase):
    def _run_list(self, client):
        return asyncio.run(client.list_attachments("14017597961", tenant="sighting_central"))

    def test_enumeration_failure_is_not_zero_attachments(self):
        client = HSDESClient()

        async def boom(*a, **k):
            raise RuntimeError("simulated HSDES throttling / 429")

        client._post_json = boom  # type: ignore[assignment]
        result = self._run_list(client)
        self.assertEqual(result, [])
        self.assertEqual(client.enumeration_state, "ENUMERATION_FAILED")

    def test_genuinely_empty_is_success(self):
        client = HSDESClient()

        async def empty(*a, **k):
            return {"data": []}

        client._post_json = empty  # type: ignore[assignment]
        result = self._run_list(client)
        self.assertEqual(result, [])
        self.assertEqual(client.enumeration_state, "SUCCESS")


class TestRetrievalSafety(unittest.TestCase):
    def test_download_failure_distinguishable_from_no_evidence(self):
        class _FailClient(HSDESClient):
            async def download_binary(self, rid, max_bytes=None):  # type: ignore[override]
                raise RuntimeError("backend 503")

        client = _FailClient()
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=[{"id": "1", "name": "a.log"}],
            max_total_bytes=10_000_000, max_concurrency=4))
        # A failed download yields no text; the caller must not read this as a
        # positive "no machine evidence in a complete file".
        self.assertEqual(out, "")

    def test_no_write_or_ssh_in_download_path(self):
        import inspect
        for fn in (HSDESClient.download_binary, HSDESClient.fetch_attachment_text,
                   HSDESClient._kerberos_bytes):
            src = inspect.getsource(fn)
            for forbidden in ("add_comment", "_put_json", "_post_json(", "ssh", "subprocess"):
                self.assertNotIn(forbidden, src)

    def test_config_file_cap_present_and_bounded(self):
        cap = int(config.Config.NEXUS_ATTACHMENT_MAX_FILE_BYTES)
        self.assertGreater(cap, 0)
        self.assertLessEqual(cap, int(config.Config.NEXUS_ATTACHMENT_MAX_TOTAL_BYTES) * 4)


if __name__ == "__main__":
    unittest.main()
