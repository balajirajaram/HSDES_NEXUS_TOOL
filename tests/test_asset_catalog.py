import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.asset_catalog import AssetCatalogError, discover_relevant_assets, get_asset_spec, list_assets


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class _Client:
    def __init__(self, *args, **kwargs):
        self.get = AsyncMock(side_effect=[
            _Response({"data": [{
                "productName": "HSD Evidence MCP",
                "description": "HSD search",
                "apiStyle": "MCP",
                "tools": ["HSDTool"],
            }, {
                "productName": "RCA Skill",
                "description": "Evidence workflow",
                "apiStyle": "Skill",
                "skills": ["evidence-investigation"],
            }]})
        ])

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _SpecClient(_Client):
    def __init__(self, *args, **kwargs):
        self.get = AsyncMock(return_value=_Response({"data": {"tools": ["HSDTool"]}}))


class TestAssetCatalog(unittest.TestCase):
    def test_disabled_catalog_is_explicit(self):
        with patch("app.asset_catalog.config.AI_ASSET_CATALOG_TOKEN", ""):
            with self.assertRaises(AssetCatalogError):
                asyncio.run(list_assets())

    def test_list_assets_normalizes_and_filters(self):
        with patch("app.asset_catalog.config.AI_ASSET_CATALOG_TOKEN", "catalog-token"), \
             patch("app.asset_catalog.httpx.AsyncClient", _Client):
            assets = asyncio.run(list_assets(asset_type="mcp"))
        self.assertEqual(len(assets), 1)
        self.assertEqual(assets[0]["name"], "HSD Evidence MCP")
        self.assertEqual(assets[0]["tools"], ["HSDTool"])

    def test_get_asset_spec_is_read_only_contract_lookup(self):
        with patch("app.asset_catalog.config.AI_ASSET_CATALOG_TOKEN", "catalog-token"), \
             patch("app.asset_catalog.httpx.AsyncClient", _SpecClient):
            spec = asyncio.run(get_asset_spec("HSD Evidence MCP"))
        self.assertEqual(spec["data"]["tools"], ["HSDTool"])

    def test_relevant_discovery_is_keyword_gated_and_mcp_only(self):
        with patch("app.asset_catalog.config.AI_ASSET_CATALOG_TOKEN", "catalog-token"), \
             patch("app.asset_catalog.list_assets", AsyncMock(return_value=[
                 {"name": "HSD MCP", "type": "mcp"},
                 {"name": "Evidence Skill", "type": "skill"},
                 {"name": "Model", "type": "model"},
             ])) as mocked:
            assets = asyncio.run(discover_relevant_assets("MCA IERR HSDES root cause logs"))
        self.assertEqual([asset["name"] for asset in assets], ["HSD MCP", "Evidence Skill"])
        mocked.assert_awaited_once()

    def test_relevant_discovery_is_noop_without_need(self):
        with patch("app.asset_catalog.config.AI_ASSET_CATALOG_TOKEN", "catalog-token"), \
             patch("app.asset_catalog.list_assets", AsyncMock()) as mocked:
            self.assertEqual(asyncio.run(discover_relevant_assets("plain text")), [])
        mocked.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()