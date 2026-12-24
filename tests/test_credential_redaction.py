"""Credential-shaped ticket text must never reach rendered reports or comments."""
import asyncio
import unittest

from app import analyzer
from app.retrieval_resilience import redact_credential_text

_SECRET = "SyntheticPw9!x"
_TARGET = {
    "id": "99000000042", "title": "Node hang during sandstone",
    "description": "Login credentials for the system: user: lab Password: " + _SECRET,
    "full_text": "Login credentials for the system: user: lab Password: " + _SECRET,
    "comments": ["Login credentials for the system user: lab Password: " + _SECRET],
    "comments_structured": [{"author": "poster", "text": "Login credentials Password: " + _SECRET,
                             "date": "2026-08-17"}],
    "raw": {}, "family": "GNR",
}


class TestCredentialRedaction(unittest.TestCase):
    def test_redactor_handles_password_assignment_forms(self):
        for text in ("Password: " + _SECRET, "password=" + _SECRET, "passwd : " + _SECRET,
                     "api_key=" + _SECRET, "Authorization: Bearer " + _SECRET):
            self.assertNotIn(_SECRET, redact_credential_text(text))
            self.assertIn("[REDACTED]", redact_credential_text(text))

    def test_redactor_preserves_non_credential_text(self):
        text = "MC status 0xBA00000C4A000402 bank 6 MCACOD 0x0402 password policy unchanged"
        self.assertEqual(redact_credential_text(text), text)

    def test_report_markdown_and_comment_never_contain_ticket_credentials(self):
        result = asyncio.run(analyzer.analyze(
            "99000000042", "node hang", target_override=dict(_TARGET),
            offline_mode=True, log_text="MCA bank 6 status 0xBA00000C4A000402",
            persist_knowledge=False))
        self.assertNotIn(_SECRET, result["report_markdown"])
        self.assertNotIn(_SECRET, analyzer.build_hsd_comment(result))
        self.assertNotIn(_SECRET, str(result.get("target")))


if __name__ == "__main__":
    unittest.main()
