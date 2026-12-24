"""Retrieval resilience: cache, classification, retry/backoff, circuit breaker."""
import asyncio
import unittest

from app import retrieval_resilience as rr


class _Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, dt):
        self.t += dt


class TestCache(unittest.TestCase):
    def setUp(self):
        self.clock = _Clock()
        self.cache = rr.RetrievalCache(ttl_s=100, max_bytes=1_000_000, now=self.clock)

    def test_miss_then_hit(self):
        k = rr.RetrievalCache.make_key(hsd_id="1", retrieval_type="article", config_fingerprint="cfgA")
        self.assertIsNone(self.cache.get(k))
        self.cache.set(k, {"title": "x"}, source="hsdes", retrieval_state=rr.SUCCESS,
                       partial=False, config_fingerprint="cfgA")
        self.assertIsNotNone(self.cache.get(k))

    def test_ttl_expiry(self):
        k = "k1"
        self.cache.set(k, {"a": 1}, source="s", retrieval_state=rr.SUCCESS, partial=False,
                       config_fingerprint="c")
        self.clock.advance(101)
        self.assertIsNone(self.cache.get(k))

    def test_config_fingerprint_changes_key(self):
        a = rr.RetrievalCache.make_key(hsd_id="1", retrieval_type="article", config_fingerprint="A")
        b = rr.RetrievalCache.make_key(hsd_id="1", retrieval_type="article", config_fingerprint="B")
        self.assertNotEqual(a, b)

    def test_content_hash_changes(self):
        r1 = self.cache.set("k", {"v": 1}, source="s", retrieval_state=rr.SUCCESS,
                            partial=False, config_fingerprint="c")
        r2 = self.cache.set("k2", {"v": 2}, source="s", retrieval_state=rr.SUCCESS,
                            partial=False, config_fingerprint="c")
        self.assertNotEqual(r1.content_hash, r2.content_hash)

    def test_partial_preserved(self):
        self.cache.set("kp", {"text": "..."}, source="s", retrieval_state=rr.PARTIAL,
                       partial=True, config_fingerprint="c")
        rec = self.cache.get("kp")
        self.assertTrue(rec.partial)
        self.assertEqual(rec.retrieval_state, rr.PARTIAL)

    def test_genuine_zero_negative_cache_short_ttl(self):
        rec = self.cache.set("kz", [], source="s", retrieval_state=rr.GENUINELY_NO_ATTACHMENTS,
                             partial=False, config_fingerprint="c", ttl_s=100)
        self.assertLessEqual(rec.expires_at - rec.created_at, 30.0)

    def test_enumeration_failure_not_cached(self):
        self.assertIsNone(self.cache.set("ke", [], source="s",
                          retrieval_state=rr.ENUMERATION_FAILED, partial=False, config_fingerprint="c"))

    def test_auth_failure_not_cached(self):
        self.assertIsNone(self.cache.set("ka", {}, source="s",
                          retrieval_state=rr.AUTH_FAILURE, partial=False, config_fingerprint="c"))

    def test_throttle_not_cached(self):
        for st in (rr.THROTTLED, rr.RATE_LIMITED, rr.TIMEOUT, rr.SERVER_ERROR):
            self.assertIsNone(self.cache.set("k", {}, source="s", retrieval_state=st,
                              partial=False, config_fingerprint="c"))

    def test_no_credentials_in_cache(self):
        self.cache.set("ks", {"Authorization": "Bearer X", "token": "secret", "title": "ok"},
                       source="s", retrieval_state=rr.SUCCESS, partial=False, config_fingerprint="c")
        rec = self.cache.get("ks")
        blob = str(rec.value) + str(rec.to_meta())
        self.assertNotIn("secret", blob)
        self.assertNotIn("Bearer X", blob)

    def test_embedded_authorization_text_is_redacted(self):
        marker = "SYNTHETIC_SECRET_MARKER_123456789"
        self.cache.set("embedded", {"full_text": f"Authorization: Bearer {marker}"},
                       source="s", retrieval_state=rr.SUCCESS, partial=False,
                       config_fingerprint="c")
        self.assertNotIn(marker, str(self.cache.get("embedded").value))

    def test_cache_failure_does_not_crash(self):
        # Oversized payload simply isn't cached; no exception.
        small = rr.RetrievalCache(ttl_s=10, max_bytes=1, now=self.clock)
        self.assertIsNone(small.set("k", {"big": "x" * 1000}, source="s",
                          retrieval_state=rr.SUCCESS, partial=False, config_fingerprint="c"))


