"""RC2 P0-3: Log Extractor TLS trust resolution (fail closed, never verify=False)."""

import asyncio
import json
import os
import re
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import certifi  # noqa: E402

from app import cluster_log_extractor as cle  # noqa: E402
from app import config as config_module  # noqa: E402
from app.tls_security import (SOURCE_EXTRACTOR_CA, SOURCE_HSDES_CA, SOURCE_SYSTEM_STORE,  # noqa: E402
                              TLSConfigurationError, resolve_ca_path, resolve_extractor_trust,
                              same_corporate_domain)

EXTRACTOR_URL = "https://log-extractor.flex.sova.intel.com/all_logs"
HSDES_URL = "https://hsdes-api.intel.com/rest"


def _ca(directory: Path, name: str = "ca.pem") -> Path:
    path = directory / name
    path.write_bytes(Path(certifi.where()).read_bytes())
    return path


def _resolve(**kw):
    base = dict(extractor_url=EXTRACTOR_URL, hsdes_url=HSDES_URL, explicit_ca="", hsdes_ca="")
    base.update(kw)
    return resolve_extractor_trust(**base)


class TestTrustResolutionOrder(unittest.TestCase):

    def test_hsdes_ca_used_when_extractor_ca_absent_on_same_corporate_chain(self):
        with tempfile.TemporaryDirectory() as d:
            hsdes_ca = _ca(Path(d), "hsdes.pem")
            res = _resolve(hsdes_ca=str(hsdes_ca))
        self.assertEqual(res.source, SOURCE_HSDES_CA)
        self.assertEqual(res.requests_verify, str(hsdes_ca.resolve()))

    def test_explicit_extractor_ca_wins_over_hsdes_ca(self):
        with tempfile.TemporaryDirectory() as d:
            ext = _ca(Path(d), "ext.pem")
            hs = _ca(Path(d), "hsdes.pem")
            res = _resolve(explicit_ca=str(ext), hsdes_ca=str(hs))
        self.assertEqual(res.source, SOURCE_EXTRACTOR_CA)
        self.assertEqual(res.requests_verify, str(ext.resolve()))

    def test_hsdes_ca_not_applied_to_a_different_corporate_domain(self):
        with tempfile.TemporaryDirectory() as d:
            hs = _ca(Path(d), "hsdes.pem")
            res = _resolve(extractor_url="https://logs.example.org/all_logs", hsdes_ca=str(hs))
        self.assertEqual(res.source, SOURCE_SYSTEM_STORE)
        self.assertFalse(same_corporate_domain("https://logs.example.org", HSDES_URL))

    def test_system_store_when_no_ca_configured(self):
        res = _resolve()
        self.assertEqual(res.source, SOURCE_SYSTEM_STORE)
        self.assertIs(res.requests_verify, True)
        self.assertEqual(res.ssl_context.verify_mode, ssl.CERT_REQUIRED)

    def test_unusable_hsdes_ca_falls_to_system_store_not_to_insecure(self):
        res = _resolve(hsdes_ca=str(Path(tempfile.gettempdir()) / "definitely-missing-ca.pem"))
        self.assertEqual(res.source, SOURCE_SYSTEM_STORE)
        self.assertIsNot(res.requests_verify, False)

    def test_missing_trust_everywhere_fails_closed(self):
        empty = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # no CA certificates loaded
        with patch("app.tls_security.ssl.create_default_context", return_value=empty):
            with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_NOT_CONFIGURED"):
                _resolve()

    def test_explicit_invalid_path_fails_and_never_falls_through(self):
        with tempfile.TemporaryDirectory() as d:
            hs = _ca(Path(d), "hsdes.pem")
            with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_NOT_CONFIGURED"):
                _resolve(explicit_ca=str(Path(d) / "nope.pem"), hsdes_ca=str(hs))

    def test_explicit_unparseable_ca_is_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.pem"
            bad.write_text("not a certificate", encoding="ascii")
            with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_INVALID"):
                _resolve(explicit_ca=str(bad))

    def test_verify_false_is_rejected(self):
        with self.assertRaisesRegex(TLSConfigurationError, "TLS_VERIFICATION_REQUIRED"):
            _resolve(verify=False)


