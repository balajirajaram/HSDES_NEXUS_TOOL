"""Configuration-driven MCP routing policy.

MCPs are registered through configuration (env vars surfaced on ``config``), never
hardcoded. Automatic routing selects only among MCPs that are both *configured*
and *authorized*, and only those whose category matches the ticket intent (plus
always-on general/specs sources). Every MCP response is tagged as
``MCP_GUIDANCE`` with explicit provenance and is advisory only — it can never
raise RCA confidence, pass the Posting Gate, become a validated KB record without
review, or trigger an HSDES write. MCP failures never block deterministic local
analysis.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List

from .mcp_enrich import _relevant_categories

DEFAULT_MAX_SOURCES = 3
DEFAULT_PER_SOURCE_TIMEOUT = 5.0
ALWAYS_ON_CATEGORIES = {"general", "specs"}


@dataclass
class MCPDescriptor:
    name: str
    category: str = "general"
    configured: bool = False
    authorized: bool = False
    data_classification: str = "internal"

    def available(self) -> bool:
        """An MCP is usable only when it is both configured and authorized."""
        return bool(self.configured and self.authorized)


def descriptors_from_config() -> List[MCPDescriptor]:
    """Build the MCP registry from configuration (not hardcoded endpoints)."""
    from .config import config
    rows = [
        ("Geni HSDES", "general", config.GENI_MCP_URL, config.GENI_MCP_TOKEN, "HSD-internal"),
        ("Co-Design HSDES", "general", config.CODESIGN_MCP_URL, config.CODESIGN_MCP_TOKEN, "HSD-internal"),
        ("Intel Specs", "specs", config.SPECS_MCP_URL, config.SPECS_MCP_TOKEN, "spec-internal"),
        ("Wiki KB", "general", config.WIKI_MCP_URL, config.WIKI_MCP_TOKEN, "wiki-internal"),
        ("BIOS/S3M expert", "bios", config.BIOS_MCP_URL, config.BIOS_MCP_TOKEN, "internal"),
        ("Linux kernel crash", "kernel", config.KERNEL_MCP_URL, config.KERNEL_MCP_TOKEN, "internal"),
        ("Redfish/iDRAC", "redfish", config.REDFISH_MCP_URL, config.REDFISH_MCP_TOKEN, "internal"),
    ]
    return [MCPDescriptor(name, category, configured=bool(url), authorized=bool(token),
                          data_classification=classification)
            for name, category, url, token, classification in rows]


def select_mcp(intent_text: str, descriptors: List[MCPDescriptor],
               max_sources: int = DEFAULT_MAX_SOURCES) -> List[MCPDescriptor]:
    """Choose only configured + authorized MCPs relevant to the ticket intent,
    bounded to ``max_sources``. Unavailable or irrelevant MCPs are excluded."""
    relevant = _relevant_categories(intent_text or "")
    chosen: List[MCPDescriptor] = []
    for descriptor in descriptors:
        if not descriptor.available():
            continue
        if descriptor.category in ALWAYS_ON_CATEGORIES or descriptor.category in relevant:
            chosen.append(descriptor)
    return chosen[:max_sources]


async def query_mcps(selected: List[MCPDescriptor],
                     ask: Callable[[MCPDescriptor], Awaitable[Dict[str, Any]]],
                     *, per_source_timeout: float = DEFAULT_PER_SOURCE_TIMEOUT) -> List[Dict[str, Any]]:
    """Query selected MCPs with per-source timeouts. Always returns results with
    provenance; a timeout or error for one source never raises or blocks."""
    results: List[Dict[str, Any]] = []
    for descriptor in selected:
        entry: Dict[str, Any] = {"source": descriptor.name,
                                 "provenance": f"MCP:{descriptor.name}",
                                 "classification": "MCP_GUIDANCE",
                                 "data_classification": descriptor.data_classification}
        try:
            res = await asyncio.wait_for(ask(descriptor), timeout=per_source_timeout)
            text = (res or {}).get("text", "")
            if text:
                entry["text"] = text
            else:
                entry["error"] = (res or {}).get("error", "no content")
        except asyncio.TimeoutError:
            entry["error"] = "timeout"
        except Exception as exc:  # pragma: no cover - guard
            entry["error"] = type(exc).__name__
        results.append(entry)
    return results