class TestClassification(unittest.TestCase):
    def test_429_rate_limited(self):
        self.assertEqual(rr.classify_retrieval(status_code=429), rr.RATE_LIMITED)

    def test_503_throttled(self):
        self.assertEqual(rr.classify_retrieval(status_code=503), rr.THROTTLED)

    def test_401_without_retry_after_is_auth(self):
        self.assertEqual(rr.classify_retrieval(status_code=401), rr.AUTH_FAILURE)

    def test_401_with_retry_after_is_throttle(self):
        self.assertEqual(rr.classify_retrieval(status_code=401, retry_after=5), rr.THROTTLED)

    def test_timeout_exception(self):
        self.assertEqual(rr.classify_retrieval(exc=TimeoutError("t")), rr.TIMEOUT)

    def test_transient_sets(self):
        self.assertTrue(rr.is_transient(rr.THROTTLED))
        self.assertFalse(rr.is_transient(rr.AUTH_FAILURE))


class TestRetryBackoff(unittest.TestCase):
    def test_retry_only_transient(self):
        self.assertTrue(rr.should_retry(rr.THROTTLED, 1, 3))
        self.assertFalse(rr.should_retry(rr.AUTH_FAILURE, 1, 3))

    def test_bounded_retry_count(self):
        self.assertFalse(rr.should_retry(rr.THROTTLED, 3, 3))

    def test_retry_after_honored_and_capped(self):
        self.assertEqual(rr.compute_backoff(1, 1.0, 10.0, retry_after=5), 5.0)
        self.assertEqual(rr.compute_backoff(1, 1.0, 10.0, retry_after=999), 10.0)

    def test_exponential_capped(self):
        self.assertEqual(rr.compute_backoff(1, 1.0, 10.0), 1.0)
        self.assertEqual(rr.compute_backoff(2, 1.0, 10.0), 2.0)
        self.assertEqual(rr.compute_backoff(10, 1.0, 10.0), 10.0)


class TestDeduplication(unittest.TestCase):
    def test_request_deduplicated(self):
        d = rr.RequestDeduplicator()
        calls = {"n": 0}

        def fn():
            calls["n"] += 1
            return "article"

        v1, dup1 = d.get_or_call("1", fn)
        v2, dup2 = d.get_or_call("1", fn)
        self.assertEqual(v1, v2)
        self.assertFalse(dup1)
        self.assertTrue(dup2)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(d.source_retrieval_count, 1)


class TestResilientFetchSingleFlight(unittest.IsolatedAsyncioTestCase):
    async def test_expired_cache_does_not_return_stale_dedup_value(self):
        clock = _Clock()
        context = rr.new_context(ttl_s=10)
        context.cache._now = clock
        calls = []

        async def fetch():
            calls.append(len(calls) + 1)
            return {"revision": len(calls)}

        first = await rr.resilient_fetch(context, "k", "article", fetch)
        clock.advance(11)
        second = await rr.resilient_fetch(context, "k", "article", fetch)
        self.assertEqual(first[0], {"revision": 1})
        self.assertEqual(second[0], {"revision": 2})
        self.assertEqual(len(calls), 2)

    async def test_concurrent_same_key_uses_one_backend_request(self):
        context = rr.new_context()
        calls = []

        async def fetch():
            calls.append(1)
            await asyncio.sleep(0.03)
            return {"article": "same"}

        results = await asyncio.gather(*[
            rr.resilient_fetch(context, "same", "article", fetch) for _ in range(2)])
        self.assertEqual(len(calls), 1)
        self.assertEqual(results[0][0], results[1][0])


