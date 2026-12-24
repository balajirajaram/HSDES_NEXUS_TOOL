#!/usr/bin/env python3
"""Regression tests for panic-context validation and mechanism-gated KB recall."""

import os
import gc
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.evidence_triage import build_evidence_plan  # noqa: E402
from app.kb_store import KBStore, normalize_terms  # noqa: E402
from app.log_analyzer import analyze_log  # noqa: E402
from app.node_triage import classify_failure  # noqa: E402


ARTIFACT = "systemd[1]: Description=Prevent reboot on Kernel Panic"
MCE_SERVICE = "[  OK  ] Started Machine Check Exception Logging Daemon."
PANIC_SERVICE = "Started Kernel Panic Handler Service."
STARTING_WATCHDOG = "Starting Kernel Panic Watchdog..."
REAL_MCE = "mce: [Hardware Error]: Machine check events logged"
REAL_PANIC = "[  99.123456] Kernel panic - not syncing: Fatal exception"
SOFT_LOCKUP = "\n".join([
    "[1.000] idxd 0000:8f:02.0: device probe complete",
    "[99.000] watchdog: BUG: soft lockup - CPU#487 stuck for 26s!",
    "RIP: ext4_end_io_rsv_work+0x10/0x20",
])


def kb_entry(text, source="A", eligible=True, **signature_fields):
    signature = {
        "family": "GNR", "unit": signature_fields.pop("unit", ""),
        "key_terms": normalize_terms(text), "error_string": text,
        **signature_fields,
    }
    return {
        "signature": signature,
        "root_cause": {"text": "stored cause", "confidence": "hypothesis"},
        "resolution": {"text": "", "source_hsd": source},
        "provenance": {"confidence_tag": "Low"},
        "eligible_for_root_cause_recall": eligible,
    }


class TestPanicContext(unittest.TestCase):
    def test_systemd_lifecycle_fault_words_are_suspect(self):
        for text in (MCE_SERVICE, PANIC_SERVICE, STARTING_WATCHDOG):
            finding = analyze_log(text)
            self.assertEqual(finding["signatures"], [])
            self.assertEqual(finding["timeline"], [])
            self.assertIn("BUCKET_TEXT_ARTIFACT_SUSPECTED",
                          finding["classification_flags"])
            plan = build_evidence_plan({"title": text, "failure_type": "MCE"}, decoded={})
            self.assertEqual(plan["failure_type"], "Unknown")
            self.assertEqual(plan["failure_type_source"],
                             "suspect_artifact_not_confirmed")
            self.assertEqual(classify_failure(text, "MCE"), [])

    def test_real_mce_still_classifies(self):
        finding = analyze_log(REAL_MCE)
        self.assertIn("MCE / Machine Check (MCA)",
                      [item["label"] for item in finding["signatures"]])
        failures = [event for event in finding["timeline"] if event.get("failure_point")]
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["label"], "MCE / Machine Check")

    def test_systemd_description_is_artifact_not_panic(self):
        finding = analyze_log(ARTIFACT)
        labels = [item["label"] for item in finding["signatures"]]
        self.assertNotIn("Kernel panic / call trace / hung task", labels)
        self.assertIn("BUCKET_TEXT_ARTIFACT_SUSPECTED", finding["classification_flags"])
        self.assertFalse(any(event.get("failure_point") for event in finding["timeline"]))

        plan = build_evidence_plan({"title": ARTIFACT, "description": ARTIFACT,
                                    "full_text": ARTIFACT}, decoded={})
        self.assertNotEqual(plan["failure_type"], "Kernel Panic")
        self.assertEqual(plan["failure_type_source"], "suspect_artifact_not_confirmed")
        self.assertIn("BUCKET_TEXT_ARTIFACT_SUSPECTED", plan["classification_flags"])
        self.assertNotIn("kernel_panic", classify_failure(ARTIFACT))

    def test_real_panic_banner_still_classifies(self):
        finding = analyze_log(REAL_PANIC)
        self.assertIn("Kernel panic / call trace / hung task",
                      [item["label"] for item in finding["signatures"]])
        self.assertTrue(any(event.get("failure_point") for event in finding["timeline"]))
        plan = build_evidence_plan({"title": "failure", "full_text": REAL_PANIC}, decoded={})
        self.assertEqual(plan["failure_type"], "Kernel Panic")
        self.assertIn("kernel_panic", classify_failure(REAL_PANIC))

    def test_soft_lockup_is_failure_point_with_or_without_artifact_prefix(self):
        for text in (SOFT_LOCKUP, ARTIFACT + "\n" + SOFT_LOCKUP):
            timeline = analyze_log(text)["timeline"]
            failures = [event for event in timeline if event.get("failure_point")]
            self.assertEqual(len(failures), 1)
            self.assertIn("soft lockup", failures[0]["text"].lower())
            self.assertNotIn("Prevent reboot", failures[0]["text"])


class TestMechanismGatedKB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.kb = KBStore(os.path.join(self.tmp.name, "kb.sqlite"))

    def tearDown(self):
        del self.kb
        gc.collect()
        self.tmp.cleanup()

    def test_title_overlap_only_cannot_score_high(self):
        self.kb.upsert(kb_entry(
            "Kernel Panic idxd 0000:8f:02.0",
            unit="idxd", failure_mechanism="kernel_panic",
            device_bdf="0000:8f:02.0"))
        result = self.kb.search(
            "Kernel Panic idxd 0000:8f:02.0 soft lockup ext4_end_io_rsv_work")
        self.assertNotEqual(result["confidence"], "High")
        self.assertLess(result["best_score"], 0.6)
        self.assertEqual(result["matches"][0]["similarity_basis"], "TITLE_OVERLAP_ONLY")

    def test_shared_rip_can_score_high(self):
        self.kb.upsert(kb_entry(
            "soft lockup RIP ext4_end_io_rsv_work+0x10/0x20",
            failure_mechanism="soft_lockup", rip_function="ext4_end_io_rsv_work"))
        result = self.kb.search(
            "watchdog BUG soft lockup RIP: ext4_end_io_rsv_work+0x20/0x40")
        self.assertEqual(result["confidence"], "High")
        self.assertEqual(result["matches"][0]["similarity_basis"], "SAME_RIP_FUNCTION")

    def test_shared_mca_triplet_can_score_high(self):
        self.kb.upsert(kb_entry(
            "bank 6 MCACOD 0x0402 MSCOD 0x0830 watchdog",
            bank="6", mcacod="0x0402", mscod="0x0830",
            failure_mechanism="machine_check"))
        result = self.kb.search(
            "MCA bank 6 MCACOD=0x0402 MSCOD=0x0830 watchdog")
        self.assertEqual(result["confidence"], "High")
        self.assertEqual(result["matches"][0]["similarity_basis"], "SAME_MCA_SIGNATURE")

    def test_ineligible_entry_is_not_returned(self):
        self.kb.upsert(kb_entry(
            "soft lockup RIP ext4_end_io_rsv_work",
            eligible=False, failure_mechanism="soft_lockup",
            rip_function="ext4_end_io_rsv_work"))
        result = self.kb.search("soft lockup RIP ext4_end_io_rsv_work")
        self.assertEqual(result["matches"], [])
        self.assertEqual(result["confidence"], "None")


if __name__ == "__main__":
    unittest.main(verbosity=2)
