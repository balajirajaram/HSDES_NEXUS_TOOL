import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class TestReportIsolation(unittest.TestCase):
    def test_saved_report_uses_hashed_actor_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            actor_key = main._report_owner_key("synthetic-user-a")
            with patch.object(main, "_OUTPUT_DIR", temp_dir):
                markdown_path, html_path = main._save_report(
                    "99000000001", "synthetic report", owner_key=actor_key)
            expected_root = Path(temp_dir, actor_key)
            self.assertEqual(Path(markdown_path).parent, expected_root)
            self.assertEqual(Path(html_path).parent, expected_root)
            self.assertTrue(Path(markdown_path).is_file())
            self.assertTrue(Path(html_path).is_file())

    def test_report_download_requires_authenticated_actor(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "report.html").write_text("synthetic report", encoding="utf-8")
            with patch.object(main, "_OUTPUT_DIR", temp_dir), \
                 patch.object(main, "_actor", return_value=""), \
                 patch.object(main, "_kerberos", return_value=False):
                response = TestClient(main.app).get("/api/report/report.html")
        self.assertEqual(response.status_code, 401)

    def test_report_download_is_confined_to_requesting_actor(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "report.html").write_text("synthetic report", encoding="utf-8")
            with patch.object(main, "_OUTPUT_DIR", temp_dir), \
                 patch.object(main, "_actor", return_value="synthetic-user-b"), \
                 patch.object(main, "_kerberos", return_value=True):
                response = TestClient(main.app).get("/api/report/report.html")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
