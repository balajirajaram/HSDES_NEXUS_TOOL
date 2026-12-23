"""Phase 1 contract tests for user-facing resumable bulk learning."""
import asyncio
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from app import bulk_learning as bl
from app.bulk_learning_jobs import parse_bulk_input, resolve_bulk_preview, BulkLearningJobManager


class TestBulkInputParsing(unittest.TestCase):
    def test_plain_list_deduplicates_and_reports_invalid(self):
        out = parse_bulk_input("list", "16031734105, 14026093607\n16031734105\nbad-id")
        self.assertEqual(out["ids"], ["16031734105", "14026093607"])
        self.assertEqual(out["duplicates"], 1)
        self.assertEqual(out["invalid_ids"], ["bad-id"])

    def test_csv_uses_hsdes_export_parser_and_reports_invalid(self):
        content = "id,title\n16031734105,one\nbad-id,bad\n16031734105,duplicate\n"
        out = parse_bulk_input("csv", content)
        self.assertEqual(out["ids"], ["16031734105"])
        self.assertEqual(out["duplicates"], 1)
        self.assertEqual(len(out["invalid_ids"]), 1)

    def test_saved_query_url_extracts_id(self):
        out = parse_bulk_input("saved_query", "https://hsdes.intel.com/appstore/article?queryId=123456")
        self.assertEqual(out["query_id"], "123456")

    def test_eql_is_read_only_select_only(self):
        good = parse_bulk_input("eql", "SELECT id, title WHERE tenant='server_platf' AND subject='bug'")
        self.assertEqual(good["eql"].split()[0].upper(), "SELECT")
        for query in ("DELETE FROM article", "SELECT id; DELETE article", "POST /article"):
            with self.assertRaises(ValueError):
                parse_bulk_input("eql", query)


class TestBulkPreviewResolution(unittest.IsolatedAsyncioTestCase):
    async def test_saved_query_url_resolves_and_deduplicates(self):
        class Client:
            async def get_query_results(self, query_id, limit):
                self.query = (query_id, limit)
                return ["16031734105", "16031734105", "14026093607"]

        with tempfile.TemporaryDirectory() as directory:
            preview = await resolve_bulk_preview(
                "saved_query", "https://hsdes.intel.com/appstore?queryId=123456",
                client=Client(), manager=BulkLearningJobManager(directory), limit=50)
        self.assertEqual(preview["ids"], ["16031734105", "14026093607"])
        self.assertEqual(preview["duplicates"], 1)
        self.assertEqual(preview["cases_requiring_analysis"], 2)

    async def test_eql_uses_read_only_client_helper(self):
        class Client:
            async def get_eql_results(self, eql, limit):
                self.eql = eql
                return ["14026093607"]

        eql = "SELECT id WHERE tenant='server_platf' AND subject='bug'"
        with tempfile.TemporaryDirectory() as directory:
            preview = await resolve_bulk_preview(
                "eql", eql, client=Client(), manager=BulkLearningJobManager(directory), limit=20)
        self.assertEqual(preview["ids"], ["14026093607"])
        self.assertEqual(preview["cases_discovered"], 1)

    async def test_throttled_saved_query_is_not_previewed_as_zero_cases(self):
        class Client:
            last_retrieval_state = "RATE_LIMITED"

            async def get_query_results(self, _query_id, _limit):
                return []

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "RATE_LIMITED"):
                await resolve_bulk_preview("saved_query", "123456", client=Client(),
                    manager=BulkLearningJobManager(directory), limit=20)

    async def test_completed_unchanged_and_changed_cases(self):
        class Client:
            async def get_article(self, hsd_id):
                return {"id": hsd_id, "title": "changed", "full_text": "new evidence"}

        with tempfile.TemporaryDirectory() as directory:
            manager = BulkLearningJobManager(directory)
            prior = {"id": "16031734105", "title": "old", "full_text": "old evidence"}
            digest = __import__("app.bulk_learning_jobs", fromlist=["_target_hash"])._target_hash(prior)
            Path(directory, "old-job").mkdir()
            Path(directory, "old-job", "checkpoint.csv").write_text(
                "hsd_id,status,content_hash\n16031734105,DONE," + digest + "\n", encoding="utf-8")
            preview = await resolve_bulk_preview(
                "list", "16031734105 14026093607", client=Client(), manager=manager, limit=20)
        self.assertEqual(preview["already_completed"], [])
        self.assertEqual(preview["changed_since_completion"], ["16031734105"])
        self.assertEqual(preview["cases_requiring_analysis"], 2)


