import os
import unittest

os.environ["NEXUS_RUNTIME_MODE"] = "development"
os.environ["SESSION_SECRET"] = "test-only-session-secret-never-use-in-production"


class TestRuntimeTestConfiguration(unittest.TestCase):
    def test_test_process_uses_explicit_development_mode(self):
        self.assertEqual(os.environ["NEXUS_RUNTIME_MODE"], "development")


if __name__ == "__main__":
    unittest.main()