"""Read-only retrieval and classification for cluster log-extractor ZIPs."""

from __future__ import annotations

import io
import json
import asyncio
import platform as host_platform
import re
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from urllib.parse import quote, urlparse

import httpx

from .config import config
from .products import PLATFORM_TAXONOMY, normalize_platform
from .redaction import redact_text
from .tls_security import (SOURCE_SYSTEM_STORE, TLSConfigurationError, TrustResolution,
                           resolve_extractor_trust)

try:
    import requests
    from requests.adapters import HTTPAdapter
except Exception:
    requests = None
    HTTPAdapter = None

try:
    if host_platform.system() == "Windows":
        from requests_negotiate_sspi import HttpNegotiateAuth
        _NEGOTIATE_KIND = "windows-negotiate"
    else:
        from requests_kerberos import HTTPKerberosAuth
        _NEGOTIATE_KIND = "kerberos"
except Exception:
    try:
        from requests_kerberos import HTTPKerberosAuth
        _NEGOTIATE_KIND = "kerberos"
    except Exception:
        _NEGOTIATE_KIND = "unavailable"


# Cluster node grammar: two-letter site/fleet prefix, two digits, platform
# segment, three digits, node-type segment, and four-digit ordinal. This covers
# observed cs/fl forms without hard-coding a particular prefix.
_HOST_RE = re.compile(
    r"\b([a-z]{2}\d{2}[a-z]{2}\d{3}[a-z]{2}\d{4})\b",
    re.IGNORECASE,
)
_FILE_TYPES = {
    "bmc-eventlog.txt": "EVENTLOG",
    "bmc-journal.txt": "BMC_JOURNAL",
    "bmc-raw-serial-console.txt": "RAW_SOL",
    "bmc-serial-console.txt": "SOL",
    "operating-system.txt": "OS_LOG",
}
_HEADER_ONLY_LINES = {
    "event_time,message",
    "collection_time,bmc_time,message",
    "@timestamp,kubernetes.container_name,log",
}
_TIMEOUT_DETAIL = (
    "Log Extractor builds the full archive before responding; large time windows "
    "can take several minutes. If this recurs, consider a longer timeout or a narrower time window."
)


class LogExtractorHTTPError(RuntimeError):
    def __init__(self, status: int, diagnostics: Dict[str, Any], body: str = ""):
        self.status = status
        self.diagnostics = diagnostics
        self.body = body[:1000]
        super().__init__(f"HTTP {status}: {self.body}")


def _failure_category(exc: BaseException) -> str:
    if isinstance(exc, TLSConfigurationError):
        return str(exc) or "TLS_TRUST_NOT_CONFIGURED"
    text = str(exc).lower()
    if isinstance(exc, LogExtractorHTTPError):
        if exc.status in {401, 403} or "login" in text or "auth" in text:
            return "AUTH_REQUIRED"
        if 400 <= exc.status < 500:
            # 404/400 no-data/unknown-cluster semantics are not contractual yet.
            return "RETENTION_MISS" if exc.status in {410, 422} else "HTTP_ERROR"
        return "HTTP_ERROR"
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)) or (requests is not None and isinstance(exc, requests.Timeout)) or "timeout" in text or "timed out" in text:
        return "TIMEOUT"
    if "ssl" in text or "certificate" in text or "tls" in text:
        return "TLS_FAILURE"
    if "authentication" in text or "negotiate" in text or "kerberos" in text:
        return "AUTH_REQUIRED"
    return "DOWNLOAD_FAILED"


def _failure_detail(exc: BaseException) -> str:
    return _TIMEOUT_DETAIL if _failure_category(exc) == "TIMEOUT" else f"{type(exc).__name__}: {exc}"


_RETRYABLE_HTTP_STATUS = {429, 502, 503, 504}
_RETRYABLE_CONN_MARKERS = (
    "connection reset", "connection aborted", "connection refused",
    "temporarily unavailable", "econnreset", "connection error",
    "remote end closed", "server disconnected", "read timed out", "timed out",
)


def _is_retryable(exc: BaseException) -> bool:
    """Retry only transient failures: timeout, transient connection drops, and
    transient HTTP 429/502/503/504. Never retry auth/authorization failures,
    invalid requests, TLS failures, retention misses, or header-only responses."""
    if isinstance(exc, TLSConfigurationError):
        return False
    if isinstance(exc, LogExtractorHTTPError):
        return exc.status in _RETRYABLE_HTTP_STATUS
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in _RETRYABLE_HTTP_STATUS
    if _failure_category(exc) == "TIMEOUT":
        return True
    text = str(exc).lower()
    if "ssl" in text or "certificate" in text or "auth" in text or "negotiate" in text:
        return False
    return any(marker in text for marker in _RETRYABLE_CONN_MARKERS)


