#!/usr/bin/env python3
"""Regression tests: coherence-fabric evidence layer (fabric_scope).

Covers the UPI credit / CHA-TOR occupancy / VAL-gated mca_dump interpretation
that lets NEXUS call a no-machine-check "slowness/hang" the way a UPI/RAS debug
engineer reads it off the register dump (HSD 15019842357 class).
Deterministic; no network. Run: python -m unittest tests.test_fabric_scope
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.decoders import fabric_scope as F  # noqa: E402
from app import analyzer as A  # noqa: E402
from app import log_triage as T  # noqa: E402


# Real signatures from HSD 15019842357 WW39.1 status_scope + pysv dumps.
_HEALTHY_UPI = "\n".join(
    f"socket{s}.io0.uncore.upi.upi{p}.upi_regs.ktilll_tx_crd_p0 - 0x00003fe{p}"
    for s in range(4) for p in (0, 1)
) + "\n" + "\n".join(
    f"socket{s}.io1.uncore.upi.upi2.upi_regs.ktilll_tx_crd_p0 - 0x00000000"
    for s in range(4)
)
_CONGESTED_CHA = "\n".join([
    "|0|socket0.compute0.uncore.cha.cha28|4|4|{'occ': 257761974, 'inserts': 1056271, 'latency': 244.0}|{'occ': 1, 'inserts': 1, 'latency': 1.0}|compute|0|",
    "|1|socket1.compute0.uncore.cha.cha55|5|8|{'occ': 212116173, 'inserts': 1771389, 'latency': 119.7}|{'occ': 1, 'inserts': 1, 'latency': 1.0}|compute|0|",
])
_IDLE_MCA = "\n".join([
    "socket0.cpu.core4.ml2_cr_mc3_status = 0x0",
    "socket0.compute0.uncore.cha.cha4.util.mc_status = 0x20000000000000",
    "socket1.compute0.uncore.cha.cha5.util.mc_status = 0x20000000000000",
])
_STARVED_UPI = (
    "socket0.io0.uncore.upi.upi0.upi_regs.ktilll_tx_crd_p0 - 0x00003b02\n"
    "socket1.io0.uncore.upi.upi1.upi_regs.ktilll_tx_crd_p0 - 0x00003fe0\n"
)
_FATAL_MCA = "socket0.compute0.uncore.cha.cha6.mc_status = 0xBA00000000000000"


class TestUpiCredits(unittest.TestCase):

    def test_active_links_healthy_unused_ports_not_starvation(self):
        links = F.parse_upi_tx_credits(_HEALTHY_UPI)
        active = [l for l in links if l["state"] != "inactive"]
        inactive = [l for l in links if l["state"] == "inactive"]
        self.assertEqual(len(active), 8)
        self.assertEqual(len(inactive), 4)
        self.assertTrue(all(l["state"] == "healthy" for l in active))
        self.assertEqual([l for l in links if l["state"] == "depleted"], [])

    def test_depleted_credit_is_starvation(self):
        links = F.parse_upi_tx_credits(_STARVED_UPI)
        depleted = [l for l in links if l["state"] == "depleted"]
        self.assertEqual(len(depleted), 1)
        self.assertEqual(depleted[0]["value"], "0x00003b02")


class TestChaOccupancy(unittest.TestCase):

    def test_high_latency_flagged_congested(self):
        rows = F.parse_cha_occupancy(_CONGESTED_CHA)
        self.assertEqual(len(rows), 2)
        self.assertEqual(max(r["occ"] for r in rows), 257761974)
        self.assertTrue(all(r["latency"] >= 100 for r in rows))


class TestMcaDumpValGate(unittest.TestCase):

    def test_idle_bit_not_a_machine_check(self):
        d = F.parse_mca_dump(_IDLE_MCA)
        self.assertEqual(d["valid_mca"], [])
        self.assertIn("0x20000000000000", d["distinct_values"])

    def test_val_bit_set_is_valid_mca(self):
        d = F.parse_mca_dump(_FATAL_MCA)
        self.assertEqual(len(d["valid_mca"]), 1)
        self.assertTrue(d["valid_mca"][0]["uc"])


class TestAssessVerdict(unittest.TestCase):

    def test_congestion_verdict_no_mca_no_starvation(self):
        a = F.assess(_HEALTHY_UPI + "\n" + _CONGESTED_CHA + "\n" + _IDLE_MCA)
        self.assertEqual(a["verdict"], "COHERENCE_FABRIC_CONGESTION")
        self.assertEqual(a["upi_credits"]["depleted"], 0)
        self.assertEqual(a["mca_dump"]["valid_mca"], 0)
        self.assertGreater(a["cha_occupancy"]["peak_occ"], 200_000_000)

    def test_starvation_verdict(self):
        a = F.assess(_STARVED_UPI + "\n" + _CONGESTED_CHA)
        self.assertEqual(a["verdict"], "UPI_CREDIT_STARVATION")

    def test_no_fabric_registers_returns_none(self):
        self.assertIsNone(F.assess("just some unrelated log text\nboot ok"))


class TestTriageIntegration(unittest.TestCase):

    def test_fabric_congestion_surfaces_as_hypothesis(self):
        out = T.triage_logs(_HEALTHY_UPI + "\n" + _CONGESTED_CHA + "\n" + _IDLE_MCA)
        self.assertIsNotNone(out)
        self.assertTrue((out.get("fabric") or {}).get("present"))
        self.assertEqual(out["fabric"]["verdict"], "COHERENCE_FABRIC_CONGESTION")
        self.assertTrue(any("congestion" in h["text"].lower()
                            for h in out["hypotheses"]))


class TestReport(unittest.TestCase):

    def test_render_fabric_section_present(self):
        log_findings = {"fabric": F.assess(
            _HEALTHY_UPI + "\n" + _CONGESTED_CHA + "\n" + _IDLE_MCA)}
        L = []
        A._render_fabric_scope(L, log_findings)
        md = "\n".join(L)
        self.assertIn("Coherence-Fabric Analysis", md)
        self.assertIn("ktilll_tx_crd_p0", md)
        self.assertIn("CHA TOR occupancy", md)

    def test_render_skips_when_absent(self):
        L = []
        A._render_fabric_scope(L, {"fabric": None})
        self.assertEqual(L, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
