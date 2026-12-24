#!/usr/bin/env python3
"""Tests for the read-only GNR coherency monitor collection script."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import gnr_coherency_monitor_dump as monitor  # noqa: E402


class Register:
    def __init__(self, value):
        self.value = value

    def read(self):
        return self.value


class TestRegisterDiscovery(unittest.TestCase):
    def test_discovers_monitors_and_excludes_destructive_names(self):
        container = type("Container", (), {})()
        container.ring_ingress_occupancy = Register(11)
        container.ring_egress_stall = Register(22)
        container.reg_hor_dst_sbo_cred_agt0_ad_type = Register(33)
        container.clear_counter = Register(44)

        names = [name for name, _ in monitor._discover_registers(container)]

        self.assertEqual(names, [
            "reg_hor_dst_sbo_cred_agt0_ad_type",
            "ring_egress_stall",
            "ring_ingress_occupancy",
        ])
        self.assertEqual(monitor._read_value(container.ring_ingress_occupancy), 11)

    def test_resolves_known_cms_layout(self):
        cms = object()
        scf_cms = type("ScfCms", (), {"scf_cms0": cms})()
        scf = type("Scf", (), {"scf_cms": scf_cms})()
        uncore = type("Uncore", (), {"scf": scf})()
        socket = type("Socket", (), {"compute0": type("Compute", (), {"uncore": uncore})()})()
        sv_obj = type("Sv", (), {"socket0": socket})()

        resolved, path = monitor._cms_object(sv_obj, "socket0")

        self.assertIs(resolved, cms)
        self.assertEqual(path, "compute0.uncore.scf.scf_cms.scf_cms0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
