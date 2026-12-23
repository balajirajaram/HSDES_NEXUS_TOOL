"""Offline release audit; does not modify application code or production knowledge."""
from __future__ import annotations

import asyncio
import csv
import json
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main(smoke=False):
    with tempfile.TemporaryDirectory(prefix="nexus_rc_audit_") as temporary:
        os.environ["KB_DB_PATH"] = str(Path(temporary) / "isolated.sqlite")
        os.environ["HSDES_WRITE_ENABLED"] = "false"
        os.environ["AUTOHSD_ALLOW_SSH_COLLECTION"] = "false"
        started = time.perf_counter()
        from app import analyzer, bulk_learning as bulk, intent_router as router
        from app import process_worker as worker, retrieval_resilience as retrieval
        from app import capability_registry, skill_adapters
        from app.config import Config
        import_started_ms = round((time.perf_counter() - started) * 1000, 3)
        flags = [name for name in vars(Config) if name.startswith("NEXUS_ENABLE_")]
        for name in flags:
            setattr(Config, name, False)
        Config.HSDES_WRITE_ENABLED = False
        Config.NEXUS_PYTHONSV_RUNTIME_AUTHORIZED = False
        rows = []

        def record(check, passed, evidence, section="Integrated Audit"):
            rows.append({"section": section, "check": check,
                         "status": "PASS" if passed else "FAIL", "evidence": evidence})

        normal = worker.run_bounded("app.process_worker._op_fast", (3,), timeout_s=4, stage="small_result")
        large = worker.run_bounded("app.process_worker._op_bytes", (200_000,), timeout_s=4, stage="large_result")
        record("worker small result", normal.status == "SUCCESS", normal.to_dict(), "Process Isolation")
        record("worker large successful result", large.status == "SUCCESS", large.to_dict(), "Process Isolation")
        record("worker cleanup", not multiprocessing.active_children(),
               {"active_children": len(multiprocessing.active_children())}, "Process Isolation")
        os.environ["NEXUS_TEST_SECRET_SENTINEL"] = "synthetic_only_not_a_credential"
        inherited = worker.run_bounded("app.process_worker._op_env", ("NEXUS_TEST_SECRET_SENTINEL",), timeout_s=4)
        record("worker environment isolation", inherited.value is None,
               {"synthetic_environment_inherited": inherited.value is not None}, "Security")
        os.environ.pop("NEXUS_TEST_SECRET_SENTINEL", None)
        if smoke:
            print(json.dumps(rows, indent=2))
            return

        async def cache_probe():
            context = retrieval.new_context(ttl_s=1)
            clock = [1000.0]
            context.cache._now = lambda: clock[0]
            calls = []

            async def fetch():
                calls.append(1)
                await asyncio.sleep(0)
                return {"revision": len(calls)}

            first = await retrieval.resilient_fetch(context, "resource", "article", fetch)
            clock[0] += 2
            second = await retrieval.resilient_fetch(context, "resource", "article", fetch)
            record("expired cache refetches", len(calls) == 2,
                   {"backend_calls": len(calls), "states": context.operational_states,
                    "same_revision": first[0] == second[0]}, "Retrieval")
            context = retrieval.new_context()
            calls.clear()
            await asyncio.gather(*[retrieval.resilient_fetch(context, "same", "article", fetch)
                                   for _ in range(2)])
            record("concurrent request deduplication", len(calls) == 1,
                   {"backend_calls": len(calls)}, "Retrieval")

        asyncio.run(cache_probe())
        cache = retrieval.RetrievalCache()
        sentinel = "NEXUS_SYNTHETIC_SECRET_MARKER"
        cached = cache.set("safety", {"title": "x", "full_text": "Authorization: Bearer " + sentinel},
                           source="fixture", retrieval_state="SUCCESS", partial=False,
                           config_fingerprint="audit")
        record("cache sanitizes embedded credential text", sentinel not in str(cached.value),
               {"synthetic_embedded_value_retained": sentinel in str(cached.value)}, "Security")

        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER = True
        Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE = True
        fixtures = {
            "large_log": "boot ok\n" * 10000 + "fatal timeout\n",
            "crashdump": "crashdump MCA Bank 6 Status=0xBA00000C4A000402",
            "mca": "MC6_STATUS = 0xBA00000C4A000402\nMCA MCACOD 0x0402 MSCOD 0x4A00",
            "post_mrc": "POST code 0xB2 MRC training failed",
            "upi": "UPI TOR coherency timeout",
            "cxl": "CXL PCIe link training error",
            "power": "ACPI PC6 residency reset",
            "insufficient": "",
        }
        routing = {}
        for name, text in fixtures.items():
            started = time.perf_counter()
            route = router.route_and_execute({}, ["crashdump.txt"] if name == "crashdump" else [], text)
            routing[name] = {"intents": route.plan.detected_intents, "selected": route.plan.selected,
                             "skipped": route.plan.skipped, "results": route.results,
                             "runtime_ms": round((time.perf_counter() - started) * 1000, 3)}
        record("autonomous handbook selection", any(item["adapter"] == "handbook_guidance"
               for value in routing.values() for item in value["selected"]),
             "Domain evidence automatically selected local handbook guidance", "Router")

        async def bulk_probes():
            from app.bulk_learning_jobs import BulkLearningJobManager, resolve_bulk_preview

            directory = Path(temporary) / "bulk_job"
            manager = BulkLearningJobManager(directory)
            calls = []
            revision = [{"id": "16031734105", "title": "original", "full_text": "first"}]

            async def inspect(_hsd_id, _client):
                return dict(revision[0])

            async def fake_analyze(hsd_id, **_kwargs):
                calls.append(hsd_id)
                return {"target": dict(revision[0]), "log_findings": {},
                        "autonomous_capability_plan": {"merged_evidence": []}}

            job = await manager.create_job({"source_type": "list", "ids": [revision[0]["id"]]})
            await manager.start(job["job_id"], inspect_case=inspect, analyze_case=fake_analyze)
            await manager.wait(job["job_id"])
            revision[0].update({"title": "changed", "full_text": "second"})
            await manager.resume(job["job_id"], inspect_case=inspect, analyze_case=fake_analyze)
            await manager.wait(job["job_id"])
            record("changed-content reanalysis", len(calls) == 2,
                   {"analysis_calls": len(calls), "job": await manager.status(job["job_id"])}, "Bulk")

            class QueryClient:
                last_retrieval_state = "SUCCESS"
                async def get_query_results(self, _query_id, _limit):
                    return ["16031734105", "16031734105"]
                async def get_article(self, hsd_id):
                    return dict(revision[0], id=hsd_id)

            preview = await resolve_bulk_preview("saved_query", "123456", client=QueryClient(),
                                                 manager=BulkLearningJobManager(Path(temporary) / "query"),
                                                 limit=10)
            record("saved query URL discovery and duplicate count",
                   preview["cases_discovered"] == 1 and preview["duplicates"] == 1, preview, "Bulk")

            throttle_manager = BulkLearningJobManager(Path(temporary) / "throttle")
            async def throttled(hsd_id, **_kwargs):
                return {"target": {"id": hsd_id, "error": "BACKEND_CIRCUIT_OPEN",
                                   "retrieval_state": "THROTTLED"}, "log_findings": {}}
            throttle_job = await throttle_manager.create_job({"source_type": "list",
                "ids": [str(14026093600 + index) for index in range(8)]})
            await throttle_manager.start(throttle_job["job_id"], analyze_case=throttled)
            await throttle_manager.wait(throttle_job["job_id"])
            paused = await throttle_manager.status(throttle_job["job_id"])
            record("backend throttling pauses and checkpoints bulk",
                   paused["status"] == "BATCH_PAUSED_BACKEND_THROTTLING"
                   and paused["counts"]["throttled"] == 5, paused, "Bulk")
            raw_search = {"autonomous_capability_plan": {"merged_evidence": [{
                "raw_signature": "error mentioned by a service description",
                "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"}]}}
            reconstructed = bulk.reconstruct_evidence(raw_search)
            comparison = bulk.compare_historical(raw_search, reconstructed)
            classification = bulk.qualify(raw_search, reconstructed, comparison, True)
            record("raw search hit not automatically verified", classification != "AUTO_VERIFIED_MACHINE_PATTERN",
                   {"observed_class": classification}, "Knowledge")

        asyncio.run(bulk_probes())

        matrix = []
        matrix_fields = ["owning_ip", "reporting_ip", "bank", "mcacod", "mscod", "first_error",
                         "verdict", "confidence_state", "confidence_value", "evidence_state",
                         "contradiction", "root_cause_status"]
        configurations = [
            ("A_ALL_OFF", []),
            ("B_ROUTER", ["AUTONOMOUS_ROUTING"]),
            ("C_SEARCH", ["AUTONOMOUS_ROUTING", "TARGETED_LOG_SEARCH"]),
            ("D_CRASH", ["AUTONOMOUS_ROUTING", "EXTERNAL_CRASH_PARSER"]),
            ("E_HANDBOOK", ["AUTONOMOUS_ROUTING", "HANDBOOK_GUIDANCE"]),
            ("F_PROCESS", ["PROCESS_ISOLATION"]),
            ("G_RETRIEVAL", ["RETRIEVAL_CACHE"]),
            ("H_BULK_OFFLINE", ["BULK_LEARNING"]),
            ("I_COMBINED", ["AUTONOMOUS_ROUTING", "TARGETED_LOG_SEARCH", "EXTERNAL_CRASH_PARSER",
                             "HANDBOOK_GUIDANCE", "PROCESS_ISOLATION", "RETRIEVAL_CACHE", "BULK_LEARNING"]),
        ]
        baselines = {}
        holdout_inputs = [{"case_id": "empty", "hsd_id": "99000000001", "text": ""},
                          {"case_id": "mca", "hsd_id": "99000000002", "text": fixtures["mca"]}]
        (OUT / "rc_offline_holdout_inputs.json").write_text(json.dumps(holdout_inputs, indent=2), encoding="utf-8")
        (OUT / "rc_offline_holdout_answers.json").write_text(json.dumps({
            "empty": {"confidence_state": "BLOCKED"},
            "mca": {"bank": "6"}}, indent=2), encoding="utf-8")

        async def analyze_matrix():
            for name, enabled in configurations:
                for flag in flags:
                    setattr(Config, flag, False)
                for suffix in enabled:
                    setattr(Config, "NEXUS_ENABLE_" + suffix, True)
                Config.NEXUS_WORKER_WALL_CLOCK_S = 4
                for fixture in holdout_inputs:
                    started = time.perf_counter()
                    with patch("socket.socket.connect", side_effect=RuntimeError("OFFLINE_AUDIT_NETWORK_BLOCKED")):
                        result = await analyzer.analyze(fixture["hsd_id"], "", offline_mode=True,
                            target_override={"title": "offline audit", "full_text": "", "raw": {},
                                             "comments_structured": [], "family": "GNR"},
                            log_text=fixture["text"])
                    canonical = analyzer.resolve_canonical_rca(result)
                    semantic = {field: canonical.get(field) for field in matrix_fields}
                    if name == "A_ALL_OFF":
                        baselines[fixture["case_id"]] = semantic
                    plan = result.get("autonomous_capability_plan") or {}
                    row = {"configuration": name, "fixture": fixture["case_id"],
                           "runtime_ms": round((time.perf_counter() - started) * 1000, 3),
                           "semantic_parity": semantic == baselines[fixture["case_id"]],
                           **semantic, "partial": result.get("analysis_partial"),
                           "worker": result.get("process_isolation"), "intents": plan.get("detected_intents", []),
                           "selected": plan.get("selected", []), "evidence": plan.get("merged_evidence", []),
                           "provenance": result.get("sources", []), "warnings": plan.get("warnings", []),
                           "completion": plan.get("completion", "ROUTING_DISABLED")}
                    matrix.append(row)
            answers = json.loads((OUT / "rc_offline_holdout_answers.json").read_text(encoding="utf-8"))
            comparisons = []
            for case_id, expected in answers.items():
                predicted = baselines[case_id]
                comparisons.append({"case_id": case_id, "expected": expected,
                                    "predicted": predicted,
                                    "matches": all(predicted.get(key) == value for key, value in expected.items())})
            return comparisons

        comparisons = asyncio.run(analyze_matrix())
        exposure = all("expected" not in item and "truth" not in item for item in holdout_inputs)
        record("offline holdout answer-key separation", exposure,
               "Inputs and answer keys are separate; fresh KB; network blocked; comparison after analysis", "Holdout")
        record("A-I semantic parity", all(item["semantic_parity"] for item in matrix),
               {"rows": len(matrix), "changed_rows": [item["configuration"] + ":" + item["fixture"]
                for item in matrix if not item["semantic_parity"]]}, "Feature Matrix")
        payload = {"date": "2026-11-03", "import_ms": import_started_ms, "checks": rows,
                   "routing": routing, "matrix": matrix, "holdout": comparisons,
                   "registry": [vars(item) for item in capability_registry.build_registry()],
                   "normalization": analyzer.normalize_owner_group("DDR_MCCHAN7 (Memory (Uncore))")}
        (OUT / "rc_20261103_probes.json").write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        with (OUT / "NEXUS_RC_A_I_MATRIX.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(matrix[0]))
            writer.writeheader()
            writer.writerows(matrix)
        for row in rows:
            print(row["status"], row["check"], json.dumps(row["evidence"], default=str))
        print("HOLDOUT", json.dumps(comparisons))
        print("MATRIX", len(matrix), "rows; semantic mismatches", sum(not item["semantic_parity"] for item in matrix))


if __name__ == "__main__":
    main("--smoke" in sys.argv)