class TestCircuitBreaker(unittest.TestCase):
    def setUp(self):
        self.clock = _Clock()
        self.cb = rr.CircuitBreaker(failure_threshold=3, cooldown_s=10, now=self.clock)

    def test_closed_to_open(self):
        for _ in range(3):
            self.cb.record_failure(rr.THROTTLED)
        self.assertEqual(self.cb.state, rr.OPEN)

    def test_open_blocks_calls(self):
        for _ in range(3):
            self.cb.record_failure(rr.SERVER_ERROR)
        self.assertFalse(self.cb.allow_request())

    def test_half_open_single_probe(self):
        for _ in range(3):
            self.cb.record_failure(rr.THROTTLED)
        self.clock.advance(11)
        self.assertEqual(self.cb.state, rr.HALF_OPEN)
        self.assertTrue(self.cb.allow_request())   # one probe
        self.assertFalse(self.cb.allow_request())  # no second simultaneous probe

    def test_successful_probe_closes(self):
        for _ in range(3):
            self.cb.record_failure(rr.THROTTLED)
        self.clock.advance(11)
        self.cb.allow_request()
        self.cb.record_success()
        self.assertEqual(self.cb.state, rr.CLOSED)

    def test_failed_probe_reopens(self):
        for _ in range(3):
            self.cb.record_failure(rr.THROTTLED)
        self.clock.advance(11)
        self.cb.allow_request()
        self.cb.record_failure(rr.THROTTLED)
        self.assertEqual(self.cb.state, rr.OPEN)

    def test_non_transient_does_not_open(self):
        for _ in range(5):
            self.cb.record_failure(rr.AUTH_FAILURE)
        self.assertEqual(self.cb.state, rr.CLOSED)


class TestBulkPause(unittest.TestCase):
    def test_pause_when_open(self):
        clock = _Clock()
        cb = rr.CircuitBreaker(failure_threshold=2, cooldown_s=10, now=clock)
        cb.record_failure(rr.THROTTLED)
        cb.record_failure(rr.THROTTLED)
        self.assertTrue(rr.batch_should_pause(cb))

    def test_resume_skips_completed(self):
        completed = {"100", "101"}
        batch = ["100", "101", "102"]
        remaining = [h for h in batch if h not in completed]
        self.assertEqual(remaining, ["102"])


class TestFeatureFlagOff(unittest.TestCase):
    def test_flag_default_off(self):
        from app.config import Config
        self.assertFalse(Config.NEXUS_ENABLE_RETRIEVAL_CACHE)


class TestRouterCacheIntegration(unittest.TestCase):
    def setUp(self):
        from app.config import Config
        self._saved = Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True

    def tearDown(self):
        from app.config import Config
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = self._saved

    def test_router_records_operational_states_without_affecting_evidence(self):
        from app import intent_router as ir
        res = ir.route_and_execute(
            None, None, "MCA bank 20 status 0x90",
            context={"operational_states": ["CACHE_HIT", "REQUEST_DEDUPLICATED"]})
        self.assertIn("CACHE_HIT", res.operational_states)
        # Operational states never become RCA evidence.
        for rec in res.merged_evidence:
            self.assertNotIn("CACHE_HIT", str(rec))

    def test_router_does_not_fetch_hsdes(self):
        # The router operates on already-retrieved evidence text; it holds no
        # client and cannot trigger a duplicate HSDES retrieval.
        from app import intent_router as ir
        import inspect
        src = inspect.getsource(ir)
        for forbidden in ("get_article", "list_attachments", "httpx", "requests.request"):
            self.assertNotIn(forbidden, src)


if __name__ == "__main__":
    unittest.main()
