"""Retrieval resilience: read-only cache, throttling classification, bounded
retry/backoff, and a process-local circuit breaker.

All primitives are additive and feature-flagged (default OFF). They change NO RCA,
confidence, owner, decoder or Golden logic. Operational states (CACHE_HIT, THROTTLED,
CIRCUIT_OPEN, ...) are never RCA evidence and never affect confidence.

Security: the cache never stores credentials, Kerberos tickets, authorization headers,
cookies or write responses. Failures (auth/throttle/server error/enumeration failure)
are never cached as successful results.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from .redaction import redact_deep as _central_redact_deep, redact_text as _central_redact_text

# ---- Retrieval classification states ----
SUCCESS = "SUCCESS"
AUTH_FAILURE = "AUTH_FAILURE"
THROTTLED = "THROTTLED"
RATE_LIMITED = "RATE_LIMITED"
TIMEOUT = "TIMEOUT"
SERVER_ERROR = "SERVER_ERROR"
ENUMERATION_FAILED = "ENUMERATION_FAILED"
DOWNLOAD_FAILED = "DOWNLOAD_FAILED"
GENUINELY_NO_ATTACHMENTS = "GENUINELY_NO_ATTACHMENTS"
PARTIAL = "PARTIAL"
UNKNOWN = "UNKNOWN"

# Transient states eligible for retry.
_TRANSIENT = frozenset({THROTTLED, RATE_LIMITED, TIMEOUT, SERVER_ERROR})
# States that must never be cached as a successful result.
_NON_CACHEABLE = frozenset({AUTH_FAILURE, THROTTLED, RATE_LIMITED, TIMEOUT,
                            SERVER_ERROR, ENUMERATION_FAILED, DOWNLOAD_FAILED, UNKNOWN})
_SECRET_KEYS = {"authorization", "cookie", "set-cookie", "token", "password",
                "kerberos", "ticket", "credentials", "api_key", "apikey"}
_SECRET_TEXT_RE = re.compile(
    r"(?i)(\b(?:authorization\s*:\s*bearer|bearer|password|passwd|token|"
    r"client[_ -]?secret|api[_ -]?key|set-cookie|kerberos ticket)\b\s*[:=]?\s*)"
    r"([^\s,;]+)")


def classify_retrieval(status_code: Optional[int] = None, exc: Optional[BaseException] = None,
                       retry_after: Optional[float] = None) -> str:
    """Classify a retrieval outcome. Throttling is distinguished from auth failure:
    a 429/503 is transient throttling/rate-limiting, not bad credentials."""
    if status_code is not None:
        if status_code == 429:
            return RATE_LIMITED
        if status_code == 503:
            return THROTTLED
        if status_code in (500, 502, 504):
            return SERVER_ERROR
        if status_code in (401, 403):
            # A 401/403 with Retry-After is the backend shedding load, not creds.
            return THROTTLED if retry_after is not None else AUTH_FAILURE
        if 200 <= status_code < 300:
            return SUCCESS
    if exc is not None:
        name = type(exc).__name__.lower()
        if "timeout" in name:
            return TIMEOUT
        if "connect" in name or "network" in name:
            return SERVER_ERROR
    return UNKNOWN


def is_transient(state: str) -> bool:
    return state in _TRANSIENT


def should_retry(state: str, attempt: int, max_attempts: int) -> bool:
    """Retry only transient states, bounded by max_attempts. Never retry auth
    denial, invalid id, unsupported op or deterministic parse failure."""
    return is_transient(state) and attempt < max_attempts


def compute_backoff(attempt: int, initial_s: float, max_s: float,
                    retry_after: Optional[float] = None) -> float:
    """Exponential backoff; honor Retry-After but cap at max_s."""
    if retry_after is not None:
        return max(0.0, min(float(retry_after), max_s))
    delay = initial_s * (2 ** max(0, attempt - 1))
    return min(delay, max_s)


def _strip_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if k.lower() in _SECRET_KEYS else _strip_secrets(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [_strip_secrets(v) for v in value]
    if isinstance(value, str):
        return _SECRET_TEXT_RE.sub(r"\1[REDACTED]", value)
    return value


# Assignment-shaped credentials in free text (ticket comments, descriptions).
# Requires an explicit ':' or '=' so prose like "password policy" is untouched.
_CREDENTIAL_ASSIGNMENT_RE = re.compile(
    r"(?i)(\b(?:password|passwd|pwd|pass|client[_ -]?secret|api[_ -]?key|access[_ -]?token|"
    r"refresh[_ -]?token|secret)\b\s*[:=]\s*[\"']?|\bbearer\s+)"
    r"([^\s\"',;|<>]+)")


def redact_credential_text(text: Any) -> Any:
    """Replace credential values in free text with [REDACTED] (central boundary)."""
    return _central_redact_text(text)


def redact_ticket_text(target: Any) -> Any:
    """Redact credential-shaped values everywhere in a ticket dict, including the verbatim
    ``raw`` HSDES record, in a copy (the central redaction boundary)."""
    if not isinstance(target, dict):
        return target
    return _central_redact_deep(target)


def _hash(value: Any) -> str:
    if isinstance(value, (bytes, bytearray)):
        return hashlib.sha256(bytes(value)).hexdigest()[:32]
    try:
        blob = json.dumps(value, sort_keys=True, default=str)
    except Exception:
        blob = str(value)
    return hashlib.sha256(blob.encode("utf-8", "replace")).hexdigest()[:32]


def _size_of(value: Any) -> int:
    if value is None:
        return 0
    if isinstance(value, (bytes, bytearray)):
        return len(value)
    if isinstance(value, str):
        return len(value)
    try:
        return len(json.dumps(value, default=str))
    except Exception:
        return len(str(value))


@dataclass
class CacheRecord:
    cache_key: str
    source: str
    created_at: float
    expires_at: float
    content_hash: str
    retrieval_state: str
    partial: bool
    configuration_fingerprint: str
    source_metadata: Dict[str, Any] = field(default_factory=dict)
    size_bytes: int = 0
    value: Any = None

    def to_meta(self) -> Dict[str, Any]:
        m = asdict(self)
        m.pop("value", None)
        return m


class RetrievalCache:
    """Bounded, read-only, in-memory retrieval cache with TTL and secret stripping."""

    def __init__(self, ttl_s: float = 300.0, max_bytes: int = 50_000_000,
                 now: Callable[[], float] = time.time):
        self.ttl_s = ttl_s
        self.max_bytes = max_bytes
        self._now = now
        self._store: Dict[str, CacheRecord] = {}
        self._bytes = 0

    @staticmethod
    def make_key(hsd_id: str = "", tenant: str = "", artifact_id: str = "",
                 retrieval_type: str = "", config_fingerprint: str = "") -> str:
        parts = "|".join([hsd_id, tenant, artifact_id, retrieval_type, config_fingerprint])
        return hashlib.sha256(parts.encode("utf-8")).hexdigest()[:40]

    def get(self, key: str) -> Optional[CacheRecord]:
        rec = self._store.get(key)
        if rec is None:
            return None
        if self._now() >= rec.expires_at:
            self._evict(key)
            return None
        return rec

    def set(self, key: str, value: Any, *, source: str, retrieval_state: str,
            partial: bool, config_fingerprint: str,
            source_metadata: Optional[Dict[str, Any]] = None,
            ttl_s: Optional[float] = None) -> Optional[CacheRecord]:
        """Cache only genuine successes (or a short-TTL genuine-zero negative cache).
        Returns the record, or None if the state is not cacheable."""
        if retrieval_state in _NON_CACHEABLE:
            return None
        clean = _strip_secrets(value)
        ttl = ttl_s if ttl_s is not None else self.ttl_s
        if retrieval_state == GENUINELY_NO_ATTACHMENTS:
            ttl = min(ttl, 30.0)  # short bounded negative cache
        now = self._now()
        blob_len = _size_of(clean)
        if blob_len > self.max_bytes:
            return None
        self._make_room(blob_len)
        rec = CacheRecord(
            cache_key=key, source=source, created_at=now, expires_at=now + ttl,
            content_hash=_hash(clean), retrieval_state=retrieval_state, partial=partial,
            configuration_fingerprint=config_fingerprint,
            source_metadata=_strip_secrets(source_metadata or {}), size_bytes=blob_len,
            value=clean)
        self._store[key] = rec
        self._bytes += blob_len
        return rec

    def _evict(self, key: str) -> None:
        rec = self._store.pop(key, None)
        if rec:
            self._bytes -= rec.size_bytes

    def _make_room(self, incoming: int) -> None:
        # Simple oldest-first eviction to stay under the byte cap.
        while self._store and self._bytes + incoming > self.max_bytes:
            oldest = min(self._store.values(), key=lambda r: r.created_at)
            self._evict(oldest.cache_key)

    def clear(self) -> None:
        self._store.clear()
        self._bytes = 0


class RequestDeduplicator:
    """Per-run dedup: repeated requests for the same resource share one result."""

    def __init__(self):
        self._results: Dict[str, Any] = {}
        self.source_retrieval_count = 0

    def get_or_call(self, key: str, fn: Callable[[], Any]) -> Tuple[Any, bool]:
        if key in self._results:
            return self._results[key], True
        self.source_retrieval_count += 1
        out = fn()
        self._results[key] = out
        return out, False

    def has(self, key: str) -> bool:
        return key in self._results

    def get(self, key: str) -> Any:
        return self._results.get(key)

    def put(self, key: str, value: Any) -> None:
        self._results[key] = value


# ---- Circuit breaker ----
CLOSED = "CLOSED"
OPEN = "OPEN"
HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Process-local circuit breaker. Opens after N consecutive transient failures;
    after cooldown allows a single HALF_OPEN probe."""

    def __init__(self, failure_threshold: int = 5, cooldown_s: float = 60.0,
                 now: Callable[[], float] = time.monotonic):
        self.failure_threshold = failure_threshold
        self.cooldown_s = cooldown_s
        self._now = now
        self._failures = 0
        self._opened_at = 0.0
        self._state = CLOSED
        self._probe_inflight = False

    @property
    def state(self) -> str:
        if self._state == OPEN and (self._now() - self._opened_at) >= self.cooldown_s:
            self._state = HALF_OPEN
            self._probe_inflight = False
        return self._state

    def allow_request(self) -> bool:
        st = self.state
        if st == CLOSED:
            return True
        if st == HALF_OPEN:
            if self._probe_inflight:
                return False  # only one probe at a time
            self._probe_inflight = True
            return True
        return False  # OPEN

    def record_success(self) -> None:
        self._failures = 0
        self._state = CLOSED
        self._probe_inflight = False

    def record_failure(self, state: str = SERVER_ERROR) -> None:
        if not is_transient(state):
            return  # only sustained transient backend failures open the circuit
        if self._state == HALF_OPEN:
            self._state = OPEN
            self._opened_at = self._now()
            self._probe_inflight = False
            return
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._state = OPEN
            self._opened_at = self._now()


