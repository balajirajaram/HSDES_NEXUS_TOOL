"""Bulk autonomous learning orchestrator — offline, mocked analyze_fn."""
import asyncio
import json
import os
import tempfile
import unittest

from app import bulk_learning as bl
from app import retrieval_resilience as rr
from app.config import Config


def _result(*, title="t", full_text="", owner="", error=False,
            merged=None, decoded_mca=None, partial=False, sources=None):
    tgt = {"title": title, "full_text": full_text, "owner": owner}
    if error:
        tgt["error"] = "VPN offline"
    return {
        "target": tgt,
        "autonomous_capability_plan": {"merged_evidence": merged or []},
        "log_findings": {"decoded": {"mca": decoded_mca}, "signatures": []},
        "analysis_partial": partial,
        "sources": sources or [],
        "mcp_sources": [],
    }


def _mk_analyze(mapping):
    async def analyze_fn(hid):
        return mapping[hid]
    return analyze_fn


class TestDiscovery(unittest.TestCase):
    def test_ids_list_csv_dedup(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.csv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("hsd_id\n100\n101\n")
            ids = bl.discover_hsds({"ids": ["100"], "list": "102,103", "csv": p})
        self.assertEqual(ids, ["100", "102", "103", "101"])


class TestQualification(unittest.TestCase):
    def test_incomplete_on_error(self):
        r = _result(error=True)
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, retrieval_ok=False), bl.INCOMPLETE)

    def test_incomplete_on_partial(self):
        r = _result(partial=True)
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.INCOMPLETE)

    def test_auto_verified_with_machine(self):
        r = _result(decoded_mca={"bank": 20, "status": "0xBA00000000000000", "mcacod": "0x0402"})
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.AUTO_VERIFIED_MACHINE_PATTERN)

    def test_conflict_when_history_disagrees(self):
        r = _result(decoded_mca={"bank": 20, "status": "0xBA00000000000000", "mcacod": "0x0402"},
                    title="memory parity failure", full_text="memory parity failure",
                    )
        r["target"]["historical_root_cause"] = "memory parity failure"
        r["log_findings"] = {"decoded": {"mca": {"bank": 6, "status": "0xBA00000000000000",
                                                    "mcacod": "0x0402"}}, "signatures": []}
        r["autonomous_capability_plan"] = {"merged_evidence": [{
                    "raw_signature": "upi timeout", "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"}]}
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.CONFLICT)

    def test_historical_claim_without_machine(self):
        r = _result()
        r["target"]["historical_root_cause"] = "documented firmware workaround"
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.HISTORICAL_GUIDANCE_ONLY)

    def test_assignee_alone_is_not_historical_claim(self):
        r = _result(owner="Punit")
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertFalse(cmp["historical_present"])
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.RCA_BLOCKED_LEARNING)

    def test_domain_knowledge_from_sources(self):
        r = _result(sources=[{"path": "spec.pdf"}])
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.DOMAIN_KNOWLEDGE)

    def test_guidance_requires_two_independent_sources_for_strong_class(self):
        r = _result()
        r["autonomous_capability_plan"]["results"] = [
            {"execution_status": "SUCCESS", "evidence_class": "DOMAIN_GUIDANCE",
             "skill_name": "handbook", "provenance": {"source": "handbook-a"},
             "derived_findings": {"guidance_passages": 1}},
            {"execution_status": "SUCCESS", "evidence_class": "SPECIFICATION_CONTEXT",
             "skill_name": "specs", "provenance": {"source": "spec-b"},
             "derived_findings": {"guidance_passages": 1}},
        ]
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.STRONGLY_SUPPORTED_GUIDANCE)

    def test_single_guidance_source_is_domain_knowledge_not_strong(self):
        r = _result()
        r["autonomous_capability_plan"]["results"] = [{
            "execution_status": "SUCCESS", "evidence_class": "DOMAIN_GUIDANCE",
            "skill_name": "handbook", "provenance": {"source": "handbook-a"}}]
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.DOMAIN_KNOWLEDGE)

    def test_rca_blocked_zero_evidence(self):
        r = _result()
        rec = bl.reconstruct_evidence(r)
        cmp = bl.compare_historical(r, rec)
        self.assertEqual(bl.qualify(r, rec, cmp, True), bl.RCA_BLOCKED)


