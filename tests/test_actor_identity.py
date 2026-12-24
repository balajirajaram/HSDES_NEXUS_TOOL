"""Actor identity for read-only operation: identified, bound to a run id, never a secret."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class _Req:
    hsd_id = "99000000002"
    symptoms = "synthetic"
    log_text = ""
    fetch_attachments = False
    fix_validation_test_failure = False
    original_issue_hsd_id = ""
    fix_hsd_id = ""


class TestActorIdentity(unittest.TestCase):
    def test_anonymous_actor_is_refused_even_under_kerberos(self):
        with patch.object(main, "_actor", return_value=""), \
             patch.object(main, "_kerberos", return_value=True), \
             patch.object(main, "_creds", return_value=None):
            response = TestClient(main.app).post(
                "/api/analyze", json={"hsd_id": "99000000002", "symptoms": "synthetic"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json().get("error_code"), "ACTOR_IDENTITY_REQUIRED")

    def test_result_records_actor_run_id_and_identity_mode_without_secrets(self):
        async def fake_analyze(*_args, **_kwargs):
            return {"hsd_id": "99000000002", "report_markdown": ""}
        with patch.object(main, "analyze", fake_analyze), \
             patch.object(main, "_actor", return_value="synthetic.user"), \
             patch.object(main, "_kerberos", return_value=True), \
             patch.object(main, "_creds", return_value=None):
            response = TestClient(main.app).post(
                "/api/analyze", json={"hsd_id": "99000000002", "symptoms": "synthetic"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["initiating_actor"], "synthetic.user")
        self.assertEqual(body["actor_identity_mode"], "KERBEROS_PROCESS_OS_USER")
        self.assertRegex(body["run_id"], r"^[0-9a-f]{32}$")
        self.assertNotIn("password", str(body).lower())

    def test_session_user_mode_is_reported(self):
        async def fake_analyze(*_args, **_kwargs):
            return {"hsd_id": "99000000002", "report_markdown": ""}
        with patch.object(main, "analyze", fake_analyze), \
             patch.object(main, "_actor", return_value="synthetic.user"), \
             patch.object(main, "_kerberos", return_value=False), \
             patch.object(main, "_creds", return_value={"username": "synthetic.user", "password": "x-never-printed"}):
            body = TestClient(main.app).post(
                "/api/analyze", json={"hsd_id": "99000000002", "symptoms": "synthetic"}).json()
        self.assertEqual(body["actor_identity_mode"], "SESSION_USER")
        self.assertNotIn("x-never-printed", str(body))

    def test_health_exposes_identity_mode_not_identity_or_secrets(self):
        body = TestClient(main.app).get("/api/health").json()
        self.assertIn(body["actor_identity_mode"], {"SESSION_USER", "KERBEROS_PROCESS_OS_USER"})
        self.assertIn("shared_host_actor_identity", body)
        for forbidden in ("session_secret", "password", "authorization", "cookie", "ticket"):
            self.assertNotIn(forbidden, str(body).lower())


if __name__ == "__main__":
    unittest.main()
