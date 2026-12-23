#!/usr/bin/env python3
"""Phase 10 (P0): MCP routing policy with mock adapters.

Configured+authorized MCPs relevant to intent are selected and bounded; irrelevant
or unavailable MCPs are skipped; timeouts fall back safely; provenance is retained;
and an MCP-only case (no machine evidence) remains evidence-blocked. Deterministic;
no network.

Run: python -m unittest tests.test_mcp_routing
"""

import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import mcp_routing as M  # noqa: E402
from app import analyzer as A  # noqa: E402


def _desc(name, category, configured=True, authorized=True):
    return M.MCPDescriptor(name, category, configured=configured, authorized=authorized)


class TestMCPSelection(unittest.TestCase):

    def test_general_and_specs_always_selected_when_available(self):
        descriptors = [_desc("Geni HSDES", "general"), _desc("Intel Specs", "specs")]
        chosen = M.select_mcp("some unrelated text", descriptors)
        self.assertEqual({d.name for d in chosen}, {"Geni HSDES", "Intel Specs"})

    def test_relevant_category_selected_for_matching_intent(self):
        descriptors = [_desc("Linux kernel crash", "kernel"), _desc("BIOS/S3M expert", "bios")]
        chosen = M.select_mcp("kernel panic call trace in driver", descriptors)
        self.assertIn("Linux kernel crash", {d.name for d in chosen})

    def test_irrelevant_mcp_not_selected(self):
        descriptors = [_desc("Redfish/iDRAC", "redfish")]
        chosen = M.select_mcp("MCACOD 0x0402 decode question", descriptors)
        self.assertEqual(chosen, [])

    def test_unavailable_mcp_skipped(self):
        descriptors = [_desc("Geni HSDES", "general", authorized=False),
                       _desc("Wiki KB", "general", configured=False)]
        self.assertEqual(M.select_mcp("anything", descriptors), [])

    def test_selection_is_bounded(self):
        descriptors = [_desc(f"gen{i}", "general") for i in range(10)]
        chosen = M.select_mcp("text", descriptors, max_sources=3)
        self.assertEqual(len(chosen), 3)


class TestMCPQuery(unittest.TestCase):

    def test_timeout_falls_back_safely_and_keeps_provenance(self):
        async def ask(descriptor):
            if descriptor.name == "slow":
                await asyncio.sleep(1)
                return {"text": "late"}
            return {"text": "ok"}

        selected = [_desc("slow", "general"), _desc("fast", "general")]
        results = asyncio.run(M.query_mcps(selected, ask, per_source_timeout=0.05))
        by_name = {r["source"]: r for r in results}
        self.assertEqual(by_name["slow"]["error"], "timeout")
        self.assertEqual(by_name["fast"]["text"], "ok")
        for r in results:
            self.assertEqual(r["classification"], "MCP_GUIDANCE")
            self.assertTrue(r["provenance"].startswith("MCP:"))

    def test_error_in_one_mcp_does_not_block_others(self):
        async def ask(descriptor):
            if descriptor.name == "bad":
                raise RuntimeError("boom")
            return {"text": "fine"}

        selected = [_desc("bad", "general"), _desc("good", "general")]
        results = asyncio.run(M.query_mcps(selected, ask))
        by_name = {r["source"]: r for r in results}
        self.assertIn("error", by_name["bad"])
        self.assertEqual(by_name["good"]["text"], "fine")

    def test_multiple_applicable_mcps_are_bounded(self):
        descriptors = [_desc(f"gen{i}", "general") for i in range(6)]
        selected = M.select_mcp("text", descriptors, max_sources=2)

        async def ask(descriptor):
            return {"text": "x"}

        results = asyncio.run(M.query_mcps(selected, ask))
        self.assertEqual(len(results), 2)


class TestMCPGovernance(unittest.TestCase):

    def test_mcp_only_case_remains_evidence_blocked(self):
        # An MCP response is not machine evidence: a case with MCP guidance but no
        # scanned lines / decoded evidence stays evidence-blocked.
        log_findings = {"lines_scanned": 0, "decoded": {}}
        mcp_results = [{"source": "Geni HSDES", "classification": "MCP_GUIDANCE",
                        "text": "owner is probably CHA"}]
        self.assertFalse(A._relevant_evidence_present(log_findings, None))
        # MCP text must never be treated as decoded machine evidence.
        self.assertFalse(A._has_decoded_machine_evidence(log_findings))
        result = {"report_markdown": "## Investigation Guidance\n- collect logs\n",
                  "log_findings": log_findings, "mcp_results": mcp_results}
        self.assertFalse(A._post_gate(result)["allow"])

    def test_descriptors_from_config_are_not_authorized_when_unset(self):
        descriptors = M.descriptors_from_config()
        self.assertTrue(descriptors)
        self.assertTrue(all(not d.available() for d in descriptors),
                        "no MCP should be available when URLs/tokens are unset")


if __name__ == "__main__":
    unittest.main(verbosity=2)