def _suggest_alternative_windows(start: Optional[datetime], end: Optional[datetime]) -> list:
    """Preview-only candidate windows for warm/older data. NEVER executed; the
    user must select one explicitly. No uncontrolled nearest-date guessing."""
    if not start or not end or end <= start:
        return []
    span = end - start
    center = start + span / 2
    return [
        {"label": "wider (2x) around the same center",
         "tstart": (center - span).isoformat(sep=" "),
         "tend": (center + span).isoformat(sep=" ")},
        {"label": "previous adjacent window",
         "tstart": (start - span).isoformat(sep=" "),
         "tend": start.isoformat(sep=" ")},
        {"label": "next adjacent window",
         "tstart": end.isoformat(sep=" "),
         "tend": (end + span).isoformat(sep=" ")},
    ]


def _alt_window_block(start: Optional[datetime], end: Optional[datetime],
                      source: str, warning: str) -> Dict[str, Any]:
    return {
        "original": {
            "tstart": start.isoformat(sep=" ") if start else "",
            "tend": end.isoformat(sep=" ") if end else "",
            "source": source, "provenance_warning": warning,
        },
        "candidates": _suggest_alternative_windows(start, end),
        "note": ("Preview only — candidate windows are NOT executed automatically. "
                 "Select a window explicitly to retry; the original failure is preserved as provenance."),
    }


def resolve_cluster(platform: str, hostname: str = "") -> str:
    """Prefer confirmed node membership; platform mapping is only a fallback."""
    try:
        node_mapping = json.loads(config.NEXUS_NODE_CLUSTER_MAP or "{}")
    except (TypeError, ValueError):
        node_mapping = {}
    if isinstance(node_mapping, dict):
        node_cluster = node_mapping.get(hostname.lower())
        if node_cluster:
            return str(node_cluster)
    try:
        configured = json.loads(config.NEXUS_CLUSTER_MAP or "{}")
    except (TypeError, ValueError):
        configured = {}
    taxonomy_mapping = {
        str(key).upper(): str(entry.get("cluster"))
        for key, entry in PLATFORM_TAXONOMY.items()
        if entry.get("cluster")
    }
    mapping = {**taxonomy_mapping, **{str(k).upper(): str(v) for k, v in configured.items()}}
    normalized = normalize_platform(platform)
    return mapping.get(normalized, "") if normalized else ""


def extract_cluster_hostname(*values: Any) -> str:
    """Find a cluster hostname in Phoenix fields, title, or ticket text."""
    for value in values:
        match = _HOST_RE.search(str(value or ""))
        if match:
            return match.group(1).lower()
    return ""


def _timestamp(value: Any) -> Optional[datetime]:
    text = str(value or "").strip()
    if not text:
        return None
    text = text.replace("Z", "+00:00")
    for parser in (datetime.fromisoformat,):
        try:
            parsed = parser(text)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def timestamp_to_epoch(value: datetime, unit: str) -> int:
    """Convert an aware timestamp to the explicitly configured endpoint unit."""
    normalized = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    seconds = normalized.astimezone(timezone.utc).timestamp()
    if unit == "seconds":
        return int(seconds)
    if unit == "milliseconds":
        return int(seconds * 1000)
    raise ValueError(f"Unsupported Log Extractor timestamp unit: {unit}")


def auth_diagnostics(response: Any, *, credentials_supplied: bool = False,
                     authentication: str = "anonymous internal access") -> Dict[str, Any]:
    """Return safe response/auth facts without serializing headers or cookies."""
    raw_url = getattr(response, "url", "")
    response_url = str(raw_url or "")
    parsed_url = urlparse(response_url)
    final_host = getattr(raw_url, "host", "") or parsed_url.hostname or ""
    return {
        "redirect_chain": [str(item.url) for item in getattr(response, "history", [])],
        "final_host": final_host,
        "http_status": getattr(response, "status_code", None),
        "content_type": getattr(response, "headers", {}).get("content-type", ""),
        "credentials_supplied": credentials_supplied,
        "authentication": authentication,
    }


