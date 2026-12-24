"""RC3 P0: credentials must be redacted before they enter any returned or persisted structure."""

import asyncio
import io
import json
import logging
import os
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer  # noqa: E402
from app import attachment_coverage as ac  # noqa: E402
from app.artifact_retrieval import retrieve_artifact  # noqa: E402
from app.hsdes_client import HSDESClient  # noqa: E402
from app.kb_store import KBStore  # noqa: E402
from app.redaction import REDACTED, redact_deep, redact_text  # noqa: E402

S_DESC = "RC3SentDescQ7!aa"
S_COMMENT = "RC3SentCommentQ7!bb"
S_RAW = "RC3SentRawQ7!cc"
S_ATT = "RC3SentAttachQ7!dd"
S_ART = "RC3SentArtifactQ7!ee"
S_LOG = "RC3SentPastedQ7!ff"
SENTINELS = (S_DESC, S_COMMENT, S_RAW, S_ATT, S_ART, S_LOG)


def _KB(kind):
    return "-" * 5 + "BEGIN " + (kind + " " if kind else "") + "PRIVATE" + " KEY" + "-" * 5


def _KE(kind):
    return "-" * 5 + "END " + (kind + " " if kind else "") + "PRIVATE" + " KEY" + "-" * 5


def _count(blob, sentinels=SENTINELS):
    return sum(blob.count(s) for s in sentinels)


class TestRedactionPatterns(unittest.TestCase):
    S = "RC3SynthSecretQ9!zz"

    def test_every_required_pattern_is_redacted(self):
        S = self.S
        samples = [
            f"password: {S}", f"Password = {S}", f"passwd:{S}", f"pwd={S}", f"secret: {S}{S}",
            f"token = {S}{S}", f"Authorization: Bearer {S}{S}", f"authorization: Basic {S}{S}",
            f"bearer {S}{S}", f"Cookie: sessionid={S}; theme=dark", f"Set-Cookie: sid={S}",
            f"api key: {S}{S}", f"api_key={S}{S}", f"client secret: {S}{S}", f"client_secret={S}{S}",
            f"session_secret = {S}{S}", f"root@node-1's password: {S}", f"user@host password: {S}",
            f"Password for lab: {S}", f"Password for 'lab': {S}", f"https://svc:{S}@internal.example/path",
            json.dumps({"password": S}), _KB("RSA") + "\n" + S + "\n" + _KE("RSA"),
            _KB("OPENSSH") + "\n" + S + S,  # truncated block (no END marker)
        ]
        for text in samples:
            out = redact_text(text)
            self.assertNotIn(S, out, text.split(S)[0][-30:])
            self.assertIn(REDACTED, out)

    def test_prompt_keeps_host_and_prompt_type(self):
        self.assertEqual(redact_text(f"root@node-1's password: {self.S}"), f"root@node-1's password: {REDACTED}")
        self.assertEqual(redact_text(f"Password for lab: {self.S}"), f"Password for lab: {REDACTED}")
        self.assertEqual(redact_text(f"https://svc:{self.S}@internal.example/path"),
                         f"https://svc:{REDACTED}@internal.example/path")

    def test_surrounding_context_survives(self):
        text = (f"2026-09-08 15:52:01 ssh: root@node-1's password: {self.S}\n"
                "2026-09-08 15:52:02 kernel: mce: [Hardware Error]: MCACOD 0x0402 MSCOD 0x4A00 CPU 12 Bank 6\n"
                "Call Trace:\n  [<ffffffff81234567>] panic+0x1a2/0x2b0\n")
        out = redact_text(text)
        self.assertNotIn(self.S, out)
        for keep in ("2026-09-08 15:52:01 ssh: root@node-1's password:", "MCACOD 0x0402 MSCOD 0x4A00 CPU 12 Bank 6",
                     "Call Trace:", "panic+0x1a2/0x2b0"):
            self.assertIn(keep, out)

    def test_prompt_prose_and_empty_prompt_are_not_destroyed(self):
        for text in ("root@node's password: Permission denied, please try again.", "Password: ",
                     "password policy unchanged", "Password:\nPermission denied", "bearer of bad news"):
            self.assertEqual(redact_text(text), text)

    def test_lone_token_after_bare_prompt_is_redacted_but_prose_is_not(self):
        out = redact_text(f"root@n's password:\r\n{self.S}\r\nnext line ok")
        self.assertNotIn(self.S, out)
        self.assertIn("next line ok", out)
        for keep in ("root@n's password:\nPermission denied, please try again.", "Password:\nLogin incorrect",
                     "password:\nshort"):
            self.assertEqual(redact_text(keep), keep)

    def test_idempotent(self):
        once = redact_text(f"password: {self.S}")
        self.assertEqual(redact_text(once), once)

    def test_secret_named_dict_keys_are_blanked(self):
        out = redact_deep({"password": self.S, "nested": [{"token": self.S, "ok": "fine"}]})
        self.assertNotIn(self.S, json.dumps(out))
        self.assertEqual(out["nested"][0]["ok"], "fine")


