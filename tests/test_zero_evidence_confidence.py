#!/usr/bin/env python3
"""Phase 1 (P0): zero-evidence confidence invariant.

A numerical RCA confidence must NEVER render when there is no relevant machine
evidence. Relevant evidence = scanned log lines, decoded machine evidence, or an
artifact explicitly marked evidence_found. Attachment counts, artifact
download/extract state, historical KB similarity, human claims, and MCP text are
NOT evidence. Deterministic; no network.

Run: python -m unittest tests.test_zero_evidence_confidence
"""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer as A  # noqa: E402


def _machine_decoded():
    """Decoded block with real MCA machine evidence."""
    return {
        "evidence": {
            "mc_status": {"status": "0xBA00000C4A000402", "mscod": "0x4A00",
                          "mcacod": "0x0402", "bank": "6", "bank_unit": "CCF",
                          "decode": "SAD non-corrupting error other"},
            "sockets": ["1"],
            "status_flags": {"VAL": True, "UC": True, "PCC": True, "EN": True},
        },
        "ierr_table": [{"socket": "1", "type": "IERR", "source_unit": "CHA0"}],
        "boot_flow": {"reached_os": True},
    }


def _render(log_findings, cf=None, recall=None, artifact_retrieval=None,
            attachments_fetched=0):
    recall = recall if recall is not None else {"confidence": "Low", "matches": []}
    target = {"id": "audit-probe", "title": "[CWF] probe", "full_text": ""}
    L = []
    audit = A._audit_root_cause_evidence(target, log_findings, recall, [])
    A._render_causality_sections(L, target, log_findings, recall, cf, audit,
                                 artifact_retrieval=artifact_retrieval,
                                 attachments_fetched=attachments_fetched)
    return "\n".join(L)


def _confidence_section_has_percent(md: str) -> bool:
    sec = A._md_section(md, "## Root-Cause Confidence")
    return bool(re.search(r"\d+\s*%", sec))


def _any_percent_outside_support(md: str) -> bool:
    """A numeric percent must not appear in the Root-Cause Confidence section or
    the Investigation Guidance section when evidence is blocked."""
    for header in ("## Root-Cause Confidence", "## Investigation Guidance"):
        sec = A._md_section(md, header)
        if re.search(r"\d+\s*%", sec):
            return True
    return False


class TestZeroEvidenceInvariant(unittest.TestCase):
    """Direct tests of the shared invariant."""

    def test_zero_lines_fetched_attachment_evidence_found_false_blocks(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        artifacts = [{"source": "HSDES attachments",
                      "state": "ANALYZED_NO_RELEVANT_EVIDENCE", "evidence_found": False}]
        self.assertFalse(A._relevant_evidence_present(lf, artifacts))
        self.assertTrue(A._presentation_evidence_blocked(lf, artifacts, attachments_fetched=1))

    def test_zero_lines_human_claim_blocks(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        cf = {"root_cause": "VR issue caused the cascade", "root_cause_author": "someone"}
        # The human claim is not passed to the invariant at all; it is not evidence.
        self.assertFalse(A._relevant_evidence_present(lf, None))
        md = _render(lf, cf=cf)
        self.assertFalse(_confidence_section_has_percent(md))

    def test_zero_lines_historical_kb_match_blocks(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        recall = {"confidence": "High",
                  "matches": [{"root_cause": "prior RCA", "resolution": "prior fix"}]}
        self.assertFalse(A._relevant_evidence_present(lf, None))
        md = _render(lf, recall=recall)
        self.assertFalse(_confidence_section_has_percent(md))
        self.assertFalse(_any_percent_outside_support(md))

    def test_failed_artifact_download_blocks(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        artifacts = [{"source": "LOG_EXTRACTOR", "state": "DOWNLOAD_FAILED",
                      "failure_category": "TIMEOUT"}]
        self.assertFalse(A._relevant_evidence_present(lf, artifacts))
        self.assertTrue(A._presentation_evidence_blocked(lf, artifacts))

    def test_header_only_log_extractor_zip_blocks(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        artifacts = [{"source": "LOG_EXTRACTOR", "state": "EXTRACTED",
                      "evidence_found": False, "meaningful_lines": 0}]
        self.assertFalse(A._relevant_evidence_present(lf, artifacts))
        self.assertTrue(A._presentation_evidence_blocked(lf, artifacts))

    def test_valid_machine_evidence_not_blocked(self):
        lf = {"lines_scanned": 50000, "decoded": _machine_decoded(),
              "signatures": [{"label": "IERR", "count": 19, "severity": "fatal"}]}
        self.assertTrue(A._relevant_evidence_present(lf, None))
        self.assertFalse(A._presentation_evidence_blocked(lf, None))

    def test_decoded_evidence_with_zero_lines_is_not_blocked(self):
        # Real decoded MCA from ticket text (no scanned log lines) is evidence.
        lf = {"lines_scanned": 0, "decoded": _machine_decoded(), "signatures": []}
        self.assertTrue(A._relevant_evidence_present(lf, None))
        self.assertFalse(A._presentation_evidence_blocked(lf, None))


class TestZeroEvidenceRendering(unittest.TestCase):
    """Rendered reports must not show a numeric confidence when blocked."""

    def test_blocked_render_has_no_confidence_percent(self):
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        artifacts = [{"source": "LOG_EXTRACTOR", "state": "EXTRACTED",
                      "evidence_found": False}]
        md = _render(lf, artifact_retrieval=artifacts, attachments_fetched=1)
        self.assertEqual(A._md_section(md, "## Root-Cause Confidence"), "")
        self.assertIn("## Investigation Guidance", md)
        self.assertFalse(_any_percent_outside_support(md),
                         "no numeric percent may appear in a blocked confidence section")

    def test_blocked_render_ceiling_line_percent_suppressed(self):
        # A comment claim previously forced a ceiling line like "capped at 60%".
        lf = {"lines_scanned": 0, "decoded": {}, "signatures": []}
        cf = {"root_cause": "VR issue", "root_cause_author": "someone"}
        md = _render(lf, cf=cf, attachments_fetched=1)
        self.assertNotIn("Ceiling applied", A._md_section(md, "## Investigation Guidance"))
        self.assertFalse(_any_percent_outside_support(md))

    def test_valid_evidence_render_shows_confidence_percent(self):
        lf = {"lines_scanned": 50000, "decoded": _machine_decoded(),
              "signatures": [{"label": "IERR", "count": 19, "severity": "fatal"}]}
        md = _render(lf)
        self.assertNotEqual(A._md_section(md, "## Root-Cause Confidence"), "")
        self.assertTrue(_confidence_section_has_percent(md))


if __name__ == "__main__":
    unittest.main(verbosity=2)
