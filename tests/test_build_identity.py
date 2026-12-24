"""Build identity exposed by the clean release candidate (version, SHA, mode, read-only)."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main
from app import release_identity


class TestBuildIdentity(unittest.TestCase):
    def _health_with_env(self, **env):
        release_identity.get_release_identity.cache_clear()
        try:
            with patch.dict(os.environ, env, clear=False):
                return TestClient(main.app).get("/api/health").json()
        finally:
            release_identity.get_release_identity.cache_clear()

    def test_versioned_build_identity_is_exposed(self):
        body = self._health_with_env(NEXUS_RELEASE_VERSION="1.0.0-rc.1",
                                     NEXUS_COMMIT_SHA="0123456789abcdef0123456789abcdef01234567")
        self.assertEqual(body["release_version"], "1.0.0-rc.1")
        self.assertEqual(body["commit_sha"], "0123456789abcdef0123456789abcdef01234567")
        self.assertIn("worktree_dirty", body)
        self.assertIn(body["runtime_mode"], {"development", "staging", "production"})
        self.assertIs(body["read_only_mode"], True)
        self.assertIs(body["hsdes_write_enabled"], False)
        self.assertIs(body["posting_enabled"], False)
        self.assertIs(body["ssh_collection_enabled"], False)

    def test_unreleased_build_is_visibly_unreleased(self):
        body = self._health_with_env(NEXUS_RELEASE_VERSION="")
        version_file = release_identity.Path(release_identity.__file__).resolve().parents[1] / "VERSION"
        if version_file.exists():
            self.assertEqual(body["release_version"], version_file.read_text(encoding="utf-8").strip())
            self.assertNotIn("unreleased", body["release_version"])
        else:
            self.assertIn(body["release_version"], {"0.0.0+unreleased", "unreleased"})

    def test_identity_payload_never_carries_secret_material(self):
        body = self._health_with_env(NEXUS_RELEASE_VERSION="1.0.0-rc.1",
                                     SESSION_SECRET="synthetic-session-secret-never-exposed-0000")
        text = str(body).lower()
        for forbidden in ("synthetic-session-secret", "session_secret", "authorization",
                          "cookie", "krb", "ticket", "token", "password"):
            self.assertNotIn(forbidden, text, forbidden)


if __name__ == "__main__":
    unittest.main()