class TestHistoricalSeparation(unittest.TestCase):
    def test_history_not_merged_into_evidence(self):
        r = _result(owner="Punit", merged=[{"raw_signature": "mca bank 20",
                                            "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"}])
        rec = bl.reconstruct_evidence(r)
        blob = json.dumps(rec["direct_evidence"])
        self.assertNotIn("Punit", blob)  # historical owner never enters evidence


class TestRunBulk(unittest.TestCase):
    def test_run_and_namespaced_stores(self):
        mapping = {
            "1": _result(decoded_mca={"bank": 20, "status": "0xBA00000000000000", "mcacod": "0x0402"}),
            "2": _result(owner="Punit"),
            "3": _result(error=True),
        }
        with tempfile.TemporaryDirectory() as d:
            out = asyncio.run(bl.run_bulk(
                {"ids": ["1", "2", "3"]}, analyze_fn=_mk_analyze(mapping),
                ledger_path=os.path.join(d, "led.csv"), store_dir=d))
            self.assertEqual(out["processed"], 3)
            self.assertEqual(out["class_counts"][bl.AUTO_VERIFIED_MACHINE_PATTERN], 1)
            self.assertEqual(out["class_counts"][bl.RCA_BLOCKED_LEARNING], 1)
            self.assertEqual(out["class_counts"][bl.INCOMPLETE_RETRIEVAL], 1)
            # Separate namespace files exist and are not merged.
            knowledge = os.path.join(d, "knowledge")
            self.assertTrue(os.path.exists(os.path.join(knowledge, "auto_verified_machine_pattern.jsonl")))
            self.assertTrue(os.path.exists(os.path.join(knowledge, "rca_blocked_learning.jsonl")))

    def test_resume_skips_completed(self):
        mapping = {"1": _result(owner="Punit"), "2": _result(owner="Core")}
        with tempfile.TemporaryDirectory() as d:
            led = os.path.join(d, "led.csv")
            asyncio.run(bl.run_bulk({"ids": ["1"]}, analyze_fn=_mk_analyze(mapping),
                                    ledger_path=led, store_dir=d))
            out = asyncio.run(bl.run_bulk({"ids": ["1", "2"]}, analyze_fn=_mk_analyze(mapping),
                                          ledger_path=led, store_dir=d))
            self.assertEqual(out["skipped_completed"], 1)
            self.assertEqual(out["processed"], 1)

    def test_circuit_open_pauses_batch(self):
        mapping = {str(i): _result(owner="Punit") for i in range(5)}
        cb = rr.CircuitBreaker(failure_threshold=1, cooldown_s=1000)
        cb.record_failure(rr.THROTTLED)  # force OPEN before processing
        with tempfile.TemporaryDirectory() as d:
            out = asyncio.run(bl.run_bulk(
                {"ids": list(mapping)}, analyze_fn=_mk_analyze(mapping),
                ledger_path=os.path.join(d, "led.csv"), store_dir=d, circuit=cb))
        self.assertEqual(out["status"], bl.BATCH_PAUSED_BACKEND_THROTTLING)
        self.assertEqual(out["processed"], 0)

    def test_disabled_without_analyze_fn(self):
        saved = Config.NEXUS_ENABLE_BULK_LEARNING
        try:
            Config.NEXUS_ENABLE_BULK_LEARNING = False
            out = asyncio.run(bl.run_bulk({"ids": ["1"]}))
            self.assertEqual(out["status"], "DISABLED")
        finally:
            Config.NEXUS_ENABLE_BULK_LEARNING = saved

    def test_no_human_validated_label(self):
        mapping = {"1": _result(decoded_mca={"bank": 20, "status": "0xBA00000000000000", "mcacod": "0x0402"})}
        with tempfile.TemporaryDirectory() as d:
            asyncio.run(bl.run_bulk({"ids": ["1"]}, analyze_fn=_mk_analyze(mapping),
                                    ledger_path=os.path.join(d, "led.csv"), store_dir=d))
            with open(os.path.join(d, "knowledge", "auto_verified_machine_pattern.jsonl"),
                      encoding="utf-8") as handle:
                blob = handle.read()
            self.assertIn("not human-validated", blob)
            self.assertNotIn("human_validated", blob.replace("not human-validated", ""))


if __name__ == "__main__":
    unittest.main()
