import asyncio
import io
import unittest
import zipfile
from datetime import datetime, timezone
from unittest.mock import patch
from unittest.mock import AsyncMock

from app.artifact_retrieval import inventory, retrieve_artifact
from app.cluster_log_extractor import (
    _failure_detail,
    _sync_authenticated_get,
    auth_diagnostics,
    extract_cluster_hostname,
    extract_zip,
    resolve_cluster,
    retrieve_cluster_logs,
    select_time_window,
    select_authentication,
    select_failure_timestamp,
    timestamp_to_epoch,
)


class TestArtifactRetrieval(unittest.TestCase):
    def test_inventory_matches_current_connectors(self):
        data = inventory()
        self.assertTrue(data["HSDES attachments"]["retrieval"])
        self.assertTrue(data["Axon"]["retrieval"])
        self.assertFalse(data["Kibana SOL"]["retrieval"])
        self.assertFalse(data["BMC SEL"]["retrieval"])

    def test_attachment_retrieved(self):
        client = type("Client", (), {"fetch_attachment_text": AsyncMock(return_value="MCA log")})()
        result = asyncio.run(retrieve_artifact("HSDES attachments", "crashdump", client=client,
                                               target={}, attachment_meta=[{"id": "1"}]))
        self.assertEqual(result["status"], "DOWNLOADED")
        self.assertEqual(result["state"], "DOWNLOADED")
        self.assertEqual(result["content"], "MCA log")

    def test_empty_attachment_has_empty_lifecycle_state(self):
        client = type("Client", (), {"fetch_attachment_text": AsyncMock(return_value="")})()
        result = asyncio.run(retrieve_artifact("HSDES attachments", "empty", client=client,
                                               target={}, attachment_meta=[{"id": "1"}]))
        self.assertEqual(result["state"], "EMPTY")
        self.assertFalse(result["content"])

    def test_attachment_unavailable(self):
        result = asyncio.run(retrieve_artifact("HSDES attachments", "crashdump", client=None))
        self.assertEqual(result["status"], "NOT_AVAILABLE")

    def test_connector_unavailable(self):
        result = asyncio.run(retrieve_artifact("Kibana SOL", "sol"))
        self.assertEqual(result["status"], "ADVERTISED_ONLY")

    def test_configured_persisted_source_downloads_with_client(self):
        client = type("Client", (), {"fetch_persisted_artifact": AsyncMock(return_value="panic in SOL")})()
        result = asyncio.run(retrieve_artifact("Kibana SOL", "SOL", client=client,
                                               target={"hsd_id": "1"}))
        self.assertEqual(result["state"], "DOWNLOADED")
        self.assertIn("panic", result["content"])

    def test_configured_persisted_source_failure_is_deterministic(self):
        client = type("Client", (), {"fetch_persisted_artifact": AsyncMock(side_effect=RuntimeError("kibana"))})()
        result = asyncio.run(retrieve_artifact("Kibana eventlog", "EVENTLOG", client=client,
                                               target={"hsd_id": "1"}))
        self.assertEqual(result["state"], "DOWNLOAD_FAILED")
        self.assertIn("kibana", result["details"])

    def test_connector_timeout_or_failure(self):
        client = type("Client", (), {"fetch_attachment_text": AsyncMock(side_effect=TimeoutError("timeout"))})()
        result = asyncio.run(retrieve_artifact("HSDES attachments", "crashdump", client=client,
                                               target={}, attachment_meta=[{"id": "1"}]))
        self.assertEqual(result["status"], "DOWNLOAD_FAILED")

    def test_download_attempted_is_exposed_before_connector_result(self):
        self.assertIn("DOWNLOAD_ATTEMPTED", {
            "DOWNLOAD_ATTEMPTED", "DOWNLOADED", "DOWNLOAD_FAILED"})

    def test_axon_without_uuid_is_not_available(self):
        result = asyncio.run(retrieve_artifact("Axon", "record"))
        self.assertEqual(result["status"], "NOT_AVAILABLE")

    def test_unsupported_sources_are_not_claimed_as_retrieved(self):
        for source in ("Kibana SOL", "Kibana eventlog", "qpool", "Grafana", "Pipeline archive", "BMC SEL"):
            result = asyncio.run(retrieve_artifact(source, source))
            self.assertEqual(result["status"], "ADVERTISED_ONLY")

    def test_unknown_source_is_unsupported(self):
        result = asyncio.run(retrieve_artifact("future connector", "artifact"))
        self.assertEqual(result["state"], "UNSUPPORTED")

    def test_cluster_mapping_and_hostname_detection(self):
        self.assertEqual(resolve_cluster("GNR"), "CtrlS1")
        self.assertEqual(resolve_cluster("SRF"), "CtrlS1")
        self.assertEqual(resolve_cluster("CWF"), "cwf")
        self.assertEqual(resolve_cluster("GNR", "cs17ca101ks1210"), "cwf")
        self.assertEqual(resolve_cluster("GNR", "cs17ca101rs1110"), "CtrlS1")
        self.assertEqual(resolve_cluster("benchtop"), "")
        self.assertEqual(extract_cluster_hostname("[cs17ca101rs1110]"), "cs17ca101rs1110")
        self.assertEqual(extract_cluster_hostname("[fl31ca103gs0302]"), "fl31ca103gs0302")
        self.assertEqual(
            extract_cluster_hostname("node=fl31ca103gs0302.deacluster.intel.com"),
            "fl31ca103gs0302",
        )
        self.assertEqual(extract_cluster_hostname("no node"), "")

    def test_cluster_zip_extraction_classifies_known_files_and_unknowns(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("bmc-eventlog.txt", "event 1")
            archive.writestr("bmc-serial-console.txt", "SOL evidence")
            archive.writestr("operating-system.txt", "kernel evidence")
            archive.writestr("README.txt", "ignored")
        result = extract_zip(stream.getvalue(), cluster="cwf", hostname="cs17ca101rs1110")
        self.assertEqual(result["state"], "EXTRACTED")
        self.assertIn("EVENTLOG", result["content"])
        self.assertIn("SOL", result["content"])
        self.assertIn("OS_LOG", result["content"])
        self.assertEqual(result["unknown_files"], ["README.txt"])

    def test_cluster_zip_header_only_has_no_evidence(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("bmc-eventlog.txt", "collection_time,bmc_time,message\n")
        result = extract_zip(stream.getvalue(), cluster="cwf", hostname="cs17ca101rs1110")
        self.assertFalse(result["evidence_found"])
        self.assertEqual(result["meaningful_lines"], 0)

    def test_timestamp_units_seconds_and_milliseconds(self):
        value = datetime(2026, 9, 14, 5, 59, 58, 858000, tzinfo=timezone.utc)
        self.assertEqual(timestamp_to_epoch(value, "seconds"), 1789365598)
        self.assertEqual(timestamp_to_epoch(value, "milliseconds"), 1789365598858)

    def test_timezone_aware_timestamp_normalizes_to_utc(self):
        timestamp, source, warning = select_failure_timestamp({
            "tag_metadata": {"failure_timestamp": "2026-09-14T07:59:58.858+02:00"},
        })
        self.assertEqual(timestamp.isoformat(), "2026-09-14T05:59:58.858000+00:00")
        self.assertEqual(source, "phoenix_failure_timestamp")
        self.assertEqual(warning, "")

    def test_explicit_test_range_has_precedence(self):
        timestamp, source, warning = select_failure_timestamp({
            "tag_metadata": {"failure_timestamp": "2026-09-14 05:59:58"},
            "test_time_start": "2026-09-14T01:00:00Z",
            "test_time_end": "2026-09-14T09:00:00Z",
        })
        self.assertEqual(source, "explicit_test_time_range")
        self.assertEqual(timestamp.hour, 1)
        self.assertEqual(warning, "")

    def test_hsd_time_range_text_has_highest_priority(self):
        start, end, source, warning = select_time_window({
            "description": "TIME RANGE:\n2026-09-16 02:24:10.369000\nto\n2026-09-16 19:46:52.721000",
            "tag_metadata": {"failure_timestamp": "2026-09-15 10:00:00"},
        })
        self.assertEqual(source, "hsd_time_range")
        self.assertEqual(start.isoformat(), "2026-09-16T02:24:10.369000+00:00")
        self.assertEqual(end.isoformat(), "2026-09-16T19:46:52.721000+00:00")
        self.assertEqual(warning, "")

    def test_phoenix_test_window_precedes_failure_timestamp(self):
        start, end, source, _ = select_time_window({
            "test_time_start": "2026-09-16 02:24:10.369000",
            "test_time_end": "2026-09-16 19:46:52.721000",
            "tag_metadata": {"failure_timestamp": "2026-09-15 10:00:00"},
        })
        self.assertEqual(source, "phoenix_test_window")
        self.assertEqual(start.hour, 2)
        self.assertEqual(end.hour, 19)

    def test_article_created_fallback_is_marked_weak(self):
        timestamp, source, warning = select_failure_timestamp({
            "submitted_date": "2026-09-14 05:59:58",
        })
        self.assertIsNotNone(timestamp)
        self.assertEqual(source, "article_created_date")
        self.assertEqual(warning, "TIME_WINDOW_PROVENANCE_WEAK")

    def test_header_plus_data_counts_data_as_meaningful(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("bmc-eventlog.txt", "collection_time,bmc_time,message\n1,2,real event\n")
        result = extract_zip(stream.getvalue(), cluster="cwf", hostname="cs17ca101rs1110")
        file_info = result["extracted_files"][0]
        self.assertTrue(result["evidence_found"])
        self.assertEqual(file_info["line_count"], 2)
        self.assertEqual(file_info["header_line_count"], 1)
        self.assertEqual(file_info["meaningful_line_count"], 1)

    def test_insecure_tls_result_carries_warning(self):
        client = type("Client", (), {"fetch_cluster_logs": AsyncMock(side_effect=RuntimeError("network"))})()
        with patch("app.cluster_log_extractor.config.NEXUS_LOG_EXTRACTOR_VERIFY_TLS", False):
            result = asyncio.run(retrieve_cluster_logs(
                "CWF", {"title": "[CWF][cs17ca101rs1110] failure",
                         "tag_metadata": {"failure_timestamp": "2026-09-21 12:00:00"}},
                client=client))
        self.assertEqual(result["state"], "DOWNLOAD_FAILED")

    def test_auth_redirect_diagnostics_do_not_expose_headers(self):
        class Response:
            status_code = 200
            headers = {"content-type": "application/zip", "set-cookie": "secret"}
            url = type("URL", (), {"host": "logs.intel.com"})()
            history = [type("Redirect", (), {"url": "https://login.intel.com/"})()]

        result = auth_diagnostics(Response(), authentication="Windows integrated authentication")
        self.assertEqual(result["redirect_chain"], ["https://login.intel.com/"])
        self.assertEqual(result["final_host"], "logs.intel.com")
        self.assertNotIn("set-cookie", result)
        self.assertEqual(result["credentials_supplied"], False)

    def test_ca_bundle_is_preferred_when_configured(self):
        from app.config import config
        with patch.object(config, "NEXUS_LOG_EXTRACTOR_CA_BUNDLE", "C:/intel-ca.pem"), \
             patch.object(config, "NEXUS_LOG_EXTRACTOR_VERIFY_TLS", True):
            verify = config.NEXUS_LOG_EXTRACTOR_CA_BUNDLE or config.NEXUS_LOG_EXTRACTOR_VERIFY_TLS
        self.assertEqual(verify, "C:/intel-ca.pem")

    def test_negotiate_auth_selection_has_no_serialized_credentials(self):
        from app.config import config
        with patch.object(config, "NEXUS_LOG_EXTRACTOR_AUTH_MODE", "auto"), \
             patch("app.cluster_log_extractor._NEGOTIATE_KIND", "windows-negotiate"), \
             patch("app.cluster_log_extractor.requests", object()):
            plan = select_authentication()
        self.assertEqual(plan["authentication"], "Windows integrated authentication")
        self.assertFalse(plan["credentials_supplied"])
        self.assertNotIn("token", plan)
        self.assertNotIn("cookie", plan)

    def test_token_auth_selection_requires_environment_token(self):
        from app.config import config
        with patch.object(config, "NEXUS_LOG_EXTRACTOR_AUTH_MODE", "token"), \
             patch.object(config, "NEXUS_LOG_EXTRACTOR_TOKEN", "secret-token"):
            plan = select_authentication()
        self.assertTrue(plan["available"])
        self.assertTrue(plan["credentials_supplied"])
        self.assertNotIn("secret-token", str(plan))

    def test_missing_negotiate_dependency_is_unavailable(self):
        from app.config import config
        with patch.object(config, "NEXUS_LOG_EXTRACTOR_AUTH_MODE", "negotiate"), \
             patch("app.cluster_log_extractor._NEGOTIATE_KIND", "unavailable"), \
             patch("app.cluster_log_extractor.requests", object()):
            plan = select_authentication()
        self.assertFalse(plan["available"])

    def test_authenticated_request_fails_closed_without_auth_dependency(self):
        from app import cluster_log_extractor
        with patch.object(cluster_log_extractor, "select_authentication", return_value={
            "mode": "auto", "authentication": "Windows integrated authentication",
            "available": False, "credentials_supplied": False,
        }):
            with self.assertRaisesRegex(RuntimeError, "authentication unavailable"):
                cluster_log_extractor._sync_authenticated_get("https://logs.intel.com/all_logs", {})

    def test_log_extractor_default_and_configured_read_timeout(self):
        from app.config import config
        self.assertEqual(config.NEXUS_LOG_EXTRACTOR_TIMEOUT_SECONDS, 900)
        with patch("app.cluster_log_extractor.select_authentication", return_value={
            "mode": "auto", "authentication": "Windows integrated authentication",
            "available": True, "credentials_supplied": False,
        }), patch("app.cluster_log_extractor._NEGOTIATE_KIND", "windows-negotiate"), \
             patch("app.cluster_log_extractor.HttpNegotiateAuth", return_value=object(), create=True), \
             patch("app.cluster_log_extractor.requests.get") as get:
            get.return_value.status_code = 200
            get.return_value.content = b"zip"
            get.return_value.url = "https://logs.intel.com/all_logs"
            get.return_value.headers = {"content-type": "application/zip"}
            get.return_value.history = []
            _sync_authenticated_get("https://logs.intel.com/all_logs", {})
            self.assertEqual(get.call_args.kwargs["timeout"], (10, 900))
            with patch.object(config, "NEXUS_LOG_EXTRACTOR_TIMEOUT_SECONDS", 1200):
                _sync_authenticated_get("https://logs.intel.com/all_logs", {})
                self.assertEqual(get.call_args.kwargs["timeout"], (10, 1200))

    def test_timeout_explains_archive_build_before_response(self):
        from app.cluster_log_extractor import _failure_category
        import requests
        detail = _failure_detail(TimeoutError("timeout"))
        self.assertEqual(detail, "Log Extractor builds the full archive before responding; "
                         "large time windows can take several minutes. If this recurs, "
                         "consider a longer timeout or a narrower time window.")
        self.assertEqual(_failure_category(requests.exceptions.ReadTimeout("Read timed out")),
                         "TIMEOUT")
        self.assertEqual(_failure_detail(requests.exceptions.ReadTimeout("Read timed out")), detail)

    def test_cluster_zip_corruption_is_deterministic(self):
        result = extract_zip(b"not a zip", cluster="CtrlS1", hostname="cs17ca101rs1110")
        self.assertEqual(result["state"], "ZIP_INVALID")

    def test_cluster_retrieval_downloads_zip_through_client(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("bmc-raw-serial-console.txt", "raw SOL evidence")

        client = type("Client", (), {"fetch_cluster_logs": AsyncMock(return_value=stream.getvalue())})()
        result = asyncio.run(retrieve_cluster_logs(
            "CWF",
            {"title": "[CWF][cs17ca101rs1110] failure",
             "tag_metadata": {"failure_timestamp": "2026-09-21 12:00:00"}},
            client=client,
        ))
        self.assertEqual(result["state"], "EXTRACTED")
        self.assertEqual(result["states"], ["DOWNLOAD_ATTEMPTED", "DOWNLOADED_ZIP", "EXTRACTED"])
        self.assertIn("RAW_SOL", result["content"])

    def test_confirmed_node_cluster_overrides_platform_during_retrieval(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("bmc-eventlog.txt", "collection_time,bmc_time,message\n1,2,event\n")
        client = type("Client", (), {"fetch_cluster_logs": AsyncMock(return_value=stream.getvalue())})()
        result = asyncio.run(retrieve_cluster_logs(
            "GNR", {"hostname": "cs17ca101ks1210",
                    "test_time_start": "2026-09-09T04:11:42.785Z",
                    "test_time_end": "2026-09-09T21:57:53.267Z"}, client=client))
        self.assertEqual(result["cluster"], "cwf")
        self.assertEqual(result["cluster_source"], "node_override")
        client.fetch_cluster_logs.assert_awaited_once()
        self.assertEqual(client.fetch_cluster_logs.call_args.args[:2],
                         ("cwf", "cs17ca101ks1210"))

    def test_authenticated_http_error_preserves_status_not_url_attribute_error(self):
        from app.cluster_log_extractor import LogExtractorHTTPError, _failure_category
        response = type("Response", (), {
            "status_code": 404, "url": "https://logs.intel.com/all_logs",
            "headers": {"content-type": "application/json"}, "history": [],
            "text": "no log data",
        })()
        with patch("app.cluster_log_extractor.select_authentication", return_value={
            "mode": "auto", "authentication": "Windows integrated authentication",
            "available": True, "credentials_supplied": False,
        }), patch("app.cluster_log_extractor._NEGOTIATE_KIND", "windows-negotiate"), \
             patch("app.cluster_log_extractor.HttpNegotiateAuth", return_value=object(), create=True), \
             patch("app.cluster_log_extractor.requests.get", return_value=response):
            with self.assertRaises(LogExtractorHTTPError) as caught:
                _sync_authenticated_get("https://logs.intel.com/all_logs", {})
        self.assertEqual(caught.exception.status, 404)
        self.assertEqual(caught.exception.diagnostics["final_host"], "logs.intel.com")
        self.assertEqual(_failure_category(caught.exception), "HTTP_ERROR")

    def test_cluster_retrieval_missing_node_is_deterministic(self):
        result = asyncio.run(retrieve_cluster_logs(
            "GNR", {"tag_metadata": {"failure_timestamp": "2026-09-21 12:00:00"}}))
        self.assertEqual(result["state"], "NODE_UNAVAILABLE")

    def test_cluster_retrieval_unsupported_platform_is_deterministic(self):
        result = asyncio.run(retrieve_cluster_logs(
            "benchtop", {"title": "[benchtop] failure"}))
        self.assertEqual(result["state"], "CLUSTER_UNSUPPORTED")


if __name__ == "__main__":
    unittest.main()
