#!/usr/bin/env python3
"""Regression tests: evidence-investigation report body (_render_evidence_investigation).

Verifies the primary report body follows the hsd-evidence-investigation format —
numbered facts with citations, fact/inference split, earliest divergence, primary
+ alternative hypotheses, falsification, a per-claim confidence table (always),
open questions, recommended validation, and the read-only disclaimer.
Deterministic; no network. Run: python -m unittest tests.test_evidence_investigation
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer as A  # noqa: E402
from app.decoders import fabric_scope as F  # noqa: E402

_UPI = "\n".join(
    f"socket{s}.io0.uncore.upi.upi{p}.upi_regs.ktilll_tx_crd_p0 - 0x00003fe{p}"
    for s in range(4) for p in (0, 1))
_CHA = ("|0|socket0.compute0.uncore.cha.cha28|4|4|"
        "{'occ': 257761974, 'inserts': 1056271, 'latency': 244.0}|"
        "{'occ': 1, 'inserts': 1, 'latency': 1.0}|compute|0|")
_MCA = "socket0.compute0.uncore.cha.cha4.util.mc_status = 0x20000000000000"


def _render(target=None, log_findings=None, cf=None, recall=None, audit=None):
    L = []
    if target is None:
        target = {"title": "coherency stress hang", "family": "BHS"}
    A._render_evidence_investigation(
        L, "15019842357", target,
        log_findings or {}, cf or {}, recall or {"matches": []}, audit or [], None)
    return "\n".join(L)


class TestStructure(unittest.TestCase):

    def setUp(self):
        self.lf = {"fabric": F.assess(_UPI + "\n" + _CHA + "\n" + _MCA),
                   "lines_scanned": 500, "decoded": {}}
        self.md = _render(log_findings=self.lf)

    def test_all_nine_sections_present(self):
        for h in ["# Evidence Investigation",
                  "## 1. Observed facts",
                  "## 2. Assumptions & inferences",
                  "## 3. Expected vs actual",
                  "## 4. Earliest demonstrated divergence",
                  "## 5. Root-cause hypothesis",
                  "## 6. Falsification evidence",
                  "## 7. Confidence (by claim)",
                  "## 8. Unresolved questions",
                  "## 9. Recommended validation"]:
            self.assertIn(h, self.md)

    def test_facts_have_citations(self):
        self.assertIn("| # | Fact | Source |", self.md)
        self.assertIn("status_scope / pysv register dump", self.md)
        self.assertIn("| F1 |", self.md)

    def test_confidence_table_always_present(self):
        self.assertIn("| Claim | Confidence | Basis |", self.md)
        self.assertIn("Mechanism", self.md)

    def test_falsification_rules_out_starvation_and_mca(self):
        self.assertIn("UPI-credit-starvation claim is falsified", self.md)
        self.assertIn("machine-check claim is falsified", self.md)

    def test_read_only_disclaimer(self):
        self.assertIn("read-only", self.md)
        self.assertIn("nothing has been modified or published", self.md)


class TestThinEvidence(unittest.TestCase):
    """Even with no decoded evidence the skeleton (incl. confidence table) renders."""

    def test_skeleton_and_confidence_when_no_decode(self):
        md = _render(target={}, log_findings={})
        self.assertIn("## 7. Confidence (by claim)", md)
        self.assertIn("| Claim | Confidence | Basis |", md)
        self.assertIn("No decoded facts were available", md)


class TestRejectedSiblingsFalsification(unittest.TestCase):

    def test_rejected_siblings_weaken_silicon_defect(self):
        md = _render(recall={"matches": [
            {"id": 1, "status": "rejected.cannot_reproduce"},
            {"id": 2, "status": "rejected"}]})
        self.assertIn("were rejected/cannot-reproduce", md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