class TestRelativePathsAnchoredToConfiguration(unittest.TestCase):

    def test_relative_path_resolves_against_explicit_base_dir_from_another_cwd(self):
        with tempfile.TemporaryDirectory() as base, tempfile.TemporaryDirectory() as elsewhere:
            _ca(Path(base), "intel_chain.pem")
            old = os.getcwd()
            os.chdir(elsewhere)
            try:
                res = _resolve(explicit_ca="intel_chain.pem", base_dir=base)
            finally:
                os.chdir(old)
        self.assertEqual(res.source, SOURCE_EXTRACTOR_CA)
        self.assertEqual(Path(res.requests_verify).parent.resolve(), Path(base).resolve())

    def test_working_directory_is_never_consulted(self):
        # The CA exists ONLY in the working directory; it must not be found.
        with tempfile.TemporaryDirectory() as cwd_dir, tempfile.TemporaryDirectory() as base:
            _ca(Path(cwd_dir), "only_in_cwd.pem")
            old = os.getcwd()
            os.chdir(cwd_dir)
            try:
                with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_NOT_CONFIGURED"):
                    _resolve(explicit_ca="only_in_cwd.pem", base_dir=base)
            finally:
                os.chdir(old)

    def test_resolve_ca_path_anchor(self):
        with tempfile.TemporaryDirectory() as base:
            self.assertEqual(resolve_ca_path("x.pem", base), Path(base) / "x.pem")


def _patched_config(**overrides):
    values = dict(NEXUS_LOG_EXTRACTOR_CA_BUNDLE="", NEXUS_LOG_EXTRACTOR_VERIFY_TLS=True,
                  HSDES_CA_BUNDLE="", NEXUS_TLS_CA_BASE_DIR="",
                  NEXUS_LOG_EXTRACTOR_URL=EXTRACTOR_URL, HSDES_BASE_URL=HSDES_URL)
    values.update(overrides)
    return [patch.object(cle.config, k, v) for k, v in values.items()]


class _Patched:
    def __init__(self, **overrides):
        self._patches = _patched_config(**overrides)

    def __enter__(self):
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in reversed(self._patches):
            p.stop()


_TARGET = {"title": "[CWF][cs17ca101rs1110] failure",
           "tag_metadata": {"failure_timestamp": "2026-09-21 12:00:00"}}


