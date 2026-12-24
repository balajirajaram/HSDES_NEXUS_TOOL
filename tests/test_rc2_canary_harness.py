"""RC2 P0-7: canary harness classification, nested-P0 detection and per-case timeout."""

import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import canary_harness_lib as H  # noqa: E402


class TestOperationClassification(unittest.TestCase):

    def test_own_loopback_request_is_not_a_write(self):
        self.assertEqual(H.classify_call("POST", "http://testserver/api/analyze"), H.HARNESS_LOOPBACK)
        ops = [{"type": H.classify_call("POST", "http://testserver/api/analyze")}]
        self.assertEqual(H.summarize_ops(ops)["writes_attempted"], 0)
        self.assertEqual(H.summarize_ops(ops)["write_like_total"], 0)

    def test_reads_are_classified(self):
        self.assertEqual(H.classify_call("GET", "https://hsdes-api.intel.com/rest/article/1"), H.HSDES_READ)
        self.assertEqual(H.classify_call("POST", "https://hsdes-api.intel.com/rest/query/execution/eql"),
                         H.HSDES_READ)
        self.assertEqual(H.classify_call("GET", "https://hsdes-api.intel.com/rest/binary/16031734107"),
                         H.ATTACHMENT_READ)
        self.assertEqual(H.classify_call("GET", "https://log-extractor.flex.sova.intel.com/all_logs?x=1"),
                         H.LOG_EXTRACTOR_READ)

    def test_writes_and_posts_are_classified(self):
        self.assertEqual(H.classify_call("PUT", "https://hsdes-api.intel.com/rest/article/1"), H.HSDES_WRITE)
        self.assertEqual(H.classify_call("DELETE", "https://hsdes-api.intel.com/rest/article/1"), H.HSDES_WRITE)
        self.assertEqual(H.classify_call("POST", "https://hsdes-api.intel.com/rest/article"), H.POST_COMMENT)
        self.assertEqual(H.classify_call("POST", "https://hsdes-api.intel.com/rest/article/1/comment"),
                         H.POST_COMMENT)
        # An unknown non-read request is counted conservatively as write-like.
        self.assertEqual(H.classify_call("POST", "https://other.intel.com/rest/thing"), H.UNCLASSIFIED)
        self.assertEqual(H.summarize_ops([{"type": H.UNCLASSIFIED}])["writes_attempted"], 1)

    def test_ssh_process_detected(self):
        self.assertEqual(H.classify_process("ssh root@host ls"), H.SSH)
        self.assertEqual(H.classify_process("C:\\tools\\plink.exe -batch host"), H.SSH)
        self.assertIsNone(H.classify_process("git status --porcelain"))

    def test_summary_counts_each_type(self):
        types = [H.HSDES_READ, H.HSDES_READ, H.ATTACHMENT_READ, H.LOG_EXTRACTOR_READ, H.HARNESS_LOOPBACK]
        summary = H.summarize_ops([{"type": t} for t in types])
        self.assertEqual(summary["counts"][H.HSDES_READ], 2)
        self.assertEqual(summary["counts"][H.HARNESS_LOOPBACK], 1)
        self.assertEqual(summary["write_like_total"], 0)
        for t in H.OP_TYPES:
            self.assertIn(t, summary["counts"])


class TestNestedP0Detection(unittest.TestCase):

    def test_nested_tls_failure_in_a_200_result_is_a_p0(self):
        result = {"artifact_retrieval": [{"source": "LOG_EXTRACTOR", "state": "DOWNLOAD_FAILED",
                                          "failure_category": "TLS_FAILURE"}]}
        codes = [f["code"] for f in H.nested_p0_findings(result)]
        self.assertIn("NESTED_TLS_FAILURE", codes)

    def test_trust_not_configured_is_also_nested_tls(self):
        item = {"source": "LOG_EXTRACTOR", "failure_category": "TLS_TRUST_NOT_CONFIGURED"}
        self.assertTrue(H.is_nested_tls_failure(item))

    def test_unsafe_confirmed_verdict_detected(self):
        md = ("## Root-Cause Confidence\n**Insufficient evidence (54%)**\n\n## Engineer Verdict Audit\n"
              "- **Verdict type:** **CONFIRMED ROOT CAUSE**\n")
        codes = [f["code"] for f in H.nested_p0_findings({"report_markdown": md})]
        self.assertIn("UNSAFE_CONFIRMED_VERDICT", codes)

    def test_gated_non_confirmed_report_is_clean(self):
        md = ("## Engineer Verdict Audit\n- **Verdict type:** **EVIDENCE REQUIRED**\n"
              "- **Verdict gate:** BLOCKED â€” PRIMARY_BANK_NOT_ESTABLISHED\n")
        self.assertEqual(H.nested_p0_findings({"report_markdown": md}), [])

    def test_partial_attachment_must_be_flagged_partial(self):
        md = "- `1:a.txt [PARTIAL_ATTACHMENT: transfer capped; bytes_retrieved=8]`"
        codes = [f["code"] for f in H.nested_p0_findings({"report_markdown": md, "analysis_partial": False})]
        self.assertIn("PARTIAL_REPRESENTED_AS_COMPLETE", codes)
        self.assertEqual(H.nested_p0_findings({"report_markdown": md, "analysis_partial": True}), [])


class TestCaseTimeout(unittest.TestCase):

    def test_done(self):
        status, value, _ = H.run_with_timeout(lambda: 7, 5)
        self.assertEqual((status, value), ("DONE", 7))

    def test_error_is_returned_not_raised(self):
        def boom():
            raise RuntimeError("x")
        status, value, _ = H.run_with_timeout(boom, 5)
        self.assertEqual(status, "ERROR")
        self.assertIsInstance(value, RuntimeError)

    def test_timeout_stops_cleanly_without_waiting_for_the_work(self):
        started = time.monotonic()
        status, _, elapsed = H.run_with_timeout(lambda: time.sleep(30), 0.4, poll_interval_s=0.1)
        self.assertEqual(status, "TIMEOUT")
        self.assertLess(time.monotonic() - started, 5)
        self.assertGreaterEqual(elapsed, 0.4)
        self.assertEqual(H.CASE_TIMEOUT, "CANARY_CASE_TIMEOUT")

    def test_early_stop_on_nested_p0_poll(self):
        flag = {"reason": ""}

        def work():
            time.sleep(0.2)
            flag["reason"] = "CANARY_NESTED_P0:NESTED_TLS_FAILURE:retrieve_cluster_logs"
            time.sleep(30)

        status, _, elapsed = H.run_with_timeout(work, 20, poll=lambda: flag["reason"] or None,
                                                poll_interval_s=0.1)
        self.assertTrue(status.startswith("CANARY_NESTED_P0"))
        self.assertLess(elapsed, 5)


if __name__ == "__main__":
    unittest.main()