def select_authentication() -> Dict[str, Any]:
    """Select only configured enterprise auth; never fall back to browser cookies."""
    mode = str(config.NEXUS_LOG_EXTRACTOR_AUTH_MODE or "anonymous").lower()
    if mode in {"auto", "kerberos", "negotiate", "spnego"}:
        return {
            "mode": mode,
            "authentication": "Windows integrated authentication" if _NEGOTIATE_KIND == "windows-negotiate" else "Kerberos/SPNEGO",
            "available": requests is not None and _NEGOTIATE_KIND != "unavailable",
            "credentials_supplied": False,
        }
    if mode == "token":
        return {
            "mode": mode,
            "authentication": "OAuth bearer token",
            "available": bool(config.NEXUS_LOG_EXTRACTOR_TOKEN),
            "credentials_supplied": bool(config.NEXUS_LOG_EXTRACTOR_TOKEN),
        }
    if mode in {"anonymous", "none", ""}:
        return {
            "mode": "anonymous",
            "authentication": "anonymous internal access",
            "available": True,
            "credentials_supplied": False,
        }
    return {"mode": mode, "authentication": "unsupported", "available": False, "credentials_supplied": False}


def _extractor_trust() -> TrustResolution:
    """Resolve Log Extractor TLS trust (extractor CA, then HSDES/Intel CA on the same
    corporate domain, then the OS store, else fail closed). Never disables verification."""
    return resolve_extractor_trust(
        extractor_url=config.NEXUS_LOG_EXTRACTOR_URL, hsdes_url=config.HSDES_BASE_URL,
        explicit_ca=config.NEXUS_LOG_EXTRACTOR_CA_BUNDLE, hsdes_ca=config.HSDES_CA_BUNDLE,
        verify=config.NEXUS_LOG_EXTRACTOR_VERIFY_TLS,
        base_dir=config.NEXUS_TLS_CA_BASE_DIR or None)


def _requests_verify() -> Any:
    """Verification argument for ``requests`` (a CA file path, or True for the OS store)."""
    return _extractor_trust().requests_verify


class _ContextAdapter(HTTPAdapter if HTTPAdapter is not None else object):
    """requests adapter that verifies against a prepared SSL context (OS store)."""

    def __init__(self, ssl_context, **kwargs):
        self._nexus_ssl_context = ssl_context
        super().__init__(**kwargs)

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = self._nexus_ssl_context
        return super().init_poolmanager(*args, **kwargs)


def _requests_get(url: str, *, params, headers, auth, timeout, trust: TrustResolution):
    if trust.source == SOURCE_SYSTEM_STORE and HTTPAdapter is not None:
        with requests.Session() as session:
            session.mount("https://", _ContextAdapter(trust.ssl_context))
            return session.get(url, params=params, headers=headers, auth=auth,
                               timeout=timeout, allow_redirects=True)
    return requests.get(url, params=params, headers=headers, auth=auth,
                        verify=trust.requests_verify, timeout=timeout, allow_redirects=True)


def tls_status() -> Dict[str, Any]:
    """Credential-free TLS posture for health: configured yes/no only."""
    try:
        _extractor_trust()
        return {"tls_configured": True}
    except TLSConfigurationError:
        return {"tls_configured": False}


def _sync_authenticated_get(url: str, params: Dict[str, Any]) -> tuple[Any, Dict[str, Any]]:
    """Perform one approved-auth request without returning headers, tokens, or cookies."""
    plan = select_authentication()
    if not plan["available"]:
        raise RuntimeError(f"Log Extractor authentication unavailable: {plan['authentication']}")
    headers = {"Accept": "application/zip, application/octet-stream, */*"}
    auth = None
    if plan["mode"] in {"auto", "kerberos", "negotiate", "spnego"}:
        auth = HttpNegotiateAuth() if _NEGOTIATE_KIND == "windows-negotiate" else HTTPKerberosAuth()
    elif plan["mode"] == "token":
        headers["Authorization"] = f"Bearer {config.NEXUS_LOG_EXTRACTOR_TOKEN}"
    trust = _extractor_trust()
    response = _requests_get(url, params=params, headers=headers, auth=auth,
                             timeout=(10, config.NEXUS_LOG_EXTRACTOR_TIMEOUT_SECONDS), trust=trust)
    if response.status_code >= 400:
        raise LogExtractorHTTPError(response.status_code, {
            "redirect_chain": [str(item.url) for item in response.history],
            "final_host": urlparse(str(response.url or "")).hostname or "",
            "http_status": response.status_code,
            "content_type": response.headers.get("content-type", ""),
            "credentials_supplied": plan["credentials_supplied"],
            "authentication": plan["authentication"],
        }, response.text)
    if response.status_code in {301, 302, 303, 307, 308}:
        raise LogExtractorHTTPError(response.status_code, {}, "redirect requires authentication")
    response_url = str(response.url or "")
    diagnostics = {
        "redirect_chain": [str(item.url) for item in response.history],
        "final_host": urlparse(response_url).hostname or "",
        "http_status": response.status_code,
        "content_type": response.headers.get("content-type", ""),
        "credentials_supplied": plan["credentials_supplied"],
        "authentication": plan["authentication"],
    }
    return response.content, diagnostics


