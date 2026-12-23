import unittest
from pathlib import Path

from app.analyzer import _render_causality_sections, build_hsd_comment
from app.falsification import evaluate_falsification, render_falsification_test
from app.hsdes_client import HSDESClient
from tools.evidence_reviewer import review_report


class TestFalsification(unittest.TestCase):
    def test_section_renders_for_leading_hypothesis(self):
        rendered = render_falsification_test("Fault in **PUnit**", {"hypothesis_class": "single_component_defect"})
        self.assertIn("## Falsification Test", rendered)

    def test_section_renders_from_causality_report(self):
        lines = []
        _render_causality_sections(lines, {"full_text": ""}, {
            "lines_scanned": 1, "signatures": [], "decoded": {
                "evidence": {"mc_status": {"status": "0x8000000000000000", "bank": "6", "bank_unit": "PUnit"}},
                "ierr_table": [], "mca": {}, "boot_flow": {},
            },
        }, {"matches": [], "confidence": "None"}, {}, [])
        report = "\n".join(lines)
        self.assertIn("## Falsification Test", report)
        self.assertIn("## Evidence Classification", report)
        self.assertIn("## Expected vs Actual Behavior", report)
        self.assertIn("## Earliest Demonstrated Divergence", report)
        self.assertIn("## Claim Confidence", report)

    def test_16031734105_reporting_bank_case_is_falsified(self):
        result = evaluate_falsification("reporting bank is origin", {
            "hypothesis_class": "reporting_bank_is_origin",
            "reporting_ip": "CCF", "first_error": {"source_unit": "PUNIT"},
        })
        self.assertEqual(result["status"], "FALSIFIED")

    def test_16031736237_injection_case_is_falsified(self):
        result = evaluate_falsification("injection caused failure", {
            "hypothesis_class": "injected_error_is_the_failure",
            "cross_run": {"repeat_channel_desc": "same channel at different addresses"},
        })
        self.assertEqual(result["status"], "FALSIFIED")

    def test_unknown_class_does_not_invent_a_rule(self):
        self.assertIn("no falsification rule defined", render_falsification_test("unknown", {"hypothesis_class": "unknown"}))


class TestEvidenceReviewer(unittest.TestCase):
    def test_all_sections_and_level_four_only_claim(self):
        report = """## Root Cause\n- A firmware defect caused the failure.\n\n## Evidence Ranking\n- **Level 1 — explicit hardware evidence:** _none captured_\n- **Level 2 — log-derived evidence:** _none_\n- **Level 3 — inferred evidence:** KB similarity\n- **Level 4 — weak evidence:** comment text\n\n## Root-Cause Confidence\nLikely (60%)\n"""
        review = review_report(report)
        for heading in ("SUPPORTED CLAIMS", "UNSUPPORTED CLAIMS", "CONTRADICTING EVIDENCE", "MISSING VALIDATION", "FINAL CONFIDENCE"):
            self.assertIn(f"## {heading}", review)
        self.assertIn("firmware defect caused the failure", review)
        self.assertIn("no cited Level-1/Level-2 evidence", review)

    def test_reviewer_does_not_import_analyzer_or_write_files(self):
        source = Path("tools/evidence_reviewer.py").read_text(encoding="utf-8")
        self.assertNotIn("analyzer import", source)
        self.assertNotIn("write_text", source)
        self.assertNotIn("write_bytes", source)

    def test_comment_verification_requires_exactly_one_normalized_match(self):
        client = HSDESClient()

        async def one_match(_hsd_id):
            return {"comments": ["<b>Draft</b> conclusion"]}

        async def duplicate_match(_hsd_id):
            return {"comments": ["<b>Draft</b> conclusion", "Draft conclusion"]}

        client.get_article = one_match
        verified = __import__("asyncio").run(client.verify_comment("16031734105", "Draft conclusion"))
        self.assertTrue(verified["verified"])
        client.get_article = duplicate_match
        duplicate = __import__("asyncio").run(client.verify_comment("16031734105", "Draft conclusion"))
        self.assertFalse(duplicate["verified"])
        self.assertEqual(duplicate["matches"], 2)

    def test_team_draft_has_exact_heading_order(self):
        report = """## Root Cause\n- Working hypothesis.\n\n## Falsification Test\n- **TEST STATUS:** **UNTESTED**\n\n## Root-Cause Confidence\nLikely (60%)\n"""
        draft = build_hsd_comment({"report_markdown": report}, report_format="team_hsd")
        headings = ["Summary:", "Observed behavior:", "Expected behavior:", "Evidence:", "Root cause:", "Recommended action:", "Validation:", "Confidence:", "Next Steps/Action:"]
        self.assertEqual([draft.index(heading) for heading in headings], sorted(draft.index(heading) for heading in headings))


if __name__ == "__main__":
    unittest.main()