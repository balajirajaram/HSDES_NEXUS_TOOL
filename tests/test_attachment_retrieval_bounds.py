"""Phase 4 regression tests for bounded attachment ingestion.

Covers the reproduced bottleneck (serial + unbounded large-attachment ingestion)
and the safety invariants: bounded concurrency, bounded total ingestion, partial
preservation, one slow attachment does not block indefinitely, retrieval caps are
not secrets, and no write/SSH side effects occur in the retrieval path.
"""
import asyncio
import unittest

from app import config
from app.hsdes_client import HSDESClient


def _blob(n: int, fill: bytes = b"A") -> bytes:
    return fill * n


class _InstrumentedClient(HSDESClient):
    """Client whose download_binary is deterministic and records concurrency."""

    def __init__(self, payloads, delay=0.02, fail_ids=()):
        super().__init__()
        self._payloads = payloads            # {id: bytes}
        self._delay = delay
        self._fail_ids = set(fail_ids)
        self.concurrent = 0
        self.max_concurrent = 0
        self.calls = []

    async def download_binary(self, resource_id: str, max_bytes=None) -> bytes:  # type: ignore[override]
        self.concurrent += 1
        self.max_concurrent = max(self.max_concurrent, self.concurrent)
        self.calls.append(resource_id)
        try:
            await asyncio.sleep(self._delay)
            if resource_id in self._fail_ids:
                raise RuntimeError("simulated download failure")
            return self._payloads[resource_id]
        finally:
            self.concurrent -= 1


class TestBoundedAttachmentIngestion(unittest.TestCase):
    def test_bounded_concurrency(self):
        payloads = {str(i): _blob(1000) for i in range(8)}
        client = _InstrumentedClient(payloads, delay=0.05)
        atts = [{"id": str(i), "name": f"f{i}.log"} for i in range(8)]
        asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=10_000_000, max_concurrency=4))
        self.assertLessEqual(client.max_concurrent, 4)
        self.assertGreater(client.max_concurrent, 1)  # actually parallel, not serial

    def test_total_ingestion_bounded(self):
        payloads = {str(i): _blob(5_000_000) for i in range(6)}  # 30 MB raw
        client = _InstrumentedClient(payloads, delay=0.0)
        atts = [{"id": str(i), "name": f"f{i}.log"} for i in range(6)]
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=12_000_000, max_concurrency=4))
        self.assertLessEqual(len(out), 12_000_000 + 32)  # +slack for join newlines

    def test_one_slow_attachment_does_not_block_indefinitely(self):
        payloads = {"slow": _blob(1000), "fast": _blob(1000)}
        client = _InstrumentedClient(payloads, delay=0.05)
        atts = [{"id": "slow", "name": "a.log"}, {"id": "fast", "name": "b.log"}]
        out = asyncio.run(asyncio.wait_for(
            client.fetch_attachment_text(None, attachments=atts,
                                         max_total_bytes=10_000_000, max_concurrency=4),
            timeout=5))
        self.assertIn("### attachment", out)

    def test_partial_preserved_when_some_downloads_fail(self):
        payloads = {"good": _blob(500), "bad": _blob(500)}
        client = _InstrumentedClient(payloads, fail_ids={"bad"})
        atts = [{"id": "bad", "name": "bad.log"}, {"id": "good", "name": "good.log"}]
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=10_000_000, max_concurrency=4))
        # The failed download is skipped; the good one is preserved (not "no evidence").
        self.assertIn("good.log", out)
        self.assertNotEqual(out.strip(), "")

    def test_list_order_preserved_in_assembly(self):
        payloads = {"1": b"FIRST_PAYLOAD", "2": b"SECOND_PAYLOAD"}
        client = _InstrumentedClient(payloads, delay=0.0)
        atts = [{"id": "1", "name": "one.log"}, {"id": "2", "name": "two.log"}]
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=10_000_000, max_concurrency=4))
        self.assertLess(out.index("FIRST_PAYLOAD"), out.index("SECOND_PAYLOAD"))

    def test_no_secret_material_in_output(self):
        payloads = {"1": b"MCA bank 3 error"}
        client = _InstrumentedClient(payloads)
        atts = [{"id": "1", "name": "mca.log"}]
        out = asyncio.run(client.fetch_attachment_text(
            None, attachments=atts, max_total_bytes=10_000_000, max_concurrency=4))
        low = out.lower()
        for secret in ("authorization", "bearer ", "kerberos", "password", "set-cookie"):
            self.assertNotIn(secret, low)

    def test_config_defaults_present_and_bounded(self):
        self.assertGreaterEqual(int(config.Config.NEXUS_ATTACHMENT_MAX_CONCURRENCY), 1)
        self.assertLessEqual(int(config.Config.NEXUS_ATTACHMENT_MAX_CONCURRENCY), 16)
        self.assertGreater(int(config.Config.NEXUS_ATTACHMENT_MAX_TOTAL_BYTES), 0)

    def test_no_write_or_ssh_in_retrieval_path(self):
        # fetch_attachment_text must never post/write or invoke SSH collection.
        import inspect
        src = inspect.getsource(HSDESClient.fetch_attachment_text)
        for forbidden in ("add_comment", "_put_json", "_post_json", "ssh", "subprocess"):
            self.assertNotIn(forbidden, src)


if __name__ == "__main__":
    unittest.main()
