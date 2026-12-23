#!/usr/bin/env python3
"""Tests for isolated Fix-Verification Mode."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.fix_verification import build_fix_verification, render_fix_verification  # noqa: E402


def result(mechanism="COHERENCE_FABRIC_CONGESTION", bank="6", mcacod="0x412",
           mscod="0x25", ip="CHA", title="coherency stress", family="GNR",
           full_text="BIOS P65 RC 2.0.2.0066", comments=None, error=None):
    target = {"title": title, "family": family, "full_text": full_text,
              "comments_structured": comments or []}
    if error:
        target["error"] = error
    decoded = {"evidence": {"mc_status": {"bank": bank, "mcacod": mcacod,
                                             "mscod": mscod, "bank_unit": ip}}}
    return {"target": target, "family": family,
            "log_findings": {"decoded": decoded, "fabric": {"verdict": mechanism}},
            "comment_findings": {"tried": ["engineer: reran with knob"]}}


def no_evidence(full_text="test setup wrong configuration"):
    return {"target": {"title": "test", "family": "GNR", "full_text": full_text,
                        "comments_structured": []}, "family": "GNR",
            "log_findings": {}, "comment_findings": {"tried": []}}


class TestFixVerificationClassification(unittest.TestCase):
    def test_same_signature_and_fix_present_is_ineffective(self):
        original = result(full_text="original failure")
        fix = result(title="fix P65 RC 2.0.2.0066", full_text="P65 RC 2.0.2.0066")
        current = result(full_text="P65 RC 2.0.2.0066 current failure")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertEqual(out["classification"], "FIX_INEFFECTIVE")

    def test_fix_build_not_present(self):
        original = result(full_text="original failure")
        fix = result(title="fix P65 RC 2.0.2.0066", full_text="P65 RC 2.0.2.0066")
        current = result(full_text="BIOS P64 RC 2.0.2.0065 current failure")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertEqual(out["classification"], "FIX_NOT_APPLIED")

    def test_different_signature(self):
        original = result(mechanism="UPI_CREDIT_STARVATION", bank="5", mcacod="0x100", mscod="0x10", ip="UPI")
        fix = result(title="fix P65", full_text="P65")
        current = result(full_text="P65 current failure")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertEqual(out["classification"], "NEW_DIFFERENT_ISSUE")

    def test_setup_defect_without_decoded_evidence(self):
        original = result(full_text="original")
        fix = result(title="fix", full_text="fix")
        current = no_evidence("wrong test setup and invalid configuration")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertEqual(out["classification"], "TEST_CASE_DEFECT")

    def test_ambiguous_is_insufficient(self):
        original = no_evidence("original")
        fix = no_evidence("fix")
        current = no_evidence("test ran")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertEqual(out["classification"], "INSUFFICIENT_EVIDENCE")

    def test_unfetchable_ticket_blocks_without_classification(self):
        original = result(error="DNS failure")
        fix = result(title="fix", full_text="fix")
        current = result()
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertTrue(out["blocked"])
        self.assertIsNone(out["classification"])
        self.assertIn("HSD 1 (original)", out["error"])

    def test_current_tried_and_combined_comments_are_exposed(self):
        comments = [{"author": "eng", "text": "reran with setup", "seq": 1}]
        original = result(comments=comments)
        fix = result(comments=comments)
        current = result(comments=comments, full_text="P65 RC 2.0.2.0066 current")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        self.assertEqual(out["tried"], ["engineer: reran with knob"])
        self.assertEqual(out["combined_comments_count"], 3)

    def test_render_contains_required_section_and_basis(self):
        original = result(full_text="original")
        fix = result(title="fix P65", full_text="P65")
        current = result(full_text="P65 current")
        out = build_fix_verification("3", "1", "2", current, original, fix)
        text = "\n".join(render_fix_verification(out))
        self.assertIn("## Fix-Verification Assessment", text)
        self.assertIn("Comparison Table", text)
        self.assertIn("Basis for classification", text)
        self.assertIn("FIX_INEFFECTIVE", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