def select_failure_timestamp(target: Optional[Dict[str, Any]]) -> tuple[Optional[datetime], str, str]:
    """Select a failure time with explicit provenance; never hide weak fallback use."""
    target = target or {}
    tag = target.get("tag_metadata") or {}
    explicit_start = target.get("test_time_start") or target.get("time_range_start")
    explicit_end = target.get("test_time_end") or target.get("time_range_end")
    if explicit_start and explicit_end:
        parsed = _timestamp(explicit_start)
        if parsed:
            return parsed, "explicit_test_time_range", ""
    for source, value in (
        ("phoenix_failure_timestamp", tag.get("failure_timestamp")),
        ("crashdump_timestamp", target.get("crashdump_timestamp")),
        ("title_timestamp", target.get("title_timestamp")),
    ):
        parsed = _timestamp(value)
        if parsed:
            return parsed, source, ""
    for key in ("created_date", "submitted_date", "open_date"):
        parsed = _timestamp(target.get(key))
        if parsed:
            return parsed, "article_created_date", "TIME_WINDOW_PROVENANCE_WEAK"
    return None, "fallback", "TIME_WINDOW_PROVENANCE_WEAK"


_TIME_RANGE_RE = re.compile(
    r"TIME\s*RANGE\s*:?[\s\r\n]+"
    r"(?P<start>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?)"
    r"\s+(?:to|[-–—])\s+"
    r"(?P<end>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?)",
    re.IGNORECASE,
)


def select_time_window(target: Optional[Dict[str, Any]]) -> tuple[Optional[datetime], Optional[datetime], str, str]:
    """Select the Log Extractor window in presighting priority order."""
    target = target or {}
    tag = target.get("tag_metadata") or {}
    explicit_start = target.get("test_time_start") or target.get("time_range_start")
    explicit_end = target.get("test_time_end") or target.get("time_range_end")
    text = "\n".join(str(target.get(key) or "") for key in ("full_text", "description", "details", "title"))
    match = _TIME_RANGE_RE.search(text)
    if match:
        start = _timestamp(match.group("start"))
        end = _timestamp(match.group("end"))
        if start and end:
            return start, end, "hsd_time_range", ""
    if explicit_start and explicit_end:
        start = _timestamp(explicit_start)
        end = _timestamp(explicit_end)
        if start and end:
            return start, end, "phoenix_test_window", ""
    phoenix_start = tag.get("test_time_start") or tag.get("time_range_start")
    phoenix_end = tag.get("test_time_end") or tag.get("time_range_end")
    if phoenix_start and phoenix_end:
        start = _timestamp(phoenix_start)
        end = _timestamp(phoenix_end)
        if start and end:
            return start, end, "phoenix_test_window", ""
    failure, source, warning = select_failure_timestamp(target)
    if failure:
        return failure - timedelta(hours=config.NEXUS_LOG_EXTRACTOR_LOOKBACK_HOURS), failure + timedelta(hours=config.NEXUS_LOG_EXTRACTOR_LOOKAHEAD_HOURS), source, warning
    return None, None, "fallback", "TIME_WINDOW_PROVENANCE_WEAK"


def _result(state: str, *, cluster: str = "", hostname: str = "", artifact: str = "LOG_EXTRACTOR",
            content: str = "", details: str = "", **extra: Any) -> Dict[str, Any]:
    return {
        "source": "LOG_EXTRACTOR",
        "artifact": artifact,
        "state": state,
        "status": state,
        "cluster": cluster,
        "hostname": hostname,
        "content": redact_text(content),
        "details": details,
        **extra,
    }


