"""Autonomous router wired into analyze() — integration tests (offline, read-only)."""
import asyncio
import unittest
from unittest.mock import patch

from app import analyzer
from app import intent_router as ir
from app import skill_adapters as sa
from app.config import Config

_TARGET = {
    "title": "MCA machine check on GNR",
    "full_text": "Machine Check MCA bank 20 MCACOD 0x90 UPI TOR timeout",
    "description": "",
    "comments_structured": [],
    "raw": {},
    "family": "GNR",
}
_LOG = "Machine Check MCA bank 20 status 0x9000000000000090 UPI TOR timeout fatal"


def _run(target=None, log_text=_LOG, artifacts=None):
    tgt = dict(target or _TARGET)
    with patch.object(analyzer, "analyze_log",
                      return_value={"lines_scanned": 1, "signatures": []}), \
         patch.object(analyzer, "triage_logs",
                      return_value={"post": None, "kinds": [], "bios": None, "mca": None}):
        return asyncio.run(analyzer.analyze(
            "15000000099", "mca failure", target_override=tgt,
            offline_mode=True, log_text=log_text))


class _FlagGuard(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(Config, k) for k in dir(Config) if k.startswith("NEXUS_ENABLE")}

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(Config, k, v)


class TestRouterOffParity(_FlagGuard):
    def test_router_off_plan_is_none(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = False
        result = _run()
        self.assertIsInstance(result, dict)
        self.assertIsNone(result.get("autonomous_capability_plan"))


class TestRouterOn(_FlagGuard):
    def test_router_on_attaches_plan(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        result = _run()
        plan = result.get("autonomous_capability_plan")
        self.assertIsInstance(plan, dict)
        self.assertIn("DECODE_MCA", plan["detected_intents"])

    def test_large_log_selects_targeted_search(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        result = _run(log_text=("boot telemetry\n" * 1200) + _LOG)
        plan = result["autonomous_capability_plan"]
        ran = {r["skill_name"] for r in plan["results"]}
        self.assertIn("targeted_log_search", ran)

    def test_crashdump_selects_crash_parser(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER = True
        tgt = dict(_TARGET)
        tgt["raw"] = {"attachments": [{"filename": "node0_crashdump.tar.gz"}]}
        with patch.object(analyzer, "analyze_log", return_value={"lines_scanned": 1, "signatures": []}), \
             patch.object(analyzer, "triage_logs", return_value={"post": None, "kinds": [], "bios": None, "mca": None}):
            result = asyncio.run(analyzer.analyze(
                "15000000098", "crash", target_override=tgt, offline_mode=True,
                log_text="crashdump MCA bank 20 status 0x90"))
        plan = result["autonomous_capability_plan"]
        self.assertIn("PARSE_CRASHDUMP", plan["detected_intents"])

    def test_disabled_skill_skipped(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = False
        result = _run()
        plan = result["autonomous_capability_plan"]
        reasons = {s["reason"] for s in plan["skipped"]}
        self.assertTrue({"FLAG_DISABLED", "UNAVAILABLE"} & reasons)

    def test_guidance_excluded_from_rca_evidence(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE = True
        result = _run()
        plan = result["autonomous_capability_plan"]
        for rec in plan["merged_evidence"]:
            self.assertIn(rec["evidence_class"], sa.RCA_ELIGIBLE_CLASSES)

    def test_capability_failure_isolated(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        orig = ir._dispatch
        try:
            ir._dispatch = lambda a, c: (_ for _ in ()).throw(RuntimeError("boom"))
            result = _run()
        finally:
            ir._dispatch = orig
        self.assertIsInstance(result, dict)
        plan = result.get("autonomous_capability_plan", {})
        # Overall analysis still produced a result; routing captured the failure.
        self.assertNotEqual(plan.get("completion"), "SUCCESS")

    def test_router_on_does_not_fabricate_owner_or_confirmed(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        result = _run()
        # The router's merged evidence never carries an owner or numeric confidence.
        plan = result["autonomous_capability_plan"]
        for rec in plan["merged_evidence"]:
            self.assertNotIn("owner", rec)
            self.assertNotIn("confidence_value", rec)


if __name__ == "__main__":
    unittest.main()