class TestFalsePositives(unittest.TestCase):

    def test_debug_data_is_preserved_byte_for_byte(self):
        lines = [
            "MCACOD 0x0402 MSCOD 0x4A00 MCA STATUS 0xBA0000004A000402",
            "mce: [Hardware Error]: PROCESSOR 0:a06f3 TSC 0 PPIN 5e4f ADDR 10292cda9c MISC 0x86",
            "pci 0000:3a:00.0: [8086:09a2] type 00 class 0x088000 (BDF 3a:00.0)",
            "connect to 10.235.67.15 port 22 from 192.168.1.20",
            "RIP: 0010:[<ffffffff8105a6b2>] [<ffffffff8105a6b2>] native_safe_halt+0x2/0x10",
            "Call Trace: ffffffffc0a1b2c3 ffff88017f3d8000",
            "POST Code 0xB0 Port-ID 0x502c Bank_ID 6 Bank_Index 4 IERR source cpucore.108",
            "BIOS Version 3A09.D00 Microcode 0x2b000181 SVN 3 firmware 2.3.4-rc1",
            "2026-09-08T15:55:41.123Z cs17ca101ms0408 sol: boot stage 0x4f",
            "token: 0x1a2b3c4d5e6f", "pwd: /home/lab/run1", "bank=6 status=0x1 secretary meeting at 3",
            "Password policy requires 12 characters", "passes: 12 failures: 0", "key = value",
        ]
        for line in lines:
            self.assertEqual(redact_text(line), line, line)

    def test_partial_marker_is_untouched(self):
        marker = "### attachment 7:big.txt " + ac.marker(ac.REASON_FILE_CAP, 8000000, 45000000)
        self.assertEqual(redact_text(marker), marker)


class _Client:
    """Client double that, like a worst-case source, returns UNREDACTED text and record."""
    enabled = True
    enumeration_state = "SUCCESS"
    retrieval_operational_states = []
    _rctx = None
    base = "https://example.invalid"
    last_attachment_report = []

    def __init__(self, target):
        self._target = target

    async def get_article(self, hsd_id):
        return self._target

    async def list_attachments(self, hsd_id, tenant=""):
        return [{"id": "100", "name": "ok.txt"}, {"id": "200", "name": "big.txt"}]

    def attachment_ids(self, target):
        return []

    async def search_similar(self, symptoms, limit=8):
        return []

    async def fetch_attachment_text(self, target, attachments=None, **_):
        marker = ac.marker(ac.REASON_FILE_CAP, 8000000, 45000000)
        return (f"### attachment 100:ok.txt\nssh: root@node-1's password: {S_ATT}\n"
                "mce: [Hardware Error]: MCACOD 0x0402 MSCOD 0x4A00 Bank 6\n"
                f"### attachment 200:big.txt {marker}\nPassword: {S_ART}\nAuthorization: Bearer {S_ART}{S_ART}\n"
                f"passwd: {S_ART[:6]}")  # value cut by the transfer cap


def _canary_shaped_target():
    return {
        "id": "99000000777", "title": "[Cluster][GNR] hang", "family": "Birch Stream Platform", "status": "open",
        "description": f"Console: root@node-1's password: {S_DESC}\nMCA bank 6 status 0xBA0000004A000402",
        "full_text": f"TITLE: hang\nDESCRIPTION:\nroot@node-1's password: {S_DESC}\nCOMMENTS:\npassword: {S_COMMENT}",
        "comments": [f"login with password: {S_COMMENT}"],
        "comments_structured": [{"author": "poster", "ts": "1", "text": f"login with password: {S_COMMENT}"}],
        "raw": {"description": f"<b>root@node-1's password: {S_RAW}</b>",
                "comments": f"++++1 poster password = {S_RAW}", "tenant": "server_platf"},
    }


