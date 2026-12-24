"""Read-only integration with Intel's AI Asset Catalog.

The catalogue is a discovery service, not an execution engine. NEXUS uses it
to find documented MCPs and Skills before adding them as evidence sources.
"""

from __future__ import annotations

from typing import Any, Dict, List
from urllib.parse import quote

import httpx

from .config import config


CATALOG_SERVICE_URL = "https://aiassetcatalog-services.intel.com/v1"
CATALOG_ASSET_TYPES = ("mcp", "skill", "api", "a2a", "plugin", "prompt", "model")


class AssetCatalogError(RuntimeError):
    """Raised when the configured catalogue cannot be queried safely."""


def catalog_configured() -> bool:
    return bool(config.AI_ASSET_CATALOG_URL and config.AI_ASSET_CATALOG_TOKEN)


def _headers() -> Dict[str, str]:
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {config.AI_ASSET_CATALOG_TOKEN}",
    }


def _records(payload: Any) -> List[Dict[str, Any]]:
    data = payload.get("data") if isinstance(payload, dict) else payload
    if isinstance(data, dict):
        data = data.get("data") or data.get("items") or data.get("products") or data.get("records")
    return [dict(item) for item in (data or []) if isinstance(item, dict)]


def _normalize(asset: Dict[str, Any]) -> Dict[str, Any]:
    """Keep catalogue output useful while preserving tool/skill metadata."""
    return {
        "name": asset.get("displayName") or asset.get("apiProductName") or asset.get("productName") or "",
        "product_name": asset.get("productName") or "",
        "description": asset.get("description") or "",
        "type": (asset.get("apiStyle") or "").lower(),
        "version": asset.get("version") or "",
        "source_url": asset.get("sourceUrl") or "",
        "documentation_url": asset.get("documentUrl") or asset.get("documentationUrl") or "",
        "tools": asset.get("tools") or [],
        "skills": asset.get("skills") or [],
        "capabilities": asset.get("capabilities") or [],
        "security_schemes": asset.get("securitySchemes") or [],
        "endpoints": asset.get("endpoints") or [],
    }


async def list_assets(asset_type: str = "", search: str = "", limit: int = 100) -> List[Dict[str, Any]]:
    """Return catalogue assets; requires an explicitly configured bearer token."""
    if not catalog_configured():
        raise AssetCatalogError("AI Asset Catalog is not configured for NEXUS")
    if asset_type and asset_type.lower() not in CATALOG_ASSET_TYPES:
        raise AssetCatalogError(f"Unsupported catalogue asset type: {asset_type}")
    params = {"limit": max(1, min(int(limit), 500)), "offset": 0}
    if search.strip():
        params["search"] = search.strip()
    async with httpx.AsyncClient(base_url=config.AI_ASSET_CATALOG_URL.rstrip("/"), timeout=30) as client:
        response = await client.get("/mcpRegistry/completeProductDetails", params=params, headers=_headers())
        response.raise_for_status()
    assets = [_normalize(item) for item in _records(response.json())]
    if asset_type:
        wanted = "api" if asset_type.lower() == "rest" else asset_type.lower()
        assets = [asset for asset in assets if asset["type"] == wanted]
    return assets


async def get_asset_spec(name: str) -> Dict[str, Any]:
    """Fetch the documented specification for one catalogue asset."""
    if not catalog_configured():
        raise AssetCatalogError("AI Asset Catalog is not configured for NEXUS")
    if not name.strip():
        raise AssetCatalogError("Asset name is required")
    async with httpx.AsyncClient(base_url=config.AI_ASSET_CATALOG_URL.rstrip("/"), timeout=30) as client:
        response = await client.get(
            f"/mcpRegistry/productSpec?productName={quote(name.strip())}",
            headers=_headers(),
        )
        response.raise_for_status()
    return response.json()


async def discover_relevant_assets(context: str, limit: int = 12) -> List[Dict[str, Any]]:
    """Discover MCPs/Skills relevant to the current analysis context.

    Discovery is best-effort metadata only. It deliberately does not fetch or
    execute an asset, and catalogue failures return an empty list.
    """
    if not catalog_configured():
        return []
    haystack = (context or "").lower()
    terms = []
    if any(term in haystack for term in ("hsd", "hsdes", "bug", "sighting")):
        terms.append("HSDES")
    if any(term in haystack for term in ("axon", "svtools", "failure record")):
        terms.append("Axon")
    if any(term in haystack for term in ("mca", "mcacod", "mscod", "ras", "upi", "ierr", "caterr")):
        terms.extend(("MCA", "RAS", "specification"))
    if any(term in haystack for term in ("log", "crashdump", "python sv", "evidence", "root cause")):
        terms.extend(("log analysis", "evidence investigation"))
    if not terms:
        return []
    try:
        assets = await list_assets(search=" ".join(dict.fromkeys(terms)), limit=limit)
    except Exception:
        return []
    return [asset for asset in assets if asset.get("type") in {"mcp", "skill", "api"}]