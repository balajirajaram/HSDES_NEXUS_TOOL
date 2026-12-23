#!/usr/bin/env python3
"""Phase 6 (P0): one canonical RCA result model drives benchmark and renderers.

The benchmark (via ``extract_ownership``) and the report/comment path must read
the same resolved fields from ``resolve_canonical_rca`` — no independent
ownership fallback. Deterministic; no network.

Run: python -m unittest tests.test_canonical_rca_parity
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer as A  # noqa: E402

_STRONG_MD = (
    "## Engineer Verdict Audit\n- **Verdict type:** CONFIRMED ROOT CAUSE\n\n"
    "## Ownership Evidence Ladder\n- **Ownership Confidence:** HIGH\n\n"
    "## Root-Cause Confidence\n- **Confidence:** 90%\n"
)


def _result(decoded, md=_STRONG_MD, lines=50000, artifacts=None, attachments_fetched=0):
    return {"report_markdown": md,
            "log_findings": {"decoded": decoded, "lines_scanned": lines},
            "artifact_retrieval": artifacts, "attachments_fetched": attachments_fetched}


class TestCanonicalParity(unittest.TestCase):

    def _assert_owner_parity(self, result):
        canon = A.resolve_canonical_rca(result)
        own = A.extract_ownership(result)
        self.assertEqual(own["owning_ip"], canon["owning_ip"])
        self.assertEqual(own["socket"], canon["socket"])
        self.assertEqual(own["first_error"], canon["first_error"])
        self.assertEqual(own["confidence"], canon["confidence"])
        self.assertEqual(own["contradiction"], canon["contradiction"])
        return canon

    def test_missing_bank_unit_uses_first_ierr_in_both_paths(self):
        decoded = {"evidence": {"mc_status": {}},
                   "ierr_table": [{"socket": "1", "type": "IERR", "source_unit": "CHA0"}]}
        result = _result(decoded)
        canon = self._assert_owner_parity(result)
        self.assertEqual(canon["owning_ip"], "CHA0")
        # The posted comment must show the SAME canonical owner (previously the
        # comment used bank_unit only and would have shown "Unknown").
        comment = A.build_hsd_comment(result)
        self.assertIn("CHA0", comment)

    def test_multiple_sockets_resolve_consistently(self):
        decoded = {"evidence": {"mc_status": {"bank_unit": "CCF", "bank": "6"},
                                "sockets": ["0", "1"],
                                "socket_provenance": {"resolved_socket": "1"}},
                   "ierr_table": []}
        result = _result(decoded)
        canon = self._assert_owner_parity(result)
        self.assertEqual(canon["socket"], "1")
        self.assertEqual(canon["sockets"], ["0", "1"])

    def test_unknown_owner_is_empty_in_both_paths(self):
        decoded = {"evidence": {"mc_status": {}}, "ierr_table": []}
        result = _result(decoded)
        canon = self._assert_owner_parity(result)
        self.assertEqual(canon["owning_ip"], "")

    def test_evidence_blocked_case_has_no_confidence_value(self):
        decoded = {}
        result = _result(decoded, md="## Investigation Guidance\n- collect logs\n", lines=0)
        canon = A.resolve_canonical_rca(result)
        own = A.extract_ownership(result)
        self.assertEqual(canon["confidence_state"], "BLOCKED")
        self.assertIsNone(canon["confidence_value"])
        self.assertEqual(canon["confidence"], 0)
        self.assertEqual(own["confidence"], 0)
        self.assertEqual(canon["root_cause_status"], "EVIDENCE_REQUIRED")

    def test_contradiction_open_case_flags_in_both_paths(self):
        decoded = {"evidence": {"mc_status": {"bank_unit": "CCF", "bank": "6"}},
                   "ierr_table": [{"socket": "1", "source_unit": "PUNIT"}]}
        md = _STRONG_MD + "\n## Contradiction Detector\n- conflict\n"
        result = _result(decoded, md=md)
        canon = self._assert_owner_parity(result)
        self.assertTrue(canon["contradiction"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
