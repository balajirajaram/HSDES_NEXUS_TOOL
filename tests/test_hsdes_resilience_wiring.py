"""Wiring of retrieval resilience into the real HSDES client (mocked transport)."""
import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app import retrieval_resilience as rr
from app.config import Config
from app.hsdes_client import HSDESClient


class _FakeResp:
    def __init__(self, status, retry_after=None):
        self.status_code = status
        self.headers = {"Retry-After": str(retry_after)} if retry_after is not None else {}


class FakeHTTPError(Exception):
    def __init__(self, status, retry_after=None):
        super().__init__(f"HTTP {status}")
        self.response = _FakeResp(status, retry_after)


class _Base(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(Config, k) for k in dir(Config)
                       if k.startswith("NEXUS_RETRIEVAL") or k.startswith("NEXUS_CIRCUIT")
                       or k == "NEXUS_ENABLE_RETRIEVAL_CACHE"}
        Config.NEXUS_ENABLE_RETRIEVAL_CACHE = True
        Config.NEXUS_RETRIEVAL_BACKOFF_INITIAL_S = 0.0
        Config.NEXUS_RETRIEVAL_BACKOFF_MAX_S = 0.0
        Config.NEXUS_RETRIEVAL_MAX_ATTEMPTS = 3
        Config.NEXUS_CIRCUIT_FAILURE_THRESHOLD = 3
        Config.NEXUS_CIRCUIT_COOLDOWN_S = 10

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(Config, k, v)


class TestGetArticle(_Base):
    def test_dedup_single_backend_call(self):
        c = HSDESClient()
        c._get_json = AsyncMock(return_value={"data": [{"id": "1"}]})
        with patch.object(c, "_normalize", return_value={"id": "1", "title": "x"}):
            r1 = asyncio.run(c.get_article("1"))
            r2 = asyncio.run(c.get_article("1"))
        self.assertEqual(r1, r2)
        self.assertEqual(c._get_json.call_count, 1)  # second served from cache
        self.assertIn("CACHE_HIT", c.retrieval_operational_states)

    def test_429_retry_after_then_success(self):
        c = HSDESClient()
        c._get_json = AsyncMock(side_effect=[FakeHTTPError(429, retry_after=0),
                                             FakeHTTPError(429, retry_after=0),
                                             {"data": [{"id": "1"}]}])
        with patch.object(c, "_normalize", return_value={"id": "1"}):
            r = asyncio.run(c.get_article("1"))
        self.assertEqual(r, {"id": "1"})
        self.assertEqual(c._get_json.call_count, 3)
        self.assertIn("RATE_LIMITED", c.retrieval_operational_states)

    def test_circuit_opens_and_blocks(self):
        Config.NEXUS_RETRIEVAL_MAX_ATTEMPTS = 1
        c = HSDESClient()
        c._get_json = AsyncMock(side_effect=FakeHTTPError(503))
        for _ in range(3):
            asyncio.run(c.get_article("1"))
        before = c._get_json.call_count
        out = asyncio.run(c.get_article("1"))  # circuit should be OPEN now
        self.assertTrue(out.get("backend_circuit_open"))
        self.assertEqual(c._get_json.call_count, before)  # no new backend call

    def test_auth_failure_not_cached(self):
        Config.NEXUS_RETRIEVAL_MAX_ATTEMPTS = 1
        c = HSDESClient()
        c._get_json = AsyncMock(side_effect=FakeHTTPError(401))
        out = asyncio.run(c.get_article("1"))
        self.assertIn("error", out)
        self.assertEqual(out.get("retrieval_state"), rr.AUTH_FAILURE)
        # nothing cached
        key = rr.RetrievalCache.make_key(hsd_id="1", retrieval_type="article",
                                         config_fingerprint=c._rctx.config_fingerprint)
        self.assertIsNone(c._rctx.cache.get(key))


class TestListAttachments(_Base):
    def test_genuine_zero_negative_cache(self):
        c = HSDESClient()
        c._post_json = AsyncMock(return_value={"data": []})
        a1 = asyncio.run(c.list_attachments("1"))
        a2 = asyncio.run(c.list_attachments("1"))
        self.assertEqual(a1, [])
        self.assertEqual(c.enumeration_state, "SUCCESS")
        self.assertEqual(c._post_json.call_count, 1)  # second served from negative cache

    def test_enumeration_failure_not_cached_as_zero(self):
        Config.NEXUS_RETRIEVAL_MAX_ATTEMPTS = 1
        c = HSDESClient()
        c._post_json = AsyncMock(side_effect=FakeHTTPError(503))
        out = asyncio.run(c.list_attachments("1"))
        self.assertEqual(out, [])
        self.assertEqual(c.enumeration_state, "ENUMERATION_FAILED")
        key = rr.RetrievalCache.make_key(hsd_id="1", tenant="server_platf",
                                         retrieval_type="attachment_list",
                                         config_fingerprint=c._rctx.config_fingerprint)
        self.assertIsNone(c._rctx.cache.get(key))


