#!/usr/bin/env python3
"""Phase 4 (P0): explicit Cluster vs Benchtop evidence routing.

Cluster and Benchtop collection are explicitly separated. Automatic mode never
starts Benchtop SSH; a Benchtop system is never auto-sent to the Cluster Log
Extractor; an unknown system type performs no remote collection. SSH is disabled
by default and requires manual mode + explicit request + configured target +
authorization. Deterministic; no network.

Run: python -m unittest tests.test_system_routing
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import system_routing as R  # noqa: E402

_CLUSTER_HOST = "cs17ca101rs1110"   # cluster node grammar


class TestSystemRouting(unittest.TestCase):

    def test_cluster_hostname_routes_to_log_extractor(self):
        d = R.decide_routing(platform="GNR", hostname=_CLUSTER_HOST, mode="automatic")
        self.assertEqual(d["system_type"], R.SYSTEM_CLUSTER)
        self.assertEqual(d["source"], R.SOURCE_CLUSTER_LOG_EXTRACTOR)
        self.assertTrue(d["remote_collection_allowed"])
        self.assertFalse(d["ssh_allowed"])

    def test_benchtop_hostname_no_auto_source(self):
        target = {"title": "[Benchtop][GNR] PythonSV bench hang", "full_text": "NUC bench"}
        d = R.decide_routing(platform="GNR", target=target, mode="automatic")
        self.assertEqual(d["system_type"], R.SYSTEM_BENCHTOP)
        self.assertEqual(d["source"], R.SOURCE_NONE)
        self.assertFalse(d["remote_collection_allowed"])
        self.assertEqual(d["state"], "MANUAL_COLLECTION_REQUIRED")

    def test_unknown_hostname_is_classification_required(self):
        d = R.decide_routing(platform="", hostname="", target={"title": "mystery failure"})
        self.assertEqual(d["system_type"], R.SYSTEM_UNKNOWN)
        self.assertEqual(d["state"], "CLASSIFICATION_REQUIRED")
        self.assertFalse(d["remote_collection_allowed"])

    def test_missing_system_type_performs_no_remote_collection(self):
        d = R.decide_routing()
        self.assertEqual(d["system_type"], R.SYSTEM_UNKNOWN)
        self.assertEqual(d["source"], R.SOURCE_NONE)
        self.assertFalse(d["remote_collection_allowed"])

    def test_incorrect_platform_hostname_combo_benchtop_marker_wins_over_cluster_platform(self):
        # Cluster-ish platform but an explicit benchtop marker and a non-cluster host.
        target = {"title": "GNR benchtop repro on local NUC", "full_text": "benchtop"}
        d = R.decide_routing(platform="GNR", hostname="localnuc01", target=target)
        self.assertEqual(d["system_type"], R.SYSTEM_BENCHTOP)
        self.assertEqual(d["source"], R.SOURCE_NONE)

    def test_explicit_ssh_unauthorized_is_blocked(self):
        target = {"title": "[Benchtop] bench repro", "full_text": "benchtop"}
        d = R.decide_routing(platform="GNR", hostname="benchnuc01", target=target,
                             mode="manual", ssh_requested=True, ssh_authorized=False)
        self.assertEqual(d["state"], "SSH_UNAUTHORIZED")
        self.assertFalse(d["ssh_allowed"])

    def test_automatic_mode_benchtop_never_ssh(self):
        target = {"title": "[Benchtop] bench repro", "full_text": "benchtop"}
        d = R.decide_routing(platform="GNR", hostname="benchnuc01", target=target,
                             mode="automatic", ssh_requested=True, ssh_authorized=True)
        self.assertEqual(d["state"], "SSH_REQUIRES_MANUAL")
        self.assertFalse(d["ssh_allowed"])

    def test_manual_authorized_ssh_routes_to_ssh(self):
        target = {"title": "[Benchtop] bench repro", "full_text": "benchtop"}
        d = R.decide_routing(platform="GNR", hostname="benchnuc01", target=target,
                             mode="manual", ssh_requested=True, ssh_authorized=True)
        self.assertEqual(d["system_type"], R.SYSTEM_BENCHTOP)
        self.assertEqual(d["source"], R.SOURCE_SSH)
        self.assertTrue(d["ssh_allowed"])
        self.assertEqual(d["state"], "ROUTED")

    def test_cluster_never_auto_starts_ssh(self):
        d = R.decide_routing(platform="GNR", hostname=_CLUSTER_HOST, mode="automatic",
                             ssh_requested=True, ssh_authorized=True)
        self.assertEqual(d["system_type"], R.SYSTEM_CLUSTER)
        self.assertEqual(d["source"], R.SOURCE_CLUSTER_LOG_EXTRACTOR)
        self.assertFalse(d["ssh_allowed"])

    def test_routing_preview_is_dry_run_text(self):
        d = R.decide_routing(platform="GNR", hostname=_CLUSTER_HOST)
        preview = R.routing_preview(d)
        self.assertIn("dry-run", preview.lower())
        self.assertIn("Selected source", preview)
        self.assertIn(R.SOURCE_CLUSTER_LOG_EXTRACTOR, preview)


if __name__ == "__main__":
    unittest.main(verbosity=2)
