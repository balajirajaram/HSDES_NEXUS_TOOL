"""Superclass finalization: capability registry + autonomous router tests."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import capability_registry as cr
from app import intent_router as ir
from app import skill_adapters as sa
from app.config import Config


class TestCapabilityRegistry(unittest.TestCase):
    def test_registry_builds_without_side_effects(self):
        caps = cr.build_registry()
        self.assertTrue(len(caps) >= 10)
        ids = {c.capability_id for c in caps}
        self.assertIn("cap.targeted_log_search", ids)
        self.assertIn("cap.mca_specialist", ids)

    def test_no_capability_has_write_or_ssh(self):
        for c in cr.build_registry():
            self.assertFalse(c.write_capability, c.capability_id)
            self.assertFalse(c.ssh_capability, c.capability_id)

    def test_every_capability_has_flag_and_evidence_class(self):
        for c in cr.build_registry():
            self.assertTrue(c.feature_flag or c.capability_id)
            self.assertTrue(c.evidence_class)

    def test_export_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "reg.json")
            payload = cr.export_registry_json(p)
            self.assertTrue(os.path.exists(p))
            data = json.loads(Path(p).read_text(encoding="utf-8"))
            self.assertEqual(data["counts"]["total"], payload["counts"]["total"])
            self.assertIn("master_enabled", data)


class TestIntentDetection(unittest.TestCase):
    def test_mca_text_detects_decode_mca(self):
        intents = ir.detect_intents(None, None, "Machine Check MCA bank 20 MCACOD 0x90")
        self.assertIn("DECODE_MCA", intents)

    def test_upi_text_detects_coherency(self):
        intents = ir.detect_intents(None, None, "UPI TOR timeout multi-socket coherency")
        self.assertIn("ANALYZE_UPI_COHERENCY", intents)

    def test_domain_debug_evidence_requests_handbook_context(self):
        intents = ir.detect_intents(None, None, "UPI coherency failure; need specification and next debug evidence")
        self.assertIn("FIND_SPEC_CONTEXT", intents)
        self.assertIn("RECOMMEND_NEXT_COLLECTION", intents)

    def test_domain_intent_autonomously_adds_guidance_fallback(self):
        intents = ir.detect_intents(None, None, "UPI link coherency timeout")
        self.assertIn("ANALYZE_UPI_COHERENCY", intents)
        self.assertIn("FIND_SPEC_CONTEXT", intents)

    def test_crash_artifact_detects_parse(self):
        intents = ir.detect_intents(None, ["node0_crashdump.tar.gz"], "boot log")
        self.assertIn("PARSE_CRASHDUMP", intents)

    def test_not_routed_by_title_only(self):
        # Empty evidence text -> no MCA intent even if artifact name says so.
        intents = ir.detect_intents({"title": "MCA failure"}, None, "")
        self.assertNotIn("DECODE_MCA", intents)

    def test_large_log_intent_requires_large_retrieved_text(self):
        small = ir.detect_intents(None, None, "UPI timeout on socket 1")
        large = ir.detect_intents(None, None, ("boot telemetry\n" * 1200) + "UPI timeout")
        self.assertNotIn("SEARCH_LARGE_LOG", small)
        self.assertIn("SEARCH_LARGE_LOG", large)

    def test_first_failure_intent_for_kernel_failure_signatures(self):
        for text in ("Kernel panic - not syncing", "soft lockup CPU#2", "watchdog hard LOCKUP"):
            self.assertIn("FIND_FIRST_FAILURE", ir.detect_intents(None, None, text))

    def test_memory_training_and_contradiction_intents(self):
        memory = ir.detect_intents(None, None, "MRC memory training failed on DIMM channel")
        conflict = ir.detect_intents(None, None, "ticket says corrected MCA but raw log says uncorrected; contradiction")
        self.assertIn("ANALYZE_MEMORY_TRAINING", memory)
        self.assertIn("CHECK_CONTRADICTIONS", conflict)


class TestRouterSafety(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(Config, k) for k in dir(Config) if k.startswith("NEXUS_ENABLE")}

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(Config, k, v)

    def test_master_off_disables_all_routing(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = False
        res = ir.route_and_execute(None, None, "MCA bank 20 MCACOD 0x90")
        self.assertEqual(res.completion, "ROUTING_DISABLED")
        self.assertEqual(res.results, [])
        self.assertTrue(all(s["reason"] == "MASTER_ROUTING_DISABLED" for s in res.plan.skipped))

    def test_master_on_single_flag_executes_only_enabled(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        res = ir.route_and_execute(None, None, ("MCA bank 20 status 0x90\n" * 1200))
        adapters_run = {r["skill_name"] for r in res.results}
        self.assertIn("targeted_log_search", adapters_run)
        # crash parser flag is off -> must not have run
        self.assertNotIn("external_crash_parser", adapters_run)

    def test_unavailable_capability_skipped_not_crashed(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_BIOS_POST_DECODER = True  # available=False in registry
        res = ir.route_and_execute(None, None, "POST code 0x3A MRC boot stage")
        reasons = {s["reason"] for s in res.plan.skipped}
        self.assertIn("UNAVAILABLE", reasons)

    def test_guidance_not_merged_into_rca_evidence(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE = True
        res = ir.route_and_execute(None, None, "UPI coherency guidance please")
        for rec in res.merged_evidence:
            self.assertIn(rec["evidence_class"], sa.RCA_ELIGIBLE_CLASSES)

    def test_handbook_receives_case_context_without_manual_skill_name(self):
        saved_master = Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING
        saved_handbook = Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE
        try:
            Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
            Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE = True
            with patch("app.bugscout_bridge.handbook_search", return_value=[{"text": "UPI spec excerpt"}]) as search:
                result = ir.route_and_execute({}, [], "UPI coherency issue; need specification context")
            search.assert_called_once()
            self.assertIn("UPI", search.call_args.args[0])
            self.assertNotIn("DOMAIN_GUIDANCE", [item["evidence_class"] for item in result.merged_evidence])
        finally:
            Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = saved_master
            Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE = saved_handbook

    def test_failure_isolation_does_not_crash(self):
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        orig = ir._dispatch
        try:
            ir._dispatch = lambda a, c: (_ for _ in ()).throw(RuntimeError("boom"))
            res = ir.route_and_execute(None, None, "some log\n" * 1200)
            self.assertNotEqual(res.completion, "SUCCESS")
            self.assertTrue(any("RuntimeError" in w for w in res.warnings))
        finally:
            ir._dispatch = orig

    def test_worker_timeout_keeps_other_capability_evidence(self):
        from app import process_worker as pw
        saved = {name: getattr(Config, name) for name in (
            "NEXUS_ENABLE_AUTONOMOUS_ROUTING", "NEXUS_ENABLE_PROCESS_ISOLATION",
            "NEXUS_ENABLE_EXTERNAL_CRASH_PARSER", "NEXUS_ENABLE_TARGETED_LOG_SEARCH")}
        try:
            Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
            Config.NEXUS_ENABLE_PROCESS_ISOLATION = True
            Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER = True
            Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
            large_text = ("crashdump MCA bank 6 status\n" * 1200)
            successful = sa.targeted_log_search("MCA", large_text, enabled=True).to_dict()
            with patch.object(ir.process_worker, "run_bounded", side_effect=[
                    pw.WorkerResult(pw.PROCESS_TIMEOUT, None, "timed out", 10, "crash_parser"),
                    pw.WorkerResult(pw.SUCCESS, successful, "", 5, "log_search")]):
                result = ir.route_and_execute({}, ["node_crashdump.txt"], large_text)
            states = [item.get("execution_status") for item in result.results]
            self.assertIn("TIMEOUT", states)
            self.assertTrue(any(record.get("raw_signature") for record in result.merged_evidence))
        finally:
            for name, value in saved.items():
                setattr(Config, name, value)


class TestSpecialistAdapters(unittest.TestCase):
    def test_mca_specialist_executes_native_decoder(self):
        r = sa.mca_specialist("MC6_STATUS = 0xBA00000000000402", enabled=True)
        self.assertEqual(r.execution_status, sa.SUCCESS)
        self.assertTrue(r.evidence_records)
        self.assertEqual(r.evidence_records[0]["bank"], 6)
        self.assertEqual(r.evidence_records[0]["mcacod"], "0x0402")
        self.assertIn("source_line", r.evidence_records[0])


class TestSelectionReasons(unittest.TestCase):
    def test_selected_capability_has_intent_reason(self):
        saved_master = Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING
        saved_search = Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH
        try:
            Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
            Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
            result = ir.route_and_execute(None, None, ("MCA bank 6 MCACOD 0x402\n" * 1200))
            selected = next(item for item in result.plan.selected if item["adapter"] == "targeted_log_search")
            self.assertIn("selection_reason", selected)
            self.assertIn("SEARCH_LARGE_LOG", selected["selection_reason"])
        finally:
            Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = saved_master
            Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = saved_search

    def test_pythonsv_requires_runtime_auth(self):
        saved = Config.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED
        try:
            Config.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED = False
            r = sa.pythonsv_readonly("regs", enabled=True)
            self.assertEqual(r.execution_status, sa.UNSAFE_DISABLED)
        finally:
            Config.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED = saved

    def test_external_specialists_access_unavailable(self):
        for fn in (sa.acpi_specialist, sa.axon_specialist, sa.cpld_specialist,
                   sa.security_specialist, sa.manageability_specialist):
            r = fn("text", enabled=True)
            self.assertEqual(r.execution_status, sa.ACCESS_UNAVAILABLE)

    def test_specialists_default_off(self):
        for fn in (sa.mca_specialist, sa.acpi_specialist, sa.axon_specialist,
                   sa.cpld_specialist, sa.security_specialist,
                   sa.manageability_specialist, sa.pythonsv_readonly):
            self.assertEqual(fn("x", enabled=False).execution_status, sa.NOT_CONFIGURED)


if __name__ == "__main__":
    unittest.main()
