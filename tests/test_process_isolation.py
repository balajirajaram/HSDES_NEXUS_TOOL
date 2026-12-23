"""Process-level isolation: bounded worker + analyze() partial-evidence tests."""
import asyncio
import inspect
import multiprocessing as mp
import unittest
from unittest.mock import patch

from app import analyzer
from app import process_worker as pw
from app.config import Config


class TestBoundedWorker(unittest.TestCase):
    def test_fast_op_completes(self):
        r = pw.run_bounded("app.process_worker._op_fast", (21,), None, 10, "fast")
        self.assertEqual(r.status, pw.SUCCESS)
        self.assertEqual(r.value, 42)
        self.assertEqual(len(mp.active_children()), 0)

    def test_large_successful_result_completes(self):
        r = pw.run_bounded("app.process_worker._op_bytes", (200_000,), None, 10, "large_result")
        self.assertEqual(r.status, pw.SUCCESS)
        self.assertEqual(len(r.value), 200_000)
        self.assertEqual(len(mp.active_children()), 0)

    def test_worker_does_not_inherit_secret_environment(self):
        import os
        os.environ["NEXUS_TEST_SECRET_SENTINEL"] = "synthetic-marker"
        try:
            r = pw.run_bounded("app.process_worker._op_env", ("NEXUS_TEST_SECRET_SENTINEL",), None, 10)
        finally:
            os.environ.pop("NEXUS_TEST_SECRET_SENTINEL", None)
        self.assertEqual(r.status, pw.SUCCESS)
        self.assertIsNone(r.value)

    def test_worker_target_is_allowlisted(self):
        r = pw.run_bounded("os.getenv", ("PATH",), None, 2, "unapproved")
        self.assertEqual(r.status, pw.UNSAFE_DISABLED)

    def test_gil_heavy_op_hard_times_out(self):
        r = pw.run_bounded("app.process_worker._op_busy", (10.0,), None, 1.0, "busy")
        self.assertEqual(r.status, pw.PROCESS_TIMEOUT)
        self.assertEqual(len(mp.active_children()), 0)  # no orphan

    def test_parent_responsive_after_timeout(self):
        pw.run_bounded("app.process_worker._op_busy", (5.0,), None, 0.5, "busy")
        r = pw.run_bounded("app.process_worker._op_fast", (5,), None, 10, "fast")
        self.assertEqual(r.status, pw.SUCCESS)
        self.assertEqual(r.value, 10)

    def test_worker_crash_isolated(self):
        r = pw.run_bounded("app.process_worker._op_crash", (), None, 5, "crash")
        self.assertEqual(r.status, pw.PROCESS_FAILED)
        self.assertIn("RuntimeError", r.error)
        self.assertEqual(len(mp.active_children()), 0)

    def test_timeout_distinct_from_not_executed(self):
        r = pw.run_bounded("app.process_worker._op_busy", (5.0,), None, 0.5, "busy")
        self.assertNotIn(r.status, (pw.NOT_EXECUTED, pw.SUCCESS))

    def test_worker_source_has_no_write_or_ssh(self):
        src = inspect.getsource(pw)
        for forbidden in ("add_comment", "update_hsd", "paramiko", "ssh ", "HSDES_WRITE",
                          "post_comment", "upsert"):
            self.assertNotIn(forbidden, src)



class TestWorkerCancellation(unittest.IsolatedAsyncioTestCase):
    async def test_parent_cancellation_terminates_child(self):
        task = asyncio.create_task(pw.run_bounded_async(
            "app.process_worker._op_busy", (20.0,), timeout_s=30, stage="cancel"))
        for _ in range(100):
            if pw.active_worker_count():
                break
            await asyncio.sleep(0.02)
        self.assertEqual(pw.active_worker_count(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        for _ in range(100):
            if not pw.active_worker_count():
                break
            await asyncio.sleep(0.02)
        self.assertEqual(pw.active_worker_count(), 0)
        self.assertEqual(len(mp.active_children()), 0)


_TARGET = {
    "title": "MCA machine check on GNR",
    "full_text": "Machine Check MCA bank 20 MCACOD 0x90",
    "description": "", "comments_structured": [], "raw": {}, "family": "GNR",
}


def _run():
    with patch.object(analyzer, "triage_logs",
                      return_value={"post": None, "kinds": [], "bios": None, "mca": None}):
        return asyncio.run(analyzer.analyze(
            "15000000096", "mca failure", target_override=dict(_TARGET),
            offline_mode=True, log_text="MCA bank 20 status 0x90 fatal"))


class TestAnalyzeProcessIsolation(unittest.TestCase):
    def setUp(self):
        self._saved = Config.NEXUS_ENABLE_PROCESS_ISOLATION

    def tearDown(self):
        Config.NEXUS_ENABLE_PROCESS_ISOLATION = self._saved

    def test_flag_off_no_process_isolation_state(self):
        Config.NEXUS_ENABLE_PROCESS_ISOLATION = False
        result = _run()
        self.assertIsNone(result.get("process_isolation"))
        self.assertFalse(result.get("analysis_partial"))
        self.assertIsNotNone(result.get("log_findings"))

    def test_timeout_marks_partial_not_no_evidence(self):
        Config.NEXUS_ENABLE_PROCESS_ISOLATION = True
        timeout = pw.WorkerResult(pw.PROCESS_TIMEOUT, None, "wall-clock limit exceeded", 1200, "log_decode")
        with patch.object(pw, "run_bounded", return_value=timeout):
            result = _run()
        pi = result.get("process_isolation")
        self.assertIsNotNone(pi)
        self.assertEqual(pi["status"], pw.PROCESS_TIMEOUT)
        self.assertTrue(result.get("analysis_partial"))
        # Preserved retrieved context; timeout is not NO_EVIDENCE/NO_ATTACHMENTS.
        self.assertIn("target", result)

    def test_timeout_does_not_fabricate_owner_or_confidence(self):
        Config.NEXUS_ENABLE_PROCESS_ISOLATION = True
        timeout = pw.WorkerResult(pw.PROCESS_TIMEOUT, None, "wall-clock limit exceeded", 1200, "log_decode")
        with patch.object(pw, "run_bounded", return_value=timeout):
            result = _run()
        canon = analyzer.resolve_canonical_rca(result)
        self.assertNotEqual((canon.get("verdict") or "").upper(), "CONFIRMED")
        self.assertFalse(canon.get("owner"))

    def test_success_worker_result_used(self):
        Config.NEXUS_ENABLE_PROCESS_ISOLATION = True
        ok = pw.WorkerResult(pw.SUCCESS, {"lines_scanned": 1, "signatures": []}, "", 5, "log_decode")
        with patch.object(pw, "run_bounded", return_value=ok), \
             patch.object(analyzer, "triage_logs",
                          return_value={"post": None, "kinds": [], "bios": None, "mca": None}):
            result = asyncio.run(analyzer.analyze(
                "15000000095", "mca", target_override=dict(_TARGET),
                offline_mode=True, log_text="MCA bank 20 status 0x90"))
        self.assertIsNotNone(result.get("log_findings"))
        self.assertFalse(result.get("analysis_partial"))


if __name__ == "__main__":
    unittest.main()