class TestQueryRetrieval(_Base):
    def test_saved_query_results_cache_and_deduplicate(self):
        c = HSDESClient()
        c._get_json = AsyncMock(return_value={"data": [{"id": "16031734105"}]})
        first = asyncio.run(c.get_query_results("123456", limit=10))
        second = asyncio.run(c.get_query_results("123456", limit=10))
        self.assertEqual(first, ["16031734105"])
        self.assertEqual(first, second)
        self.assertEqual(c._get_json.call_count, 1)

    def test_eql_read_only_results(self):
        c = HSDESClient()
        c._post_json = AsyncMock(return_value={"data": [{"id": "14026093607"}]})
        eql = "SELECT id WHERE tenant='server_platf' AND subject='bug'"
        ids = asyncio.run(c.get_eql_results(eql, limit=10))
        self.assertEqual(ids, ["14026093607"])
        self.assertEqual(c._post_json.call_count, 1)
        payload = c._post_json.call_args.args[1]
        self.assertEqual(payload, {"eql": eql})

    def test_saved_query_auth_failure_not_cached(self):
        Config.NEXUS_RETRIEVAL_MAX_ATTEMPTS = 1
        c = HSDESClient()
        c._get_json = AsyncMock(side_effect=FakeHTTPError(401))
        with self.assertRaises(FakeHTTPError):
            asyncio.run(c.get_query_results("123456", limit=10))
        self.assertFalse(c._rctx.cache._store)


class TestAttachmentContent(_Base):
    def test_content_cache_hit(self):
        c = HSDESClient()
        kb = MagicMock(return_value=b"ATTACHMENT-BYTES")
        with patch.object(c, "_use_kerberos", return_value=True), \
             patch.object(c, "_kerberos_bytes", kb):
            d1 = asyncio.run(c.download_binary("res1", max_bytes=1000))
            d2 = asyncio.run(c.download_binary("res1", max_bytes=1000))
        self.assertEqual(d1, b"ATTACHMENT-BYTES")
        self.assertEqual(d1, d2)
        self.assertEqual(kb.call_count, 1)  # second from cache

    def test_byte_cap_in_cache_key(self):
        c = HSDESClient()
        kb = MagicMock(side_effect=[b"A" * 10, b"B" * 20])
        with patch.object(c, "_use_kerberos", return_value=True), \
             patch.object(c, "_kerberos_bytes", kb):
            d1 = asyncio.run(c.download_binary("res1", max_bytes=10))
            d2 = asyncio.run(c.download_binary("res1", max_bytes=20))  # different cap -> new key
        self.assertNotEqual(d1, d2)
        self.assertEqual(kb.call_count, 2)

    def test_capped_attachment_cache_preserves_partial_state(self):
        c = HSDESClient()
        kb = MagicMock(return_value=b"x" * 10)
        with patch.object(c, "_use_kerberos", return_value=True), \
             patch.object(c, "_kerberos_bytes", kb):
            first = asyncio.run(c.download_binary("res-partial", max_bytes=10))
            second = asyncio.run(c.download_binary("res-partial", max_bytes=10))
        self.assertEqual(first, second)
        records = list(c._rctx.cache._store.values())
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0].partial)
        self.assertEqual(records[0].retrieval_state, rr.PARTIAL)
        self.assertIn("PARTIAL", c.retrieval_operational_states)


class TestSecurity(_Base):
    def test_cache_holds_no_credentials(self):
        c = HSDESClient()
        c._get_json = AsyncMock(return_value={"data": [{"id": "1"}]})
        secret_record = {"id": "1", "Authorization": "Bearer SECRET123",
                         "token": "TTT", "cookie": "C", "title": "ok"}
        with patch.object(c, "_normalize", return_value=secret_record):
            asyncio.run(c.get_article("1"))
        blob = ""
        for rec in c._rctx.cache._store.values():
            blob += str(rec.value) + str(rec.to_meta())
        for leak in ("SECRET123", "TTT"):
            self.assertNotIn(leak, blob)


class TestFeatureFlagOff(_Base):
    def test_off_preserves_legacy_and_no_context(self):
        Config.NEXUS_ENABLE_RETRIEVAL_CACHE = False
        c = HSDESClient()
        c._get_json = AsyncMock(side_effect=FakeHTTPError(503))
        out = asyncio.run(c.get_article("1"))
        self.assertIsNone(c._rctx)  # no context created when flag off
        self.assertIn("error", out)
        self.assertNotIn("retrieval_state", out)  # legacy error shape


if __name__ == "__main__":
    unittest.main()
