#!/usr/bin/env python3
"""Phase 2 (P0): historical KB similarity is guidance, never direct confidence.

A historical signature match (KB recall or Axon similarity) must not:
  - establish root cause,
  - establish ownership,
  - satisfy evidence-required gates,
  - raise direct-evidence confidence,
  - pass the Posting Gate on its own.

Deterministic; no network. Run: python -m unittest tests.test_historical_guidance_isolation
"""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer as A  # noqa: E402


def _machine_decoded(ierr_source="CHA0"):
    return {
        "evidence": {
            "mc_status": {"status": "0xBA00000C4A000402", "mscod": "0x4A00",
                          "mcacod": "0x0402", "bank": "6", "bank_unit": "CCF",
                          "decode": "SAD non-corrupting error other"},
            "sockets": ["1"],
            "status_flags": {"VAL": True, "UC": True, "PCC": True, "EN": True},
        },
        "ierr_table": [{"socket": "1", "type": "IERR", "source_unit": ierr_source}],
        "boot_flow": {"reached_os": True},
    }


def _render(log_findings, recall, cf=None):
    target = {"id": "p2-probe", "title": "[CWF] probe", "full_text": "crashdump attached"}
    L = []
    audit = A._audit_root_cause_evidence(target, log_findings, recall, recall.get("matches"))
    A._render_causality_sections(L, target, log_findings, recall, cf, audit)
    md = "\n".join(L)
    return md, {"report_markdown": md, "log_findings": log_findings,
                "target": target, "comment_findings": cf}


def _confidence(md):
    sec = A._md_section(md, "## Root-Cause Confidence")
    m = re.search(r"(\d{1,3})\s*%", sec)
    return int(m.group(1)) if m else None


class TestHistoricalGuidanceIsolation(unittest.TestCase):

    def test_historical_item_tier_is_not_scoring(self):
        target = {"id": "x", "full_text": ""}
        recall = {"confidence": "High", "matches": [{"root_cause": "prior"}]}
        audit = A._audit_root_cause_evidence(target, {"lines_scanned": 10, "decoded": {}},
                                             recall, recall["matches"])
        hist = next(a for a in audit if a["label"] == "Historical Signature Match")
        self.assertEqual(hist["tier"], "HISTORICAL_GUIDANCE")
        self.assertEqual(hist["provenance"], "HISTORICAL GUIDANCE")
        self.assertNotIn(hist, A._scoring_evidence(audit))

    def test_similarity_alone_produces_no_numeric_confidence(self):
        # No machine evidence at all, only a strong KB match.
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        recall = {"confidence": "High",
                  "matches": [{"root_cause": "prior RCA", "resolution": "prior fix"}]}
        md, _ = _render(lf, recall)
        self.assertEqual(A._md_section(md, "## Root-Cause Confidence"), "")
        self.assertIsNone(_confidence(md))

    def test_similarity_alone_does_not_pass_posting_gate(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        recall = {"confidence": "High", "matches": [{"root_cause": "prior RCA"}]}
        _, result = _render(lf, recall)
        self.assertFalse(A._post_gate(result)["allow"])

    def test_historical_match_does_not_raise_confidence(self):
        # Identical machine evidence; one run has a strong historical match, one
        # does not. The confidence number must be identical.
        lf = {"lines_scanned": 50000, "decoded": _machine_decoded(),
              "signatures": [{"label": "IERR", "count": 19, "severity": "fatal"}]}
        recall_no = {"confidence": "Low", "matches": []}
        recall_hist = {"confidence": "High",
                       "matches": [{"root_cause": "prior", "resolution": "fix"}]}
        md_no, _ = _render(lf, recall_no)
        md_hist, _ = _render(lf, recall_hist)
        self.assertIsNotNone(_confidence(md_no))
        self.assertEqual(_confidence(md_no), _confidence(md_hist),
                         "a historical KB match must not change confidence")

    def test_provenance_legend_rendered_when_historical_present(self):
        lf = {"lines_scanned": 50000, "decoded": _machine_decoded(),
              "signatures": [{"label": "IERR", "count": 19, "severity": "fatal"}]}
        recall = {"confidence": "High",
                  "matches": [{"root_cause": "prior", "resolution": "fix"}]}
        L = []
        target = {"id": "p2", "full_text": "crashdump attached"}
        audit = A._audit_root_cause_evidence(target, lf, recall, recall["matches"])
        A._render_missing_evidence(L, audit)
        md = "\n".join(L)
        self.assertIn("HISTORICAL GUIDANCE", md)
        self.assertIn("never raise", md.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