class TestCanaryShapedEndToEnd(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.log_records = []

        class _H(logging.Handler):
            def emit(self, record):
                cls.log_records.append(record.getMessage())

        cls.handler = _H(level=logging.DEBUG)
        logging.getLogger().addHandler(cls.handler)
        logging.getLogger().setLevel(logging.DEBUG)
        cls._orig_kb = analyzer.kb
        analyzer.kb = KBStore(os.path.join(cls.tmp.name, "kb.sqlite"))
        target = _canary_shaped_target()
        cls.result = asyncio.run(analyzer.analyze(
            "99000000777", "hang", target_override=target, preloaded_target=target,
            log_text=f"ssh: user@host password: {S_LOG}\nmce: MCACOD 0x0402 Bank 6",
            fetch_attachments=True, follow_transferred=False, client_override=_Client(target),
            persist_knowledge=True))

    @classmethod
    def tearDownClass(cls):
        logging.getLogger().removeHandler(cls.handler)
        analyzer.kb = cls._orig_kb
        cls.tmp.cleanup()

    def test_api_response_has_zero_sentinels(self):
        self.assertEqual(_count(json.dumps(self.result, default=str)), 0)

    def test_target_raw_and_artifact_content_are_sanitized(self):
        self.assertEqual(_count(json.dumps(self.result["target"]["raw"])), 0)
        for art in self.result["artifact_retrieval"]:
            self.assertEqual(_count(art.get("content") or ""), 0)
        self.assertIn(REDACTED, json.dumps(self.result["target"]["raw"]))

    def test_saved_run_json_and_reports_have_zero_sentinels(self):
        path = Path(self.tmp.name) / "run.json"
        path.write_text(json.dumps(self.result, default=str), encoding="utf-8")
        self.assertEqual(_count(path.read_text(encoding="utf-8")), 0)
        self.assertEqual(_count(self.result["report_markdown"]), 0)
        from app.report_html import render_structured_report_html
        self.assertEqual(_count(render_structured_report_html(self.result, title="t")), 0)
        self.assertEqual(_count(analyzer.build_hsd_comment(self.result)), 0)

    def test_knowledge_store_has_zero_sentinels(self):
        con = sqlite3.connect(os.path.join(self.tmp.name, "kb.sqlite"))
        dump = "\n".join(con.iterdump())
        con.close()
        self.assertEqual(_count(dump), 0)

    def test_logs_have_zero_sentinels(self):
        self.assertEqual(_count("\n".join(self.log_records)), 0)

    def test_partial_state_unchanged_by_redaction(self):
        cov = self.result["attachment_coverage"]
        self.assertTrue(cov["partial"])
        self.assertFalse(cov["retrieval_complete"])
        self.assertTrue(self.result["analysis_partial"])
        part = cov["partial_attachments"][0]
        self.assertEqual((part["bytes_retrieved"], part["reported_size"]), (8000000, 45000000))
        self.assertIn("PARTIAL_ATTACHMENT", self.result["report_markdown"])

    def test_analysis_utility_preserved(self):
        content = "\n".join(a.get("content") or "" for a in self.result["artifact_retrieval"])
        self.assertIn("root@node-1's password: " + REDACTED, content)
        self.assertIn("MCACOD 0x0402 MSCOD 0x4A00 Bank 6", content)


class TestPersistenceBoundaries(unittest.TestCase):

    def test_kb_upsert_redacts(self):
        with tempfile.TemporaryDirectory() as d:
            kb = KBStore(os.path.join(d, "kb.sqlite"))
            kb.upsert({"signature": {"family": "GNR", "unit": "CHA", "error_string": f"password: {S_DESC}"},
                       "root_cause": {"text": f"found password = {S_DESC}", "confidence": "hypothesis"},
                       "resolution": {"text": f"Authorization: Bearer {S_DESC}{S_DESC}"}})
            con = sqlite3.connect(os.path.join(d, "kb.sqlite"))
            dump = "\n".join(con.iterdump())
            con.close()
            self.assertEqual(_count(dump), 0)

    def test_bulk_learning_records_redact(self):
        from app import bulk_learning as bl
        with tempfile.TemporaryDirectory() as d:
            bl._append_namespace(Path(d), next(iter(bl._NAMESPACE_FILE)), {"note": f"password: {S_DESC}"})
            text = "".join(p.read_text(encoding="utf-8") for p in Path(d).rglob("*.jsonl"))
            self.assertEqual(_count(text), 0)
            self.assertIn(REDACTED, text)

    def test_bulk_job_state_redacts(self):
        from app.bulk_learning_jobs import BulkLearningJobManager
        with tempfile.TemporaryDirectory() as d:
            mgr = BulkLearningJobManager.__new__(BulkLearningJobManager)
            mgr._jobs = {"j1": {"id": "j1", "note": f"passwd: {S_DESC}"}}
            mgr._job_dir = lambda job_id: Path(d) / job_id
            mgr._persist("j1")
            self.assertEqual(_count((Path(d) / "j1" / "state.json").read_text(encoding="utf-8")), 0)

    def test_post_audit_redacts(self):
        from app import post_audit
        with tempfile.TemporaryDirectory() as d:
            src = Path(post_audit.__file__).read_text(encoding="utf-8")
            self.assertIn("redact_deep(event)", src)

    def test_report_files_redact(self):
        from app import main
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.object(main, "_OUTPUT_DIR", d):
            md, html = main._save_report("1", f"# r\npassword: {S_DESC}", None, owner_key="a" * 64)
            self.assertEqual(_count(Path(md).read_text(encoding="utf-8") + Path(html).read_text(encoding="utf-8")), 0)


class TestAttachmentRedaction(unittest.TestCase):

    def _client(self, data):
        c = HSDESClient.__new__(HSDESClient)
        c._reported_sizes = {}
        c.last_attachment_report = []

        async def dl(rid, max_bytes=None):
            return data[:max_bytes] if max_bytes else data

        c.download_binary = dl
        c.attachment_ids = lambda t: []
        return c

    def _fetch(self, data, **kw):
        c = self._client(data)
        text = asyncio.run(HSDESClient.fetch_attachment_text(c, {}, attachments=[{"id": "1", "name": "a.txt"}], **kw))
        return c, text

    def test_complete_attachment(self):
        c, text = self._fetch(f"line\nroot@n's password: {S_ATT}\n".encode())
        self.assertEqual(_count(text), 0)
        self.assertFalse(c.last_attachment_report[0]["partial"])

    def test_zip_member_binary_to_text(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("console.txt", f"user@h password: {S_ATT}\nMCACOD 0x0402\n")
        c, text = self._fetch(buf.getvalue())
        self.assertEqual(_count(text), 0)
        self.assertIn("MCACOD 0x0402", text)

    def test_large_capped_attachment_stays_partial_and_redacted(self):
        data = (b"x" * 40 + b"\n") * 20 + f"password: {S_ATT}\n".encode() + b"tail\n" * 500
        with unittest.mock.patch("app.hsdes_client.config.NEXUS_ATTACHMENT_MAX_FILE_BYTES", len(data) - 100):
            c, text = self._fetch(data)
        self.assertEqual(_count(text), 0)
        self.assertTrue(c.last_attachment_report[0]["partial"])
        self.assertEqual(len(ac.parse_partial_markers(text)), 1)

    def test_value_split_at_cap_boundary(self):
        head = b"filler line\n" * 5 + b"password: " + S_ATT.encode()
        cap = len(head) - 6  # the cap lands in the middle of the value
        with unittest.mock.patch("app.hsdes_client.config.NEXUS_ATTACHMENT_MAX_FILE_BYTES", cap):
            c, text = self._fetch(head + b" tail line\n" * 50)
        self.assertNotIn(S_ATT[:8], text)
        self.assertTrue(c.last_attachment_report[0]["partial"])

    def test_multiple_patterns_in_one_attachment(self):
        body = (f"password: {S_ATT}\nAuthorization: Bearer {S_ATT}{S_ATT}\nCookie: s={S_ATT}\n"
                f"https://u:{S_ATT}@h/x\n{_KB('')}\n{S_ATT}\n{_KE('')}\n")
        _, text = self._fetch(body.encode())
        self.assertEqual(_count(text), 0)

    def test_retrieve_artifact_redacts_even_for_a_non_redacting_client(self):
        rec = asyncio.run(retrieve_artifact("HSDES attachments", "1", client=_Client({}), target={},
                                            attachment_meta=[{"id": "100", "name": "ok.txt"}]))
        self.assertEqual(_count(rec["content"]), 0)
        self.assertTrue(rec["partial"])


class TestClientBoundary(unittest.TestCase):

    def test_normalize_redacts_raw_record(self):
        c = HSDESClient.__new__(HSDESClient)
        rec = {"title": "t", "description": f"<p>root@n's password: {S_RAW}</p>",
               "comments": f"++++123456 poster password = {S_RAW}", "tenant": "server_platf"}
        out = c._normalize("1", {"data": [rec]})
        self.assertEqual(_count(json.dumps(out)), 0)
        self.assertEqual(out["raw"]["tenant"], "server_platf")


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
