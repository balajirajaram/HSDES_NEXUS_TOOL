"""Strict, bounded LLM presentation layer. This is the only LLM HTTP caller."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from typing import Any, Dict, Iterable
from urllib.parse import urlparse

import httpx

from .config import config

_LOG = logging.getLogger(__name__)
_MAX_TEXT = 8000
_HEX = re.compile(r"0x[0-9a-fA-F]{4,}")
_LOCATION = re.compile(r"\b(?:bank|socket)\s+\d+\b", re.I)
_COMMENT_ASSERTION = re.compile(r"\b(?:the root cause is|caused by|confirmed that|proven to be|definitively)\b", re.I)
_QUALIFIER = re.compile(r"\b(?:proposed|suggested|claimed|unverified|according to)\b", re.I)


def _result(key: str, text: str = "", reason: str | None = None) -> Dict[str, Any]:
    return {key: text, "accepted": reason is None, "rejection_reason": reason}


def _reject_unknown(payload: Dict[str, Any], expected: set[str]) -> str:
    unknown = set(payload) - expected
    return f"unknown payload keys: {', '.join(sorted(unknown))}" if unknown else ""


def _guard_text(value: Any) -> str:
    if not isinstance(value, str):
        return "payload text must be a string"
    if len(value) > _MAX_TEXT:
        return f"unstructured text exceeds {_MAX_TEXT} characters"
    return ""


def _audit(capability: str, payload: Dict[str, Any]) -> None:
    redacted = json.dumps(payload, sort_keys=True, default=str)
    _LOG.info("bounded_llm capability=%s payload_chars=%d payload_sha256=%s",
              capability, len(redacted), hashlib.sha256(redacted.encode()).hexdigest()[:16])


def _enabled(capability: str) -> bool:
    return config.llm_capability_enabled(capability)


async def _call(capability: str, prompt: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    _audit(capability, payload)
    host = (urlparse(config.LLM_BASE_URL).hostname or "").lower()
    if not (host == "intel.com" or host.endswith(".intel.com")):
        _LOG.warning("LLM_BASE_URL is not an Intel-internal gateway: %s", config.LLM_BASE_URL)
    request = {"model": config.LLM_MODEL, "temperature": 0.0,
               "messages": [{"role": "system", "content": prompt},
                            {"role": "user", "content": json.dumps(payload)}]}
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"}
    attempts = max(1, config.LLM_MAX_RETRIES + 1)
    for attempt in range(attempts):
        try:
            async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT_SECONDS) as client:
                response = await client.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                                             headers=headers, json=request)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if not isinstance(parsed, dict):
                    raise ValueError("LLM response is not a JSON object")
                return parsed
        except Exception as exc:
            if attempt + 1 == attempts:
                _LOG.warning("bounded_llm capability=%s failed: %s", capability, type(exc).__name__)
                raise
            await asyncio.sleep(0)
    raise RuntimeError("unreachable")


def _protected(payload: Dict[str, Any]) -> Dict[str, Any]:
    values = payload.get("protected_values") or {}
    return {"numbers": list(values.get("numbers") or []), "components": list(values.get("components") or []),
            "hex_values": list(values.get("hex_values") or []), "verdict": str(values.get("verdict") or "")}


async def rephrase_finding(payload: dict) -> dict:
    """Rephrase a completed deterministic finding; accepts only the declared schema."""
    key = "rephrased_text"
    expected = {"section_type", "deterministic_text", "protected_values"}
    reason = _reject_unknown(payload, expected) or _guard_text(payload.get("deterministic_text"))
    values = _protected(payload)
    if not isinstance(payload.get("protected_values"), dict) or set(payload["protected_values"]) != {"numbers", "components", "hex_values", "verdict"}:
        reason = reason or "invalid protected_values schema"
    if payload.get("section_type") not in {"executive_summary", "root_cause", "cross_run_correlation"}:
        reason = reason or "invalid section_type"
    if reason or not _enabled("rephrase"):
        return _result(key, reason=reason or "capability disabled or endpoint unset")
    prompt = ("Return JSON {\"rephrased_text\": str}. Rewrite only the supplied completed finding. "
              "Preserve every protected value verbatim; do not add facts, headings, bullets, or speculation.")
    try:
        response = await _call("rephrase", prompt, payload)
        output = response.get(key)
        if not isinstance(output, str):
            return _result(key, reason="malformed LLM response")
        if not (0.5 * len(payload["deterministic_text"]) <= len(output) <= 3 * len(payload["deterministic_text"])):
            return _result(key, reason="rephrase output length is outside permitted range")
        if any(str(value) not in output for value in values["numbers"] + values["components"] + values["hex_values"] + [values["verdict"]]):
            return _result(key, reason="rephrase omitted or changed a protected value")
        if set(_HEX.findall(output)) - set(values["hex_values"]):
            return _result(key, reason="rephrase introduced a hexadecimal value")
        if set(_LOCATION.findall(output)) - set(_LOCATION.findall(payload["deterministic_text"])):
            return _result(key, reason="rephrase introduced a bank or socket identifier")
        return _result(key, output)
    except Exception as exc:
        return _result(key, reason=f"rephrase unavailable: {type(exc).__name__}")


async def summarize_comments(payload: dict) -> dict:
    """Summarize processed Tier-3 comment claims; accepts only the declared schema."""
    key = "narrative"
    expected = {"comments", "known_components"}
    reason = _reject_unknown(payload, expected)
    comments = payload.get("comments")
    if not isinstance(comments, list):
        reason = reason or "comments must be a list"
    if sum(len(str(comment.get("text") or "")) for comment in comments or [] if isinstance(comment, dict)) > _MAX_TEXT:
        reason = reason or f"unstructured text exceeds {_MAX_TEXT} characters"
    for comment in comments or []:
        if set(comment) != {"author", "timestamp", "kind", "text", "evidence_tier"}:
            reason = reason or "invalid comment schema"
            break
        if comment.get("kind") not in {"OBSERVED", "TRIED", "ROOT_CAUSE_CLAIM", "NOTE"} or comment.get("evidence_tier") != "TIER_3_HUMAN_CLAIM":
            reason = reason or "comment classification must remain Tier-3"
            break
        reason = reason or _guard_text(comment.get("text"))
        if re.search(r"(?:###\s*attachment|crashdump|mc_?status|>>>|\|[^\n]{0,40}\|)", str(comment.get("text") or ""), re.I):
            reason = reason or "comment payload contains log-like data"
    if reason or not _enabled("comment_summary"):
        return _result(key, reason=reason or "capability disabled or endpoint unset")
    prompt = ("Return JSON {\"narrative\": str}. Summarize in chronological order. Every statement remains Tier-3 unverified; "
              "attribute each claim to its author and never state a root cause as established fact.")
    try:
        output = (await _call("comment_summary", prompt, payload)).get(key)
        if not isinstance(output, str):
            return _result(key, reason="malformed LLM response")
        authors = {str(item["author"]) for item in comments}
        named_authors = set(re.findall(
            r"\b([A-Za-z][\w.-]{2,})\s+(?:proposed|suggested|claimed|observed|attempted)\b",
            output, re.I))
        if named_authors - authors:
            return _result(key, reason="comment summary introduced an unknown author")
        if _COMMENT_ASSERTION.search(output) and not _QUALIFIER.search(output):
            return _result(key, reason="comment summary promoted a Tier-3 claim to fact")
        if any(component.lower() in output.lower() and component not in payload["known_components"] for component in ("PUNIT", "PCU", "CCF", "CHA", "UPI", "IMC", "CXL", "PCIe")):
            return _result(key, reason="comment summary introduced an unknown component")
        input_hex = set(_HEX.findall(" ".join(str(item["text"]) for item in comments)))
        if set(_HEX.findall(output)) - input_hex:
            return _result(key, reason="comment summary introduced a hexadecimal value")
        return _result(key, output)
    except Exception as exc:
        return _result(key, reason=f"comment summary unavailable: {type(exc).__name__}")


async def suggest_test_categories(payload: dict) -> dict:
    """Suggest registry-known test categories; accepts only the declared schema."""
    key = "suggestion_text"
    expected = {"owning_ip", "failure_mechanism", "platform", "domain_entry", "allowed_tool_names"}
    reason = _reject_unknown(payload, expected)
    entry = payload.get("domain_entry") or {}
    if set(entry) != {"domain_name", "description", "suggested_test_categories", "historical_tools_seen"}:
        reason = reason or "invalid domain_entry schema"
    if not isinstance(payload.get("allowed_tool_names"), list):
        reason = reason or "allowed_tool_names must be a list"
    if not _enabled("test_suggestion"):
        return {"suggestion_text": "", "referenced_tools": [], "accepted": False,
                "rejection_reason": "capability disabled or endpoint unset"}
    if not payload.get("allowed_tool_names"):
        return {"suggestion_text": "No approved tool names are available for this domain.", "referenced_tools": [], "accepted": False, "rejection_reason": "no approved tools"}
    if reason:
        return {"suggestion_text": "", "referenced_tools": [], "accepted": False, "rejection_reason": reason}
    prompt = ("Return JSON {\"suggestion_text\": str, \"referenced_tools\": [str]}. Explain only how approved tools exercise the domain; "
              "do not add tools, commands, offsets, or a different owning IP.")
    try:
        response = await _call("test_suggestion", prompt, payload)
        text, tools = response.get(key), response.get("referenced_tools")
        if not isinstance(text, str) or not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
            return {"suggestion_text": "", "referenced_tools": [], "accepted": False, "rejection_reason": "malformed LLM response"}
        allowed = set(payload["allowed_tool_names"])
        if any(tool not in allowed for tool in tools):
            return {"suggestion_text": "", "referenced_tools": [], "accepted": False, "rejection_reason": "test suggestion included an unapproved tool"}
        if re.search(r"\b(?:rdmsr|wrmsr|sv\.|msr|0x[0-9a-f]{3})", text, re.I) or any(tool not in text for tool in tools):
            return {"suggestion_text": "", "referenced_tools": [], "accepted": False, "rejection_reason": "test suggestion included a command or ungrounded tool"}
        if payload["owning_ip"] and re.search(r"\b(?:PUNIT|PCU|CCF|CHA|UPI|IMC|CXL|PCIE)\b", text, re.I) and payload["owning_ip"].lower() not in text.lower():
            return {"suggestion_text": "", "referenced_tools": [], "accepted": False, "rejection_reason": "test suggestion named a different owning IP"}
        return {"suggestion_text": text, "referenced_tools": tools, "accepted": True, "rejection_reason": None}
    except Exception as exc:
        return {"suggestion_text": "", "referenced_tools": [], "accepted": False, "rejection_reason": f"test suggestion unavailable: {type(exc).__name__}"}