def batch_should_pause(circuit: CircuitBreaker) -> bool:
    return circuit.state == OPEN


BATCH_PAUSED_BACKEND_THROTTLING = "BATCH_PAUSED_BACKEND_THROTTLING"
BACKEND_CIRCUIT_OPEN = "BACKEND_CIRCUIT_OPEN"


# ---- Per-HSD retrieval context + async resilient executor ----
@dataclass
class RetrievalContext:
    cache: RetrievalCache
    dedup: RequestDeduplicator
    circuit: CircuitBreaker
    config_fingerprint: str = ""
    operational_states: List[str] = field(default_factory=list)
    backend_calls: int = 0
    inflight: Dict[str, Any] = field(default_factory=dict)


def config_fingerprint(*parts: Any) -> str:
    """Stable fingerprint of the retrieval configuration (no secrets)."""
    blob = "|".join(str(p) for p in parts)
    return hashlib.sha256(blob.encode("utf-8", "replace")).hexdigest()[:16]


def new_context(ttl_s: float = 300.0, max_bytes: int = 50_000_000,
                failure_threshold: int = 5, cooldown_s: float = 60.0,
                config_fingerprint: str = "") -> RetrievalContext:
    return RetrievalContext(
        cache=RetrievalCache(ttl_s=ttl_s, max_bytes=max_bytes),
        dedup=RequestDeduplicator(),
        circuit=CircuitBreaker(failure_threshold=failure_threshold, cooldown_s=cooldown_s),
        config_fingerprint=config_fingerprint)


