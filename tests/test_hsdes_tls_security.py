import os
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from app import hsdes_client
from app.tls_security import TLSConfigurationError, build_tls_settings


class TestHSDESMutualTransportTLS(unittest.TestCase):
    def test_development_default_still_requires_certificate_verification(self):
        settings = build_tls_settings(runtime_mode="development", ca_bundle=None)
        self.assertIs(settings.requests_verify, True)
        self.assertEqual(settings.httpx_verify.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(settings.httpx_verify.check_hostname)

    def test_production_rejects_verify_false(self):
        with self.assertRaisesRegex(TLSConfigurationError, "TLS_VERIFICATION_REQUIRED"):
            build_tls_settings(runtime_mode="production", ca_bundle="intel_chain.pem", verify=False)

    def test_custom_ca_bundle_is_used_by_both_transports(self):
        import certifi

        with tempfile.TemporaryDirectory() as temp_dir:
            ca_path = Path(temp_dir) / "custom-ca.pem"
            ca_path.write_bytes(Path(certifi.where()).read_bytes())
            settings = build_tls_settings(runtime_mode="production", ca_bundle=str(ca_path))
            self.assertEqual(settings.requests_verify, str(ca_path.resolve()))
            self.assertTrue(settings.httpx_verify.get_ca_certs())

    def test_kerberos_requests_call_uses_custom_ca_path(self):
        import certifi

        with tempfile.TemporaryDirectory() as temp_dir:
            ca_path = Path(temp_dir) / "custom-ca.pem"
            ca_path.write_bytes(Path(certifi.where()).read_bytes())
            client = hsdes_client.HSDESClient(token="synthetic-secret")
            client._tls_settings = build_tls_settings(runtime_mode="production", ca_bundle=str(ca_path))
            response = unittest.mock.Mock()
            response.json.return_value = {"ok": True}
            with patch.object(hsdes_client, "_REQUESTS_AVAILABLE", True), \
                 patch.object(hsdes_client, "_KERBEROS_KIND", "kerberos"), \
                 patch.object(client, "_kerberos_auth", return_value="fake-auth"), \
                 patch.object(hsdes_client.requests, "request", return_value=response) as request:
                self.assertEqual(client._kerberos_request("GET", "https://hsdes-api.intel.com/rest/article/1"), {"ok": True})
            self.assertEqual(request.call_args.kwargs["verify"], str(ca_path.resolve()))

    def test_invalid_ca_bundle_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ca_path = Path(temp_dir) / "invalid-ca.pem"
            ca_path.write_text("not a certificate bundle", encoding="ascii")
            with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_INVALID"):
                build_tls_settings(runtime_mode="production", ca_bundle=str(ca_path))

    def test_missing_production_trust_fails_explicitly(self):
        with self.assertRaisesRegex(TLSConfigurationError, "TLS_TRUST_NOT_CONFIGURED"):
            build_tls_settings(runtime_mode="production", ca_bundle=None)

    def test_legacy_disable_variable_cannot_turn_verification_off(self):
        import certifi

        # The CA bundle is supplied out-of-band in a release checkout, so use a
        # synthetic bundle rather than a repo-relative file that may not exist.
        with tempfile.TemporaryDirectory() as temp_dir:
            ca_path = Path(temp_dir) / "custom-ca.pem"
            ca_path.write_bytes(Path(certifi.where()).read_bytes())
            with patch.dict(os.environ, {"NEXUS_HSDES_TLS_VERIFY": "false"}):
                settings = build_tls_settings(runtime_mode="production", ca_bundle=str(ca_path))
        self.assertIsNot(settings.requests_verify, False)
        self.assertEqual(settings.httpx_verify.verify_mode, ssl.CERT_REQUIRED)

    def test_tls_error_does_not_disclose_credentials(self):
        secret = "synthetic-session-or-bearer-secret"
        client = hsdes_client.HSDESClient(token=secret)
        with patch.object(hsdes_client, "_REQUESTS_AVAILABLE", True), \
             patch.object(hsdes_client, "_KERBEROS_KIND", "kerberos"), \
               patch.object(client, "_kerberos_auth", return_value="fake-auth"), \
             patch.object(hsdes_client.requests, "request",
                          side_effect=requests.exceptions.SSLError(f"certificate failed {secret}")):
            with self.assertRaisesRegex(RuntimeError, "TLS_VERIFICATION_FAILED") as raised:
                client._kerberos_request("GET", "https://hsdes-api.intel.com/rest/article/1")
        self.assertNotIn(secret, str(raised.exception))

    def test_streaming_attachment_tls_error_is_sanitized(self):
        client = hsdes_client.HSDESClient(token="synthetic-secret")
        response = unittest.mock.Mock()
        response.iter_content.side_effect = requests.exceptions.SSLError("certificate verify failed synthetic-secret")
        with patch.object(hsdes_client, "_REQUESTS_AVAILABLE", True), \
             patch.object(hsdes_client, "_KERBEROS_KIND", "kerberos"), \
             patch.object(client, "_kerberos_auth", return_value="fake-auth"), \
             patch.object(hsdes_client.requests, "get", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "TLS_VERIFICATION_FAILED") as raised:
                client._kerberos_bytes("https://hsdes-api.intel.com/rest/binary/1", max_bytes=1024)
        self.assertNotIn("synthetic-secret", str(raised.exception))


if __name__ == "__main__":
    unittest.main()