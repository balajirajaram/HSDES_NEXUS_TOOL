"""Read-only persisted evidence retrieval abstraction."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.parse import quote

import httpx

from .config import config
from . import attachment_coverage as ac
from .redaction import redact_text


SOURCE_TEMPLATE_ATTR = {
    "Kibana SOL": "NEXUS_SOL_RETRIEVAL_URL_TEMPLATE",
    "Kibana eventlog": "NEXUS_EVENTLOG_RETRIEVAL_URL_TEMPLATE",
    "qpool": "NEXUS_QPOOL_RETRIEVAL_URL_TEMPLATE",
    "Pipeline archive": "NEXUS_PIPELINE_ARCHIVE_URL_TEMPLATE",
}

SUPPORTED_SOURCES = {
    "HSDES attachments": {"connector": True, "authenticated": "HSDES client", "retrieval": True},
    "Axon": {"connector": True, "authenticated": "AXON token/CLI", "retrieval": True},
    "Kibana SOL": {"connector": True, "authenticated": "URL template/token", "retrieval": True},
    "Kibana eventlog": {"connector": True, "authenticated": "URL template/token", "retrieval": True},
    "qpool": {"connector": True, "authenticated": "URL template/token", "retrieval": True},
    "Grafana": {"connector": False, "authenticated": False, "retrieval": False},
    "Pipeline archive": {"connector": True, "authenticated": "URL template/token", "retrieval": True},
    "BMC SEL": {"connector": False, "authenticated": False, "retrieval": False},
}


def _result(source: str, artifact: str, status: str, content: str = "", details: str = "") -> Dict[str, Any]:
    return {"source": source, "artifact": artifact, "state": status, "status": status,
            "content": redact_text(content), "retrieval_time": datetime.now(timezone.utc).isoformat(),
            "details": details}


def inventory() -> Dict[str, Dict[str, Any]]:
    """Return actual connector capability; this function never performs retrieval."""
    data = {key: dict(value) for key, value in SUPPORTED_SOURCES.items()}
    for source, attr in SOURCE_TEMPLATE_ATTR.items():
        configured = bool(getattr(config, attr, ""))
        data[source]["configured"] = configured
        data[source]["retrieval"] = configured
    return data


def _target_value(target: Optional[Dict[str, Any]], key: str) -> str:
    target = target or {}
    tag = target.get("tag_metadata") or {}
    if key == "workload":
        value = tag.get("triggering_workload") or target.get("triggering_workload")
    elif key == "pool":
        value = tag.get("pool") or target.get("pool") or target.get("cluster_pool")
    elif key == "node":
        value = target.get("node") or target.get("host")
    else:
        value = tag.get(key) or target.get(key)
    return str(value or "")


def _template_url(source: str, artifact: str, target: Optional[Dict[str, Any]]) -> str:
    template = getattr(config, SOURCE_TEMPLATE_ATTR.get(source, ""), "")
    if not template:
        return ""
    values = {
        "hsd_id": _target_value(target, "hsd_id") or _target_value(target, "id"),
        "artifact": artifact,
        "failure_timestamp": _target_value(target, "failure_timestamp"),
        "test_pipeline": _target_value(target, "test_pipeline"),
        "workload": _target_value(target, "workload"),
        "pool": _target_value(target, "pool"),
        "node": _target_value(target, "node"),
        "title": _target_value(target, "title"),
    }
    encoded = {key: quote(value, safe="") for key, value in values.items()}
    return template.format(**encoded)


async def _fetch_configured_source(source: str, artifact: str, *, client: Any = None,
                                   target: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if client and hasattr(client, "fetch_persisted_artifact"):
        try:
            content = await client.fetch_persisted_artifact(source, artifact, target=target)
        except Exception as exc:
            return _result(source, artifact, "DOWNLOAD_FAILED", details=f"{type(exc).__name__}: {exc}")
        if not content:
            return _result(source, artifact, "EMPTY", details="Persisted source returned no extractable content")
        return _result(source, artifact, "DOWNLOADED", content=str(content), details="Persisted source content extracted")
    url = _template_url(source, artifact, target)
    if not url:
        return _result(source, artifact, "ADVERTISED_ONLY", details="Persisted retrieval connector is not configured")
    headers = {"Accept": "text/plain, application/json, */*"}
    if config.NEXUS_PERSISTED_EVIDENCE_TOKEN:
        headers["Authorization"] = f"Bearer {config.NEXUS_PERSISTED_EVIDENCE_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=90) as cx:
            response = await cx.get(url, headers=headers)
            response.raise_for_status()
    except Exception as exc:
        return _result(source, artifact, "DOWNLOAD_FAILED", details=f"{type(exc).__name__}: {exc}")
    content = response.text or ""
    if not content.strip():
        return _result(source, artifact, "EMPTY", details=f"Persisted source was empty: {url}")
    return _result(source, artifact, "DOWNLOADED", content=content, details=f"Persisted source content downloaded: {url}")


async def retrieve_artifact(source: str, artifact: str, *, client: Any = None,
                            target: Optional[Dict[str, Any]] = None,
                            attachment_meta: Optional[list[Dict[str, str]]] = None,
                            axon_uuid: str = "") -> Dict[str, Any]:
    """Retrieve one persisted artifact without any HSDES write or live SSH path."""
    if source == "HSDES attachments":
        if not client or not attachment_meta:
            return _result(source, artifact, "NOT_AVAILABLE", details="No HSDES attachment metadata available")
        attempted = _result(source, artifact, "DOWNLOAD_ATTEMPTED", details="HSDES attachment download started")
        try:
            content = await client.fetch_attachment_text(target, attachments=attachment_meta)
        except Exception as exc:
            return _result(source, artifact, "DOWNLOAD_FAILED", details=f"{type(exc).__name__}: {exc}")
        if not content:
            result = _result(source, artifact, "EMPTY", details="Attachment download returned no extractable content")
            failed = [r for r in (getattr(client, "last_attachment_report", None) or [])
                      if isinstance(r, dict) and r.get("state") == "DOWNLOAD_FAILED"]
            if failed:
                result.update(ac.coverage_for(len(attachment_meta), [], failed))
            return result
        result = _result(source, artifact, "DOWNLOADED", content=content, details="Attachment content extracted")
        report = [r for r in (getattr(client, "last_attachment_report", None) or []) if isinstance(r, dict)]
        partials = ac.parse_partial_markers(content)
        by_name = {r.get("attachment"): r for r in report if r.get("partial")}
        for p in partials:
            rec = by_name.get(p["attachment"]) or {}
            for key in ("bytes_retrieved", "reported_size"):
                if p.get(key) is None and rec.get(key) is not None:
                    p[key] = rec[key]
        # Structured partial records (total-budget cuts, count-limit drops) carry no text
        # marker so the ingested text stays exactly bounded; merge them here.
        known = {p["attachment"] for p in partials}
        for r in report:
            if r.get("partial") and r.get("attachment") not in known:
                partials.append({"attachment": r.get("attachment", ""), "partial": True,
                                 "reason": r.get("reason") or ac.REASON_FILE_CAP,
                                 "bytes_retrieved": r.get("bytes_retrieved"),
                                 "reported_size": r.get("reported_size")})
        failed = [r for r in report if r.get("state") == "DOWNLOAD_FAILED"]
        result.update(ac.coverage_for(len(attachment_meta), partials, failed))
        if partials:
            result["details"] = ("PARTIAL_ATTACHMENT: attachment content extracted from a bounded "
                                 "window; retrieval is incomplete")
        return result
    if source == "Axon":
        return _result(source, artifact, "DOWNLOAD_ATTEMPTED" if axon_uuid else "NOT_AVAILABLE",
                       details="Axon retrieval is handled by fetch_axon_records()" if axon_uuid else "No linked Axon UUID")
    if source in SOURCE_TEMPLATE_ATTR:
        return await _fetch_configured_source(source, artifact, client=client, target=target)
    if source in SUPPORTED_SOURCES:
        return _result(source, artifact, "ADVERTISED_ONLY", details="Connector is not configured in the current Batch path")
    return _result(source, artifact, "UNSUPPORTED", details="Unknown persisted evidence source")
