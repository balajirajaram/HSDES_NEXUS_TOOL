#!/usr/bin/env python3
"""Phase 3 (P0): HSDES posting is hardened and audited.

Analysis and posting are separate actions. A production post requires writes
enabled + explicit request + gate passed + relevant evidence + actor + reason.
``force`` can never bypass writes-disabled, a missing actor/reason, an
evidence-empty RCA, or an unresolved contradiction. Every real post attempt is
recorded as a durable audit event.

Deterministic; no network. HSDES writes remain disabled except in the tightly
scoped write-enabled cases below. Run: python -m unittest tests.test_posting_safety
"""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer as A  # noqa: E402


def _fake_client():
    return type("Client", (), {
        "enabled": True,
        "_article_meta": AsyncMock(return_value={"tenant": "server_platf"}),
        "build_comment_payload": lambda self, hsd_id, comment, tenant: {"hsd_id": hsd_id},
        "add_comment": AsyncMock(return_value={"ok": True, "new_id": "1"}),
        "verify_comment": AsyncMock(return_value={"verified": True, "matches": 1}),
    })()


def _evidence_result():
    return {"report_markdown": "strong",
            "log_findings": {"lines_scanned": 5000, "decoded": {}}}


def _run_update(result, *, writes, audit_dir, **kwargs):
    client = _fake_client()
    env = {"NEXUS_AUDIT_DIR": audit_dir, "HSDES_WRITE_ENABLED": "true" if writes else "false"}
    with patch.dict("os.environ", env, clear=False), \
         patch.object(A, "HSDESClient", return_value=client), \
         patch.object(A, "build_hsd_comment", return_value="comment"), \
         patch.object(A, "_post_gate", return_value=kwargs.pop("gate", {"allow": True})):
        out = asyncio.run(A.update_hsd_report("16031734105", result=result, **kwargs))
    return out, client


class TestPostingSafety(unittest.TestCase):

    def test_analysis_dry_run_never_posts(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(_evidence_result(), writes=True, audit_dir=tmp,
                                      dry_run=True, actor="a", reason="r")
        self.assertTrue(out["dry_run"])
        client.add_comment.assert_not_awaited()

    def test_writes_disabled_cannot_be_bypassed_by_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(_evidence_result(), writes=False, audit_dir=tmp,
                                      dry_run=False, force=True, actor="a", reason="r")
        self.assertTrue(out["draft_only"])
        self.assertEqual(out["reason"], "HSDES_WRITE_ENABLED is not set to true")
        client.add_comment.assert_not_awaited()

    def test_missing_actor_cannot_be_bypassed_by_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(_evidence_result(), writes=True, audit_dir=tmp,
                                      dry_run=False, force=True, actor="", reason="r")
        self.assertTrue(out["gated"])
        self.assertIn("actor", out["reason"])
        client.add_comment.assert_not_awaited()

    def test_missing_reason_cannot_be_bypassed_by_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(_evidence_result(), writes=True, audit_dir=tmp,
                                      dry_run=False, force=True, actor="a", reason="")
        self.assertTrue(out["gated"])
        self.assertIn("reason", out["reason"])
        client.add_comment.assert_not_awaited()

    def test_evidence_empty_rca_cannot_be_posted(self):
        empty = {"report_markdown": "strong", "log_findings": {"lines_scanned": 0, "decoded": {}}}
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(empty, writes=True, audit_dir=tmp,
                                      dry_run=False, force=True, actor="a", reason="r")
        self.assertTrue(out["gated"])
        self.assertIn("evidence", out["reason"])
        client.add_comment.assert_not_awaited()

    def test_contradiction_cannot_be_posted_even_with_force(self):
        result = {"report_markdown": "## Contradiction Detector\n- conflict\n",
                  "log_findings": {"lines_scanned": 5000, "decoded": {}}}
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(result, writes=True, audit_dir=tmp,
                                      dry_run=False, force=True, actor="a", reason="r",
                                      gate={"allow": True})
        self.assertTrue(out["gated"])
        self.assertIn("contradiction", out["reason"].lower())
        client.add_comment.assert_not_awaited()

    def test_weak_gate_blocks_without_force_and_audits(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(_evidence_result(), writes=True, audit_dir=tmp,
                                      dry_run=False, force=False, actor="a", reason="r",
                                      gate={"allow": False, "reason": "WORKING HYPOTHESIS"})
            lines = (Path(tmp) / "hsd_post_audit.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertTrue(out["gated"])
        client.add_comment.assert_not_awaited()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["action"], "BLOCKED")

    def test_reviewer_force_override_of_weak_gate_posts_and_audits_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, client = _run_update(_evidence_result(), writes=True, audit_dir=tmp,
                                      dry_run=False, force=True, actor="reviewer2",
                                      reason="manual reviewer override: owner confirmed offline",
                                      gate={"allow": False, "reason": "WORKING HYPOTHESIS"})
            event = json.loads((Path(tmp) / "hsd_post_audit.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertTrue(out["ok"])
        self.assertTrue(out["override"])
        client.add_comment.assert_awaited_once()
        self.assertEqual(event["action"], "POSTED")
        self.assertTrue(event["override"])
        self.assertEqual(event["actor"], "reviewer2")

    def test_audit_event_contains_no_raw_comment_or_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            _run_update(_evidence_result(), writes=True, audit_dir=tmp,
                        dry_run=False, force=False, actor="a", reason="r")
            raw = (Path(tmp) / "hsd_post_audit.jsonl").read_text(encoding="utf-8")
        event = json.loads(raw.splitlines()[0])
        self.assertNotIn("comment", event)
        self.assertTrue(event["report_hash"].startswith("sha256:"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
