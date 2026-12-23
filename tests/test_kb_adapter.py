#!/usr/bin/env python3
"""Phase 9 (P0): SharePoint KB boundary — fail-closed adapters + approval gate.

Only approved, schema-valid, sanitized records are publishable. Sync is fail
closed when no approved client is configured; a dry-run writes a sanitized local
export and never claims an upload. Deterministic; no network.

Run: python -m unittest tests.test_kb_adapter
"""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import kb_adapter as K  # noqa: E402


def _record(**overrides):
    base = {
        "record_id": "kb-0001",
        "schema_version": K.SCHEMA_VERSION,
        "product": "GNR",
        "platform": "GNR_SP",
        "sanitized_signature": "MCACOD 0x0402 MSCOD 0x4A00 bank6 CCF shutdown",
        "validated_rca_summary": "UPI phy L0p exit reset; fabric error. Fix validated.",
        "provenance_refs": ["16031734105", "axon:abcd-1234"],
        "reviewer": "reviewer1",
        "approval_state": "APPROVED",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source_hash": "sha256:deadbeef",
    }
    base.update(overrides)
    return base


class TestSchemaValidation(unittest.TestCase):

    def test_valid_record_passes(self):
        self.assertEqual(K.validate_kb_record(_record()), [])

    def test_missing_required_field_fails(self):
        rec = _record()
        del rec["reviewer"]
        self.assertIn("missing required field: reviewer", K.validate_kb_record(rec))

    def test_unknown_field_rejected(self):
        rec = _record(raw_log="BMC-SERIAL dump ...")
        errors = K.validate_kb_record(rec)
        self.assertTrue(any("unexpected field" in e for e in errors))

    def test_bad_approval_state_rejected(self):
        self.assertIn("invalid approval_state", K.validate_kb_record(_record(approval_state="MAYBE")))


class TestSensitiveGuard(unittest.TestCase):

    def test_secret_like_content_flagged(self):
        self.assertTrue(K.contains_sensitive(_record(notes="token=ABC123 bearer")))

    def test_raw_evidence_flagged(self):
        self.assertTrue(K.contains_sensitive(_record(notes="see operating-system.txt crashdump")))

    def test_clean_record_not_flagged(self):
        self.assertFalse(K.contains_sensitive(_record()))


class TestPublisher(unittest.TestCase):

    def _publisher(self):
        return K.KBPublisher(K.ApprovedSharePointSyncAdapter(enabled=False))

    def test_only_approved_records_are_published(self):
        prep = self._publisher().prepare([_record(approval_state="IN_REVIEW")])
        self.assertEqual(prep["approved"], [])
        self.assertEqual(prep["rejected"][0]["reason"], "not approved")

    def test_duplicate_identical_is_skipped(self):
        prep = self._publisher().prepare([_record(), _record()])
        self.assertEqual(len(prep["approved"]), 1)
        self.assertTrue(any("duplicate" in str(r["reason"]) for r in prep["rejected"]))

    def test_conflicting_duplicate_is_rejected(self):
        prep = self._publisher().prepare([_record(), _record(source_hash="sha256:different")])
        self.assertEqual(len(prep["approved"]), 1)
        self.assertTrue(any("conflict" in str(r["reason"]) for r in prep["rejected"]))

    def test_sensitive_record_is_rejected(self):
        prep = self._publisher().prepare([_record(notes="password=hunter2")])
        self.assertEqual(prep["approved"], [])
        self.assertIn("sensitive", str(prep["rejected"][0]["reason"]))

    def test_sync_not_configured_fails_closed(self):
        status = K.ApprovedSharePointSyncAdapter(enabled=False).status()
        self.assertEqual(status["state"], "NOT_CONFIGURED")
        out = K.ApprovedSharePointSyncAdapter(enabled=False).publish([_record()], dry_run=False)
        self.assertFalse(out["published"])
        self.assertEqual(out["state"], "NOT_CONFIGURED")

    def test_dry_run_sync_writes_sanitized_export_without_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self._publisher().dry_run_sync(
                [_record(), _record(record_id="kb-0002", source_hash="sha256:feed")], tmp)
            self.assertFalse(result["published"])
            self.assertEqual(result["approved_count"], 2)
            pkg = json.loads(Path(result["exported_package"]).read_text(encoding="utf-8"))
            self.assertEqual(pkg["schema_version"], K.SCHEMA_VERSION)
            # Export carries only allowed, sanitized fields.
            for rec in pkg["records"]:
                self.assertTrue(set(rec).issubset(K.ALLOWED_FIELDS))
            raw = json.dumps(pkg)
            for banned in ("password", "token", "cookie", "crashdump"):
                self.assertNotIn(banned, raw.lower())

    def test_local_adapter_always_available(self):
        self.assertEqual(K.LocalSqliteAdapter().status()["state"], "AVAILABLE")

    def test_readonly_snapshot_not_configured_without_path(self):
        self.assertEqual(K.ReadOnlySharePointSnapshotAdapter("").status()["state"], "NOT_CONFIGURED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