class TestExtractorFailsClosed(unittest.TestCase):

    def test_missing_trust_blocks_the_request_with_stable_code(self):
        secret = "synthetic-extractor-token-never-leak"
        empty = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        with _Patched(NEXUS_LOG_EXTRACTOR_AUTH_MODE="token", NEXUS_LOG_EXTRACTOR_TOKEN=secret,
                      NEXUS_LOG_EXTRACTOR_MAX_ATTEMPTS=3, NEXUS_LOG_EXTRACTOR_RETRY_BACKOFF_SECONDS=0), \
             patch("app.tls_security.ssl.create_default_context", return_value=empty), \
             patch.object(cle.requests, "get", side_effect=AssertionError("network must not be reached")), \
             patch.object(cle.httpx, "AsyncClient", side_effect=AssertionError("network must not be reached")):
            result = asyncio.run(cle.retrieve_cluster_logs("CWF", dict(_TARGET)))
        self.assertEqual(result["state"], "DOWNLOAD_FAILED")
        self.assertEqual(result["failure_category"], "TLS_TRUST_NOT_CONFIGURED")
        self.assertEqual(len(result["attempts"]), 1, "TLS configuration errors are never retried")
        blob = json.dumps(result, default=str)
        self.assertNotIn(secret, blob)
        self.assertIs(result["tls_verified"], False)

    def test_explicit_invalid_path_reports_trust_not_configured_without_path_leak(self):
        missing = str(Path(tempfile.gettempdir()) / "secret-dir-name" / "ca.pem")
        with _Patched(NEXUS_LOG_EXTRACTOR_CA_BUNDLE=missing, NEXUS_LOG_EXTRACTOR_AUTH_MODE="token",
                      NEXUS_LOG_EXTRACTOR_TOKEN="t", NEXUS_LOG_EXTRACTOR_MAX_ATTEMPTS=1,
                      NEXUS_LOG_EXTRACTOR_RETRY_BACKOFF_SECONDS=0), \
             patch.object(cle.requests, "get", side_effect=AssertionError("no network")):
            result = asyncio.run(cle.retrieve_cluster_logs("CWF", dict(_TARGET)))
        self.assertEqual(result["failure_category"], "TLS_TRUST_NOT_CONFIGURED")
        self.assertNotIn("secret-dir-name", json.dumps(result, default=str))

    def test_hsdes_ca_is_used_for_the_actual_request(self):
        with tempfile.TemporaryDirectory() as d:
            hs = _ca(Path(d), "hsdes.pem")
            captured = {}

            class _Resp:
                status_code = 200
                content = b""
                history = []
                headers = {"content-type": "application/zip"}
                url = EXTRACTOR_URL

            def fake_get(url, **kw):
                captured.update(kw)
                return _Resp()

            with _Patched(HSDES_CA_BUNDLE=str(hs), NEXUS_LOG_EXTRACTOR_AUTH_MODE="anonymous"), \
                 patch.object(cle.requests, "get", side_effect=fake_get):
                cle._sync_authenticated_get = cle._sync_authenticated_get  # real function
                with patch.object(cle, "select_authentication", return_value={
                        "mode": "token", "authentication": "t", "available": True,
                        "credentials_supplied": True}), \
                     patch.object(cle.config, "NEXUS_LOG_EXTRACTOR_TOKEN", "t"):
                    cle._sync_authenticated_get(EXTRACTOR_URL, {})
        self.assertEqual(captured["verify"], str(hs.resolve()))
        self.assertIsNot(captured["verify"], False)

    def test_verify_flag_false_cannot_disable_verification(self):
        with _Patched(NEXUS_LOG_EXTRACTOR_VERIFY_TLS=False):
            with self.assertRaisesRegex(TLSConfigurationError, "TLS_VERIFICATION_REQUIRED"):
                cle._requests_verify()

    def test_no_verify_false_anywhere_in_extractor_or_tls_modules(self):
        for rel in ("app/cluster_log_extractor.py", "app/tls_security.py", "app/hsdes_client.py"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertFalse(re.search(r"verify\s*=\s*False", text), rel)

    def test_health_posture_is_boolean_only(self):
        with _Patched():
            status = cle.tls_status()
        self.assertEqual(set(status), {"tls_configured"})
        self.assertIsInstance(status["tls_configured"], bool)

    def test_default_extractor_ca_has_no_relative_default(self):
        self.assertNotEqual(os.getenv("NEXUS_LOG_EXTRACTOR_CA_BUNDLE") or config_module.Config.NEXUS_LOG_EXTRACTOR_CA_BUNDLE,
                            "intel_chain.pem")


class TestStartupValidation(unittest.TestCase):

    def _settings(self, **kw):
        base = dict(NEXUS_RUNTIME_MODE="production", HSDES_CA_BUNDLE="", NEXUS_TLS_CA_BASE_DIR="",
                    NEXUS_LOG_EXTRACTOR_CA_BUNDLE="", NEXUS_LOG_EXTRACTOR_VERIFY_TLS=True,
                    NEXUS_LOG_EXTRACTOR_URL=EXTRACTOR_URL, HSDES_BASE_URL=HSDES_URL)
        base.update(kw)
        return SimpleNamespace(**base)

    def test_startup_fails_for_invalid_explicit_extractor_ca(self):
        env = {"SESSION_SECRET": "Ab3$kL9#mN2@pQ7!rT5&vX8*zC1^wE4%"}
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, env):
            hs = _ca(Path(d), "hsdes.pem")
            s = self._settings(HSDES_CA_BUNDLE=str(hs),
                               NEXUS_LOG_EXTRACTOR_CA_BUNDLE=str(Path(d) / "missing.pem"))
            with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_NOT_CONFIGURED"):
                config_module.validate_security_configuration(s)

    def test_startup_passes_when_hsdes_ca_covers_extractor(self):
        env = {"SESSION_SECRET": "Ab3$kL9#mN2@pQ7!rT5&vX8*zC1^wE4%"}
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, env):
            hs = _ca(Path(d), "hsdes.pem")
            config_module.validate_security_configuration(self._settings(HSDES_CA_BUNDLE=str(hs)))


if __name__ == "__main__":
    unittest.main()
