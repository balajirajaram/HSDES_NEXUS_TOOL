import unittest
from unittest.mock import AsyncMock, patch
import re

from app.llm_layer import rephrase_finding, suggest_test_categories, summarize_comments
from app import analyzer


class TestLLMLayer(unittest.TestCase):
    def _rephrase_payload(self):
        return {"section_type": "root_cause", "deterministic_text": "PUNIT bank 6 status 0xBA00000C4A000402; WORKING HYPOTHESIS; Confidence 60%",
                "protected_values": {"numbers": ["6", "60%"], "components": ["PUNIT"],
                                     "hex_values": ["0xBA00000C4A000402"], "verdict": "WORKING HYPOTHESIS"}}

    def test_rephrase_accepts_protected_values(self):
        payload = self._rephrase_payload()
        with patch("app.llm_layer._enabled", return_value=True), patch("app.llm_layer._call", new=AsyncMock(return_value={"rephrased_text": payload["deterministic_text"]})):
            result = __import__("asyncio").run(rephrase_finding(payload))
        self.assertTrue(result["accepted"])

    def test_rephrase_rejects_changed_confidence_and_new_hex(self):
        with patch("app.llm_layer._enabled", return_value=True), patch("app.llm_layer._call", new=AsyncMock(return_value={"rephrased_text": "PUNIT bank 6 0xDEADBEEF WORKING HYPOTHESIS Confidence 75%"})):
            result = __import__("asyncio").run(rephrase_finding(self._rephrase_payload()))
        self.assertFalse(result["accepted"])

    def test_comment_summary_rejects_unqualified_claim(self):
        payload = {"comments": [{"author": "sunilc", "timestamp": "2026-09-17", "kind": "ROOT_CAUSE_CLAIM", "text": "VR issue", "evidence_tier": "TIER_3_HUMAN_CLAIM"}], "known_components": []}
        with patch("app.llm_layer._enabled", return_value=True), patch("app.llm_layer._call", new=AsyncMock(return_value={"narrative": "the root cause is a VR issue"})):
            result = __import__("asyncio").run(summarize_comments(payload))
        self.assertFalse(result["accepted"])

    def test_comment_summary_accepts_qualified_attribution(self):
        payload = {"comments": [{"author": "sunilc", "timestamp": "2026-09-17", "kind": "ROOT_CAUSE_CLAIM", "text": "VR issue", "evidence_tier": "TIER_3_HUMAN_CLAIM"}], "known_components": []}
        with patch("app.llm_layer._enabled", return_value=True), patch("app.llm_layer._call", new=AsyncMock(return_value={"narrative": "sunilc proposed an unverified Tier-3 VR issue."})):
            result = __import__("asyncio").run(summarize_comments(payload))
        self.assertTrue(result["accepted"])

    def test_test_suggestion_rejects_invented_tool_and_commands(self):
        payload = {"owning_ip": "PUNIT", "failure_mechanism": "FIVR", "platform": "CWF",
                   "domain_entry": {"domain_name": "PUNIT_POWER", "description": "power", "suggested_test_categories": ["Power stress"], "historical_tools_seen": ["sandstone"]},
                   "allowed_tool_names": ["sandstone"]}
        with patch("app.llm_layer._enabled", return_value=True), patch("app.llm_layer._call", new=AsyncMock(return_value={"suggestion_text": "Use invented-tool and rdmsr 0x419.", "referenced_tools": ["invented-tool"]})):
            result = __import__("asyncio").run(suggest_test_categories(payload))
        self.assertFalse(result["accepted"])

    def test_disabled_and_oversized_payloads_do_not_call_network(self):
        payload = self._rephrase_payload()
        with patch("app.llm_layer._enabled", return_value=False), patch("app.llm_layer._call", new=AsyncMock()) as call:
            result = __import__("asyncio").run(rephrase_finding(payload))
        self.assertFalse(result["accepted"])
        call.assert_not_awaited()
        payload["deterministic_text"] = "x" * 8001
        with patch("app.llm_layer._call", new=AsyncMock()) as call:
            result = __import__("asyncio").run(rephrase_finding(payload))
        self.assertFalse(result["accepted"])
        call.assert_not_awaited()

    def test_comment_log_like_payload_is_rejected_before_network(self):
        payload = {"comments": [{"author": "sunilc", "timestamp": "", "kind": "NOTE", "text": "### attachment crashdump MC_STATUS 0xBA00000C4A000402", "evidence_tier": "TIER_3_HUMAN_CLAIM"}], "known_components": []}
        with patch("app.llm_layer._enabled", return_value=True), patch("app.llm_layer._call", new=AsyncMock()) as call:
            result = __import__("asyncio").run(summarize_comments(payload))
        self.assertFalse(result["accepted"])
        self.assertIn("log-like", result["rejection_reason"])
        call.assert_not_awaited()

    def test_layer_has_no_analyzer_import(self):
        source = __import__("pathlib").Path("app/llm_layer.py").read_text(encoding="utf-8")
        self.assertNotIn("analyzer", source)

    def test_root_app_has_no_direct_llm_client_import(self):
        root = __import__("pathlib").Path("app")
        offenders = [path for path in root.glob("*.py") if path.name != "llm_layer.py"
                    and "llm_client" in path.read_text(encoding="utf-8")]
        self.assertEqual(offenders, [])

    def test_d7_llm_decision_invariance_measured_two_runs(self):
        """D7: valid LLM presentation may add prose but cannot change decisions."""
        target = {
            "id": "16031734105", "title": "[CWF] PUNIT MCA during power stress",
            "platform": "CWF", "family": "CWF", "status": "open", "priority": "p2",
            "description": "", "full_text": "crashdump attached\n++++123456 sunilc\nVR behavior proposed",
            "comments_structured": [{"author": "sunilc", "date": "2026-09-17", "text": "VR behavior proposed"}],
            "raw": {},
        }
        log = """2026-09-17 12:00:00 MCE Bank 6: BA00000C4A000402
2026-09-17 12:00:01 IERR PUNIT socket 1
2026-09-17 12:00:02 Kernel panic - not syncing
"""

        def snapshot(result):
            report = result["report_markdown"]
            own = analyzer.extract_ownership(result)
            ceiling = re.search(r"capped at\s*(\d+)%\s*\(pre-ceiling\s*(\d+)%\)", report)
            return {
                "confidence": own["confidence"],
                "raw_confidence": int(ceiling.group(2)) if ceiling else own["confidence"],
                "ceiling_applied": ceiling.group(0) if ceiling else "",
                "verdict": own["verdict"], "owning_ip": own["owning_ip"],
                "reporting_ip_decoded": own["reporting_ip"], "ownership_confidence": own["ownership_confidence"],
                "contradictions": {key: own[key] for key in ("contradiction", "ownership_evidence_conflict", "textual_ownership_conflict", "decoder_state")},
                "posting_gate": analyzer._post_gate(result), "evidence_completeness_pct": int(re.search(r"RCA completeness:\s*(\d+)%", report).group(1)),
                "failure_mechanism": ((result.get("log_findings") or {}).get("decoded") or {}).get("failure_mechanism"),
                "bank": own["bank"], "socket": own["socket"], "mcacod": own["mcacod"], "mscod": own["mscod"],
            }

        async def run(enabled):
            flags = {"rephrase": enabled, "comment_summary": enabled, "test_suggestion": enabled}
            def mock_response(capability, _prompt, payload):
                if capability == "rephrase":
                    return {"rephrased_text": payload["deterministic_text"]}
                if capability == "comment_summary":
                    return {"narrative": "sunilc proposed an unverified Tier-3 PUNIT VR behavior."}
                return {"suggestion_text": "PCU/PUnit (CPU Uncore) sandstone exercises the relevant area.",
                        "referenced_tools": ["sandstone"]}
            with patch("app.llm_layer.config.llm_capability_enabled", side_effect=lambda capability: flags[capability]), \
                 patch("app.analyzer.analyze_comments", return_value={"narrative": [
                     {"seq": 1, "author": "sunilc", "kind": "root_cause", "text": "VR behavior proposed", "digest": {}}
                 ]}), \
                 patch("app.llm_layer._call", new=AsyncMock(side_effect=mock_response)):
                return await analyzer.analyze("16031734105", "PUNIT power failure", target_override=target,
                                              log_text=log, offline_mode=True)

        with patch.object(analyzer.kb, "search", return_value={"confidence": "None", "matches": [], "best_score": 0}), \
             patch.object(analyzer.kb, "upsert", return_value={"action": "skipped"}):
            run_a = __import__("asyncio").run(run(False))
            run_b = __import__("asyncio").run(run(True))
        baseline, llm_enabled = snapshot(run_a), snapshot(run_b)
        for field in baseline:
            with self.subTest(field=field):
                self.assertEqual(baseline[field], llm_enabled[field])
        self.assertNotIn("LLM Presentation Metadata", run_a["report_markdown"])
        self.assertIn("(LLM-rephrased -- facts verified against deterministic source)", run_b["report_markdown"])
        self.assertTrue(run_b["llm_used"]["comment_summary"], run_b["llm_rejections"])
        self.assertIn("(LLM-summarized -- claims remain unverified, Tier-3)", run_b["report_markdown"])
        self.assertIn("(LLM-suggested -- historical reference only, not used in confidence or verdict)", run_b["report_markdown"])

    def test_d7_comment_summary_does_not_promote_comment_claim(self):
        decoded = {"evidence": {"mc_status": {"status": "0xBA00000C4A000402", "bank": "6", "bank_unit": "PUNIT"}, "sockets": ["1"], "status_flags": {"VAL": True, "UC": True, "PCC": True}}, "ierr_table": [], "boot_flow": {"reached_os": True}}
        lines_a, lines_b = [], []
        target = {"full_text": "crashdump attached", "title": "PUNIT failure"}
        findings = {"decoded": decoded, "lines_scanned": 10, "signatures": []}
        audit = analyzer._audit_root_cause_evidence(target, findings, {"matches": [], "confidence": "None"}, [])
        analyzer._render_causality_sections(lines_a, target, findings, {"matches": [], "confidence": "None"}, None, audit)
        claim = {"root_cause": "VR issue caused failure", "root_cause_author": "sunilc"}
        analyzer._render_causality_sections(lines_b, target, findings, {"matches": [], "confidence": "None"}, claim, audit)
        report_a, report_b = "\n".join(lines_a), "\n".join(lines_b)
        confidence = lambda text: int(re.search(r"(\d+)%", analyzer._md_section(text, "## Root-Cause Confidence")).group(1))
        verdict = lambda text: analyzer._md_line(analyzer._md_section(text, "## Engineer Verdict Audit"), "Verdict type")
        self.assertEqual(confidence(report_a), confidence(report_b))
        self.assertEqual(verdict(report_a), verdict(report_b))


if __name__ == "__main__":
    unittest.main()