def status_and_retry_after(exc: BaseException) -> Tuple[Optional[int], Optional[float]]:
    """Extract an HTTP status code + Retry-After from an httpx/requests error,
    without exposing any credential/token header."""
    resp = getattr(exc, "response", None)
    status = getattr(resp, "status_code", None)
    retry_after: Optional[float] = None
    headers = getattr(resp, "headers", None)
    if headers is not None:
        try:
            ra = headers.get("Retry-After")
        except Exception:
            ra = None
        if ra is not None:
            try:
                retry_after = float(ra)
            except (TypeError, ValueError):
                retry_after = None
    return status, retry_after


async def resilient_fetch(ctx: RetrievalContext, key: str, retrieval_type: str,
                          fetch: Callable[[], Any], *, max_attempts: int = 3,
                          backoff_initial_s: float = 1.0, backoff_max_s: float = 30.0,
                          allow_negative_zero: bool = False,
                          is_genuine_zero: Optional[Callable[[Any], bool]] = None,
                          is_partial: Optional[Callable[[Any], bool]] = None,
                          sleep: Optional[Callable[[float], Any]] = None) -> Tuple[Any, str, Optional[BaseException]]:
    """Run an async backend ``fetch`` with cache/dedup/retry/circuit protection.

    Returns ``(value, state, last_exception)``. On SUCCESS the value is the backend
    result; failures never raise and never fabricate content.
    """
    import asyncio
    _sleep = sleep or asyncio.sleep

    loop = asyncio.get_running_loop()
    rec = ctx.cache.get(key)
    if rec is not None:
        ctx.operational_states.append("CACHE_HIT")
        if rec.partial:
            ctx.operational_states.append(PARTIAL)
        return rec.value, PARTIAL if rec.partial else SUCCESS, None
    pending = ctx.inflight.get(key)
    if pending is not None:
        ctx.operational_states.append("REQUEST_DEDUPLICATED")
        return await pending

    shared = loop.create_future()
    ctx.inflight[key] = shared
    if not ctx.circuit.allow_request():
        ctx.operational_states.append("CIRCUIT_OPEN")
        outcome = (None, BACKEND_CIRCUIT_OPEN, None)
        shared.set_result(outcome)
        ctx.inflight.pop(key, None)
        return outcome

    ctx.operational_states.append("CACHE_MISS")
    attempt = 0
    last_exc: Optional[BaseException] = None
    try:
        while True:
            attempt += 1
            try:
                ctx.backend_calls += 1
                value = await fetch()
            except asyncio.CancelledError:
                outcome = (None, TIMEOUT, None)
                if not shared.done():
                    shared.set_result(outcome)
                raise
            except Exception as exc:
                last_exc = exc
                status, retry_after = status_and_retry_after(exc)
                state = classify_retrieval(status_code=status, exc=exc, retry_after=retry_after)
                if state in (THROTTLED, RATE_LIMITED):
                    ctx.operational_states.append(state)
                ctx.circuit.record_failure(state)
                if should_retry(state, attempt, max_attempts):
                    if ctx.circuit.state == OPEN:
                        ctx.operational_states.append("CIRCUIT_OPEN")
                        outcome = (None, BACKEND_CIRCUIT_OPEN, exc)
                        if not shared.done():
                            shared.set_result(outcome)
                        return outcome
                    await _sleep(compute_backoff(attempt, backoff_initial_s, backoff_max_s, retry_after))
                    continue
                outcome = (None, state, exc)
                if not shared.done():
                    shared.set_result(outcome)
                return outcome
            ctx.circuit.record_success()
            genuine_zero = bool(is_genuine_zero and is_genuine_zero(value))
            partial = bool(is_partial and is_partial(value))
            st = (GENUINELY_NO_ATTACHMENTS if genuine_zero and allow_negative_zero
                  else PARTIAL if partial else SUCCESS)
            try:
                ctx.cache.set(key, value, source=f"hsdes:{retrieval_type}", retrieval_state=st,
                              partial=partial, config_fingerprint=ctx.config_fingerprint)
            except Exception:
                ctx.operational_states.append("CACHE_FAILURE")
            if partial:
                ctx.operational_states.append(PARTIAL)
            outcome = (value, PARTIAL if partial else SUCCESS, None)
            if not shared.done():
                shared.set_result(outcome)
            return outcome
    finally:
        if ctx.inflight.get(key) is shared:
            ctx.inflight.pop(key, None)