def extract_zip(data: bytes, *, cluster: str, hostname: str) -> Dict[str, Any]:
    """Extract known log members and return one parser-ready combined payload."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        names = archive.namelist()
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        return _result("ZIP_INVALID", cluster=cluster, hostname=hostname,
                       details=f"Invalid Log Extractor ZIP: {type(exc).__name__}: {exc}")
    sections = []
    extracted = []
    unknown = []
    meaningful_lines = 0
    for name in names:
        basename = name.rsplit("/", 1)[-1].lower()
        if not basename or name.endswith("/"):
            continue
        kind = _FILE_TYPES.get(basename)
        if not kind:
            unknown.append(name)
            continue
        text = archive.read(name).decode("utf-8", errors="replace")
        lines = text.splitlines()
        header_lines = sum(1 for line in lines if line.strip() in _HEADER_ONLY_LINES)
        file_meaningful_lines = sum(
            1 for line in text.splitlines()
            if line.strip() and line.strip() not in _HEADER_ONLY_LINES
        )
        meaningful_lines += file_meaningful_lines
        extracted.append({
            "file": name,
            "kind": kind,
            "bytes": len(text.encode("utf-8")),
            "line_count": len(lines),
            "header_line_count": header_lines,
            "meaningful_line_count": file_meaningful_lines,
        })
        if text.strip():
            sections.append(f"### cluster log {kind}: {name}\n{text}")
    if not extracted:
        return _result("EXTRACTED", cluster=cluster, hostname=hostname,
                       details="ZIP contained no recognized cluster log files",
                       extracted_files=[], unknown_files=unknown)
    # HTTP 200 with only headers currently means no matching data. If the
    # service later deploys distinct 404/400 responses, revisit classification.
    # BMC raw serial console is hot-only; older data may legitimately be empty.
    return _result(
        "EXTRACTED", cluster=cluster, hostname=hostname,
        content="\n\n".join(sections),
        details=f"Extracted {len(extracted)} recognized cluster log file(s)",
        extracted_files=extracted,
        unknown_files=unknown,
        evidence_found=meaningful_lines > 0,
        meaningful_lines=meaningful_lines,
    )


async def retrieve_cluster_logs(platform: str, target: Optional[Dict[str, Any]] = None,
                                *, client: Any = None) -> Dict[str, Any]:
    """Download and extract cluster logs without any live SSH or HSDES write."""
    target = target or {}
    tag = target.get("tag_metadata") or {}
    hostname = extract_cluster_hostname(
        tag.get("hostname"), tag.get("node"), target.get("hostname"), target.get("node"),
        target.get("title"), target.get("description"), target.get("full_text"),
    )
    cluster = resolve_cluster(platform, hostname)
    cluster_source = "node_override" if hostname and resolve_cluster("", hostname) else "platform_fallback"
    if not cluster:
        return _result("CLUSTER_UNSUPPORTED", details=(
            f"No cluster mapping for platform {platform or 'unknown'}; "
            "SSH_COLLECTION_REQUIRED; automated SSH is disabled"))
    if not hostname:
        return _result("NODE_UNAVAILABLE", cluster=cluster,
                       details="No cluster hostname found in Phoenix metadata or HSD text")
    start, end, timestamp_source, provenance_warning = select_time_window(target)
    timestamp, _, _ = select_failure_timestamp(target)
    if not start or not end:
        return _result("DOWNLOAD_FAILED", cluster=cluster, hostname=hostname,
                       details="No parseable failure timestamp available",
                       timestamp_source=timestamp_source, provenance_warning=provenance_warning)
    params = {
        "cluster": cluster,
        "node": hostname,
        "tstart": timestamp_to_epoch(start, config.NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT),
        "tend": timestamp_to_epoch(end, config.NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT),
    }
    attempted = ["DOWNLOAD_ATTEMPTED"]
    max_attempts = max(1, int(config.NEXUS_LOG_EXTRACTOR_MAX_ATTEMPTS))
    backoff = float(config.NEXUS_LOG_EXTRACTOR_RETRY_BACKOFF_SECONDS)
    attempts_log: list = []
    response_auth_diagnostics: Dict[str, Any] = {}

    async def _one_fetch():
        if client and hasattr(client, "fetch_cluster_logs"):
            return await client.fetch_cluster_logs(cluster, hostname, start, end), {
                "authentication": "client-provided fetcher"}
        auth_plan = select_authentication()
        if auth_plan["mode"] in {"auto", "kerberos", "negotiate", "spnego", "token"}:
            return await asyncio.to_thread(
                _sync_authenticated_get, config.NEXUS_LOG_EXTRACTOR_URL, params)
        trust = _extractor_trust()
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(config.NEXUS_LOG_EXTRACTOR_TIMEOUT_SECONDS, connect=10),
            verify=trust.ssl_context, follow_redirects=True,
        ) as http:
            response = await http.get(config.NEXUS_LOG_EXTRACTOR_URL, params=params)
            response.raise_for_status()
            return response.content, auth_diagnostics(response)

    data = None
    last_exc: Optional[BaseException] = None
    for attempt in range(1, max_attempts + 1):
        try:
            data, response_auth_diagnostics = await _one_fetch()
            attempts_log.append({"attempt": attempt, "result": "OK"})
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            retryable = _is_retryable(exc)
            attempts_log.append({
                "attempt": attempt, "result": "FAILED",
                "category": _failure_category(exc), "retryable": retryable,
                "detail": _failure_detail(exc)})
            if not retryable or attempt >= max_attempts:
                break
            if backoff > 0:
                await asyncio.sleep(backoff * attempt)

    if last_exc is not None:
        status_code = getattr(last_exc, "status", None)
        if isinstance(last_exc, httpx.HTTPStatusError):
            status_code = last_exc.response.status_code
            category = ("AUTH_REQUIRED" if status_code in {401, 403}
                        else "RETENTION_MISS" if status_code in {410, 422}
                        else "HTTP_ERROR")
        else:
            category = _failure_category(last_exc)
        return _result("DOWNLOAD_FAILED", cluster=cluster, hostname=hostname,
                       details=_failure_detail(last_exc), states=attempted,
                       failure_category=category, http_status=status_code,
                       attempts=attempts_log,
                       auth_diagnostics=getattr(last_exc, "diagnostics", {}) or response_auth_diagnostics,
                       request_params={key: quote(str(value), safe="") for key, value in params.items()},
                       timestamp_unit=config.NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT,
                       timestamp_source=timestamp_source,
                       timestamp_raw=tag.get("failure_timestamp") or target.get("failure_timestamp"),
                       authentication=select_authentication(),
                       tls_verified=not isinstance(last_exc, TLSConfigurationError),
                       security_warning=("TLS trust is not configured; request not sent (fail closed)"
                                         if isinstance(last_exc, TLSConfigurationError) else ""),
                       alternative_windows=_alt_window_block(start, end, timestamp_source, provenance_warning))
    if not data:
        return _result("DOWNLOAD_FAILED", cluster=cluster, hostname=hostname,
                   details="Log Extractor returned an empty response", states=attempted,
                   failure_category="EMPTY_ZIP", attempts=attempts_log,
                       timestamp_source=timestamp_source, timestamp_unit=config.NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT)
    if bytes(data).lstrip().lower().startswith((b"<!doctype html", b"<html")):
        return _result("DOWNLOAD_FAILED", cluster=cluster, hostname=hostname,
                       details="Log Extractor returned an HTML authentication page instead of a ZIP",
                       states=attempted, failure_category="AUTH_REQUIRED", attempts=attempts_log,
                       authentication=select_authentication())
    extracted = extract_zip(bytes(data), cluster=cluster, hostname=hostname)
    if extracted["state"] == "ZIP_INVALID":
        extracted["states"] = attempted + ["DOWNLOADED_ZIP", "ZIP_INVALID"]
        extracted["failure_category"] = "ZIP_INVALID"
        extracted["attempts"] = attempts_log
        return extracted
    extracted["states"] = attempted + ["DOWNLOADED_ZIP", "EXTRACTED"]
    extracted["attempts"] = attempts_log
    extracted["request_params"] = params
    extracted["timestamp_source"] = timestamp_source
    extracted["cluster_source"] = cluster_source
    extracted["timestamp_raw"] = tag.get("failure_timestamp") or target.get("failure_timestamp")
    extracted["normalized_timestamp_utc"] = (timestamp.isoformat() if timestamp else start.isoformat())
    extracted["timestamp_unit"] = config.NEXUS_LOG_EXTRACTOR_TIMESTAMP_UNIT
    extracted["provenance_warning"] = provenance_warning
    extracted["tls_verified"] = True  # verification is never disabled
    extracted["security_warning"] = ""
    extracted["auth_diagnostics"] = locals().get("response_auth_diagnostics", {
        "redirect_chain": [],
        "final_host": "",
        "http_status": 200,
        "content_type": "application/zip",
        "credentials_supplied": False,
        "authentication": "client-provided fetcher",
    })
    extracted["authentication"] = select_authentication()
    extracted["time_window"] = {
        "tstart": start.isoformat(sep=" "),
        "tend": end.isoformat(sep=" "),
    }
    return extracted