class TestKnowledgeNamespaces(unittest.TestCase):
    def test_exact_required_classes_have_distinct_files(self):
        expected = {
            "AUTO_VERIFIED_MACHINE_PATTERN", "AUTO_VERIFIED_CONFIGURATION_PATTERN",
            "STRONGLY_SUPPORTED_GUIDANCE", "HISTORICAL_GUIDANCE_ONLY", "CONFLICT_RECORD",
            "RCA_BLOCKED_LEARNING", "DOMAIN_KNOWLEDGE", "INCOMPLETE_RETRIEVAL",
        }
        self.assertEqual(set(bl.KNOWLEDGE_CLASSES), expected)
        self.assertEqual(len(set(bl._NAMESPACE_FILE.values())), len(expected))

    def test_search_hit_alone_not_verified(self):
        result = {"target": {"title": "service description mentions error"},
                  "autonomous_capability_plan": {"merged_evidence": [{
                      "raw_signature": "error mentioned", "evidence_class": "DERIVED_FROM_MACHINE_EVIDENCE"}]}}
        reconstructed = bl.reconstruct_evidence(result)
        comparison = bl.compare_historical(result, reconstructed)
        klass = bl.qualify(result, reconstructed, comparison, True)
        self.assertNotEqual(klass, "AUTO_VERIFIED_MACHINE_PATTERN")

    def test_pass1_snapshot_excludes_owner_and_historical_claim(self):
        from app.bulk_learning_jobs import _freeze_pass1
        result = {"target": {"id": "16031734105", "owner": "assigned-team",
                             "root_cause": "old claim", "full_text": "current evidence"},
                  "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}
        with tempfile.TemporaryDirectory() as directory:
            frozen = _freeze_pass1("16031734105", result, Path(directory))
        frozen_json = json.dumps(frozen)
        self.assertNotIn("assigned-team", frozen_json)
        self.assertNotIn("old claim", frozen_json)


class TestJobLifecycle(unittest.IsolatedAsyncioTestCase):
    async def test_job_status_counts_completed_preview_and_checkpoint_state(self):
        with tempfile.TemporaryDirectory() as directory:
            async def analyze_case(hsd_id, **_kwargs):
                return {"target": {"title": "fixture", "full_text": hsd_id},
                        "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}

            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            job = await manager.create_job({"source_type": "list", "ids": ["14026093607"],
                                            "cases_discovered": 2,
                                            "already_completed": ["16031734105"]})
            self.assertEqual(job["counts"]["total"], 2)
            self.assertEqual(job["counts"]["skipped"], 1)
            self.assertEqual(job["counts"]["pending"], 1)
            self.assertEqual(job["checkpoint_status"], "CREATED")
            await manager.start(job["job_id"])
            await manager.wait(job["job_id"])
            final = await manager.status(job["job_id"])
            self.assertEqual(final["checkpoint_status"], "SAVED")

    async def test_checkpoint_running_before_analysis_starts(self):
        with tempfile.TemporaryDirectory() as directory:
            observed = []

            async def analyze_case(hsd_id, **_kwargs):
                path = next(Path(directory).glob("*/checkpoint.csv"))
                with path.open(newline="", encoding="utf-8") as handle:
                    rows = list(csv.DictReader(handle))
                observed.append((rows[-1]["hsd_id"], rows[-1]["status"]))
                return {"target": {"title": "fixture", "full_text": hsd_id},
                        "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}

            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            job = await manager.create_job({"source_type": "list", "ids": ["16031734105"]})
            await manager.start(job["job_id"])
            await manager.wait(job["job_id"])
            self.assertEqual(observed, [("16031734105", "RUNNING")])

    async def test_transient_throttle_checkpoints_then_pauses_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []

            async def analyze_case(hsd_id, **_kwargs):
                calls.append(hsd_id)
                return {"target": {"id": hsd_id, "retrieval_state": "THROTTLED",
                                   "error": "backend throttled"},
                        "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}

            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            ids = [str(14026093600 + index) for index in range(8)]
            job = await manager.create_job({"source_type": "list", "ids": ids})
            await manager.start(job["job_id"])
            await manager.wait(job["job_id"])
            status = await manager.status(job["job_id"])
            checkpoint = Path(directory, job["job_id"], "checkpoint.csv")
            with checkpoint.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(status["status"], "BATCH_PAUSED_BACKEND_THROTTLING",
                             msg=f"status={status!r}; calls={calls!r}; rows={rows!r}")
            self.assertEqual(len(calls), 5)
            self.assertEqual(len(rows), 5)
            self.assertTrue(all(row["retrieval_state"] == "THROTTLED" for row in rows))

    async def test_process_timeout_is_checkpointed_as_partial(self):
        with tempfile.TemporaryDirectory() as directory:
            async def analyze_case(hsd_id, **_kwargs):
                return {"target": {"id": hsd_id, "title": "fixture"},
                        "analysis_partial": True,
                        "process_isolation": {"status": "PROCESS_TIMEOUT", "stage": "log_decode"},
                        "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}

            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            job = await manager.create_job({"source_type": "list", "ids": ["16031734105"]})
            await manager.start(job["job_id"])
            await manager.wait(job["job_id"])
            checkpoint = Path(directory, job["job_id"], "checkpoint.csv")
            with checkpoint.open(newline="", encoding="utf-8") as handle:
                row = next(csv.DictReader(handle))
            status = await manager.status(job["job_id"])
            self.assertEqual(row["status"], "PARTIAL")
            self.assertEqual(row["knowledge_class"], bl.INCOMPLETE_RETRIEVAL)
            self.assertEqual(status["counts"]["partial"], 1)

    async def test_resume_reanalyzes_changed_checkpoint_content(self):
        with tempfile.TemporaryDirectory() as directory:
            current = {"title": "revision one", "full_text": "first"}
            calls = []

            async def inspect(_hsd_id, _client):
                return dict(current)

            async def analyze_case(hsd_id, **kwargs):
                calls.append((hsd_id, kwargs.get("preloaded_target", {}).get("title")))
                return {"target": dict(current), "log_findings": {},
                        "autonomous_capability_plan": {"merged_evidence": []}}

            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            job = await manager.create_job({"source_type": "list", "ids": ["16031734105"]})
            await manager.start(job["job_id"], inspect_case=inspect)
            await manager.wait(job["job_id"])
            current.update({"title": "revision two", "full_text": "new evidence"})
            await manager.resume(job["job_id"], inspect_case=inspect)
            await manager.wait(job["job_id"])
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[-1][1], "revision two")

    async def test_pause_resume_stop_preserve_checkpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            gate = asyncio.Event()
            started = asyncio.Event()

            async def analyze_case(hsd_id, **kwargs):
                started.set()
                await gate.wait()
                return {"target": {"title": "fixture", "full_text": hsd_id},
                        "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}

            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            job = await manager.create_job({"source": "list", "ids": [
                "16031734105", "14026093607"]})
            await manager.start(job["job_id"])
            await started.wait()
            await manager.pause(job["job_id"])
            gate.set()
            await manager.wait(job["job_id"])
            state = await manager.status(job["job_id"])
            self.assertIn(state["status"], {"PAUSED", "BATCH_PAUSED_BACKEND_THROTTLING"})
            checkpoint = Path(directory) / job["job_id"] / "checkpoint.csv"
            self.assertTrue(checkpoint.exists())
            await manager.resume(job["job_id"])
            await manager.stop(job["job_id"])
            await manager.wait(job["job_id"])
            final = await manager.status(job["job_id"])
            self.assertGreaterEqual(final["counts"]["completed"] + final["counts"]["skipped"], 1)

    async def test_status_counts_and_autonomous_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            async def analyze_case(hsd_id, **kwargs):
                return {"target": {"title": "MCA"}, "log_findings": {},
                        "autonomous_capability_plan": {"detected_intents": ["DECODE_MCA"],
                                                       "selected": [{"adapter": "native_mca"}],
                                                       "merged_evidence": []}}
            manager = BulkLearningJobManager(directory, analyze_case=analyze_case)
            job = await manager.create_job({"source": "list", "ids": ["16031734105"]})
            await manager.start(job["job_id"])
            await manager.wait(job["job_id"])
            status = await manager.status(job["job_id"])
            self.assertEqual(status["counts"]["completed"], 1)
            self.assertIn("native_mca", status["capabilities_selected"])


if __name__ == "__main__":
    unittest.main()
