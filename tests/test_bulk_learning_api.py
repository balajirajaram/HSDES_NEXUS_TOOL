"""HTTP integration tests for the user-facing bulk learning API."""
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main
from app.bulk_learning_jobs import BulkLearningJobManager
from app.config import config


class _ReadClient:
    enabled = True

    async def get_query_results(self, query_id, limit):
        return ["16031734105", "16031734105"]

    async def get_eql_results(self, eql, limit):
        return ["14026093607"]

    async def get_article(self, hsd_id):
        return {"id": hsd_id, "title": "fixture", "full_text": "fixture evidence"}


class TestBulkLearningApi(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_manager = main._BULK_MANAGER
        self.old_flag = config.NEXUS_ENABLE_BULK_LEARNING
        self.old_previews = dict(main._BULK_PREVIEWS)
        main._BULK_MANAGER = BulkLearningJobManager(self.temp.name)
        main._BULK_PREVIEWS.clear()
        self.client = TestClient(main.app)
        self.client_context = patch.object(main, "_bulk_client", return_value=_ReadClient())
        self.owner_context = patch.object(main, "_bulk_owner", return_value="audit-user")
        self.client_context.start()
        self.owner_context.start()

    def tearDown(self):
        self.client_context.stop()
        self.owner_context.stop()
        self.client.close()
        main._BULK_MANAGER = self.old_manager
        main._BULK_PREVIEWS.clear()
        main._BULK_PREVIEWS.update(self.old_previews)
        config.NEXUS_ENABLE_BULK_LEARNING = self.old_flag
        self.temp.cleanup()

    def test_preview_list_and_saved_query_inputs(self):
        plain = self.client.post("/api/bulk-learning/preview", json={
            "source_type": "list", "content": "16031734105 bad-id 16031734105", "limit": 20})
        self.assertEqual(plain.status_code, 200)
        body = plain.json()
        self.assertEqual(body["duplicates"], 1)
        self.assertEqual(body["invalid_ids"], ["bad-id"])
        self.assertEqual(body["cases_requiring_analysis"], 1)
        query = self.client.post("/api/bulk-learning/preview", json={
            "source_type": "saved_query",
            "content": "https://hsdes.intel.com/appstore?queryId=123456", "limit": 20})
        self.assertEqual(query.status_code, 200)
        self.assertEqual(query.json()["cases_discovered"], 1)

    def test_preview_eql_input(self):
        response = self.client.post("/api/bulk-learning/preview", json={
            "source_type": "eql", "content": "SELECT id WHERE subject='bug'", "limit": 20})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ids"], ["14026093607"])

    def test_preview_csv_counts_duplicates_and_invalid_rows(self):
        response = self.client.post("/api/bulk-learning/preview", json={
            "source_type": "csv",
            "content": "id,title\n16031734105,first\nbad-id,invalid\n16031734105,duplicate\n",
            "limit": 20})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["ids"], ["16031734105"])
        self.assertEqual(data["duplicates"], 1)
        self.assertTrue(data["invalid_ids"])

    def test_invalid_eql_rejected(self):
        response = self.client.post("/api/bulk-learning/preview", json={
            "source_type": "eql", "content": "SELECT id; DELETE article", "limit": 20})
        self.assertEqual(response.status_code, 400)

    def test_create_disabled_when_flag_off(self):
        config.NEXUS_ENABLE_BULK_LEARNING = False
        preview = self.client.post("/api/bulk-learning/preview", json={
            "source_type": "list", "content": "16031734105", "limit": 20}).json()
        response = self.client.post("/api/bulk-learning/jobs", json={"preview_id": preview["preview_id"]})
        self.assertEqual(response.status_code, 409)

    def test_health_exposes_read_only_and_feature_flags(self):
        config.NEXUS_ENABLE_BULK_LEARNING = False
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["hsdes_write_enabled"])
        self.assertFalse(data["posting_enabled"])
        self.assertFalse(data["ssh_collection_enabled"])
        self.assertFalse(data["bulk_learning_enabled"])
        self.assertIn("process_isolation_enabled", data)

    def test_bulk_analyzer_callback_disables_operational_kb_persistence(self):
        retrieval_client = _ReadClient()
        inspect_case, analyze_case = main._bulk_callbacks(retrieval_client)
        with patch.object(main, "analyze", new_callable=unittest.mock.AsyncMock,
                          return_value={"target": {"title": "fixture"}}) as analyzer_mock:
            result = __import__("asyncio").run(analyze_case(
                "16031734105", client=retrieval_client,
                preloaded_target={"id": "16031734105", "title": "fixture"},
                persist_knowledge=False))
        self.assertIn("target", result)
        self.assertFalse(analyzer_mock.call_args.kwargs["persist_knowledge"])
        self.assertIs(analyzer_mock.call_args.kwargs["client_override"], retrieval_client)
        self.assertEqual(inspect_case.__name__, "inspect_case")

    def test_job_status_and_pause_stop_are_owner_scoped(self):
        config.NEXUS_ENABLE_BULK_LEARNING = True
        async def analyze_case(hsd_id, **_kwargs):
            return {"target": {"title": "fixture", "full_text": hsd_id},
                    "log_findings": {}, "autonomous_capability_plan": {"merged_evidence": []}}
        async def inspect_case(hsd_id, _client):
            return {"id": hsd_id, "title": "fixture", "full_text": hsd_id}
        with patch.object(main, "_bulk_callbacks", return_value=(inspect_case, analyze_case)):
            preview = self.client.post("/api/bulk-learning/preview", json={
                "source_type": "list", "content": "16031734105", "limit": 20}).json()
            created = self.client.post("/api/bulk-learning/jobs", json={
                "preview_id": preview["preview_id"]})
            self.assertEqual(created.status_code, 200)
            job_id = created.json()["job_id"]
            status = self.client.get(f"/api/bulk-learning/jobs/{job_id}")
            self.assertEqual(status.status_code, 200)
            paused = self.client.post(f"/api/bulk-learning/jobs/{job_id}/pause", json={})
            self.assertEqual(paused.status_code, 200)
            stopped = self.client.post(f"/api/bulk-learning/jobs/{job_id}/stop", json={})
            self.assertEqual(stopped.status_code, 200)
            with patch.object(main, "_bulk_owner", return_value="other-user"):
                hidden = self.client.get(f"/api/bulk-learning/jobs/{job_id}")
                self.assertEqual(hidden.status_code, 404)


if __name__ == "__main__":
    unittest.main()
