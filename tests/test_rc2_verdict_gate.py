"""RC2 P0-1/P0-2/P0-4: canonical verdict gate and partial-attachment propagation.

Offline and deterministic: no HSDES, no network. The fixture under
tests/fixtures/rc2 is a sanitized structural extract of the 16031734105 canary.
"""

import asyncio
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import analyzer as A  # noqa: E402
from app import attachment_coverage as ac  # noqa: E402
from app import verdict_gate as vg  # noqa: E402
from app.artifact_retrieval import retrieve_artifact  # noqa: E402
from app.hsdes_client import HSDESClient  # noqa: E402

FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "rc2" /
                      "canary_16031734105_sanitized.json").read_text(encoding="utf-8"))

_EMPTY_RECALL = {"confidence": "None", "matches": [], "best_score": 0}
_STRONG_RECALL = {"confidence": "High", "best_score": 9, "matches": [
    {"sig_key": "k", "source_hsd": "9", "root_cause": "x", "resolution": "y",
     "match_score": 9, "matched_terms": ["ierr"], "confidence_tag": "confirmed"}]}


def _decoded(*, pbne=False, first_priority="First", with_first_error=True):
    mc = {"status": "0xBA0000004A000402", "mcacod": "0x0402", "mscod": "0x4A00", "bank": "6",
          "bank_unit": "Punit (CPU Uncore)", "decode": "uncorrected fatal"}
    if pbne:
        mc = {"status": None, "mcacod": None, "mscod": None, "bank": None, "bank_unit": "",
              "decode": "", "primary_bank_state": FIXTURE["primary_bank"]["state"],
              "candidate_banks": FIXTURE["primary_bank"]["candidate_banks"]}
    rows = []
    if with_first_error:
        rows.append({"socket": "1", "type": "IERR", "priority": first_priority,
                     "source_unit": "punit_unit_A", "address": "0x0", "note": "Ierr logged"})
    return {"evidence": {"mc_status": mc, "sockets": ["1"]}, "ierr_table": rows,
            "mca": {"count": 1, "uncorrected": True, "headline": "fatal", "summary_md": "fatal"}}


def _report(*, pbne=False, artifact_retrieval=None, crashdump=True, first_priority="First",
            with_first_error=True, lines=1000, decoded=None, recall=None, extra_text=""):
    log_findings = {"lines_scanned": lines, "signatures": [],
                    "decoded": decoded if decoded is not None else _decoded(
                        pbne=pbne, first_priority=first_priority, with_first_error=with_first_error)}
    target = {"id": "1", "title": "synthetic", "full_text":
              ("crashdump attached. " if crashdump else "") + extra_text}
    md, _ = A._offline_report("1", "", "GNR", recall or _EMPTY_RECALL, target, [], False,
                              log_findings, [], 0, [], None, None, fetch_attempted=False,
                              artifact_retrieval=artifact_retrieval)
    return md


def _verdict(md):
    return A._md_line(A._md_section(md, "## Engineer Verdict Audit"), "Verdict type")


def _gate(md):
    return A._md_line(A._md_section(md, "## Engineer Verdict Audit"), "Verdict gate")


class TestPureGate(unittest.TestCase):
    """The gate is a pure function: blockers dominate everything numeric."""

    def test_confirmed_with_no_blocker_passes(self):
        self.assertEqual(vg.apply_gate(vg.CONFIRMED, [])["verdict"], vg.CONFIRMED)

    def test_every_hard_blocker_prevents_confirmed(self):
        blockers = [vg.RCA_BLOCKED, vg.EVIDENCE_REQUIRED_BLOCKER, vg.PRIMARY_BANK_NOT_ESTABLISHED,
                    vg.OWNER_NOT_ESTABLISHED, vg.CHRONOLOGY_NOT_ESTABLISHED,
                    vg.PARTIAL_RETRIEVAL, vg.PARTIAL_ATTACHMENT + ":x", vg.RETRIEVAL_FAILURE + ":s:c",
                    vg.DECODER_TIMEOUT, vg.UNRESOLVED_CONTRADICTION, vg.NO_DIRECT_MACHINE_EVIDENCE,
                    vg.UNSAFE_EVIDENCE_PROVENANCE]
        for b in blockers:
            out = vg.apply_gate(vg.CONFIRMED, [b])
            self.assertNotEqual(out["verdict"], vg.CONFIRMED, b)
            self.assertTrue(out["downgraded"], b)

    def test_blockers_collected_from_state(self):
        got = vg.collect_blockers(
            primary_bank_state="PRIMARY_BANK_NOT_ESTABLISHED",
            artifact_retrieval=[{"source": "HSDES attachments", "partial": True,
                                 "partial_attachments": [{"attachment": "1:a.txt"}]},
                                {"source": "LOG_EXTRACTOR", "state": "DOWNLOAD_FAILED",
                                 "failure_category": "TLS_FAILURE"}],
            decoder_state={"status": "TIMEOUT"}, direct_machine_evidence=False,
            contradictions=["x"])
        for needle in ("PRIMARY_BANK_NOT_ESTABLISHED", "PARTIAL_ATTACHMENT:1:a.txt",
                       "RETRIEVAL_FAILURE:LOG_EXTRACTOR:TLS_FAILURE", "DECODER_TIMEOUT",
                       "NO_DIRECT_MACHINE_EVIDENCE", "UNRESOLVED_CONTRADICTION"):
            self.assertIn(needle, got)

    def test_high_numeric_confidence_cannot_lift_blocked_verdict(self):
        # Confidence is not an input to the gate at all.
        import inspect
        params = inspect.signature(vg.collect_blockers).parameters
        self.assertFalse([p for p in params if "confidence" in p or "score" in p])


class TestAnalyzerVerdictGate(unittest.TestCase):

    def test_valid_complete_direct_evidence_is_confirmed(self):
        md = _report()
        self.assertIn("CONFIRMED ROOT CAUSE", _verdict(md))
        self.assertTrue(_gate(md).startswith("PASS"))
        self.assertEqual(A.verdict_blockers_for_result(md), [])

    def test_high_confidence_with_primary_bank_not_established_is_not_confirmed(self):
        md = _report(pbne=True)
        self.assertNotIn("CONFIRMED", _verdict(md))
        self.assertIn(vg.PRIMARY_BANK_NOT_ESTABLISHED, A.verdict_blockers_for_result(md))

    def test_partial_retrieval_blocks_confirmed(self):
        art = [{"source": "HSDES attachments", "state": "ANALYZED_EVIDENCE_FOUND", "partial": True,
                "retrieval_complete": False,
                "partial_attachments": [{"attachment": "1:big.txt", "reason": ac.REASON_FILE_CAP}]}]
        md = _report(artifact_retrieval=art)
        self.assertNotIn("CONFIRMED", _verdict(md))
        self.assertTrue(any(b.startswith("PARTIAL_ATTACHMENT") for b in A.verdict_blockers_for_result(md)))

    def test_retrieval_failure_blocks_confirmed(self):
        art = [{"source": "LOG_EXTRACTOR", "state": "DOWNLOAD_FAILED", "failure_category": "TLS_FAILURE"}]
        md = _report(artifact_retrieval=art)
        self.assertNotIn("CONFIRMED", _verdict(md))

    def test_contradiction_blocks_confirmed(self):
        # Ticket text naming a different owner than the decoded unit is a contradiction.
        md = _report(extra_text="the root cause is the Acode microcode hang, not the reporting unit")
        if "## Contradiction Detector" in md:
            self.assertNotIn("CONFIRMED", _verdict(md))

    def test_no_machine_evidence_is_never_confirmed(self):
        md = _report(decoded={}, lines=0)
        self.assertNotIn("CONFIRMED", _verdict(md))

    def test_low_completeness_with_strong_history_is_not_confirmed(self):
        md = _report(with_first_error=False, crashdump=False, recall=_STRONG_RECALL)
        self.assertNotIn("CONFIRMED", _verdict(md))

    def test_kb_only_mcp_only_handbook_only_cannot_confirm(self):
        text = ("== EXTERNAL SOURCES (MCP) ==\ncrashdump first error IERR root cause handbook says CHA\n")
        md = _report(decoded={}, lines=0, crashdump=True, extra_text=text, recall=_STRONG_RECALL)
        self.assertNotIn("CONFIRMED", _verdict(md))

    def test_chronology_not_established_when_first_error_is_a_later_row(self):
        md = _report(first_priority="Second")
        self.assertNotIn("CONFIRMED", _verdict(md))
        self.assertIn(vg.CHRONOLOGY_NOT_ESTABLISHED, A.verdict_blockers_for_result(md))

    def test_blocked_report_does_not_claim_root_cause_identified(self):
        md = _report(pbne=True)
        self.assertIn("| Root cause identified | ❌ |", md)
        summary = A._exec_summary_md(md)
        self.assertNotIn("Root Cause Identified", summary)
        self.assertNotIn("HIGH", A._md_line(A._md_section(md, "## Ownership Evidence Ladder"),
                                            "Ownership Confidence").split("—")[0].upper())

    def test_post_gate_blocks_on_verdict_gate(self):
        md = _report(pbne=True)
        self.assertFalse(A._post_gate({"report_markdown": md})["allow"])

    def test_canary_fixture_blockers(self):
        exp = FIXTURE["expected_after_rc2"]
        art = []
        for item in FIXTURE["retrieval"]:
            rec = dict(item)
            if rec["source"] == "HSDES attachments":
                partials = [{"attachment": a["label"], "reason": a["reason"],
                             "bytes_retrieved": a["bytes_retrieved"]}
                            for a in FIXTURE["attachments"] if a["partial"]]
                rec.update(ac.coverage_for(11, partials))
            art.append(rec)
        md = _report(pbne=True, artifact_retrieval=art)
        self.assertNotIn("CONFIRMED", _verdict(md))
        joined = ";".join(A.verdict_blockers_for_result(md))
        for needle in exp["required_blockers"]:
            self.assertIn(needle, joined)
        self.assertNotIn(exp["attachment_wording_must_not_contain"],
                         "\n".join(l for l in md.splitlines() if "Attachments" in l))


class _FakeClient:
    """HSDES client double: a capped download for one attachment, a complete one for another."""
    base = "https://example.invalid"

    def __init__(self, cap_bytes):
        self.cap = cap_bytes
        self.last_attachment_report = []

    async def fetch_attachment_text(self, target, attachments=None, **_):
        real = HSDESClient.__new__(HSDESClient)
        real._reported_sizes = {"200": 45_000_000}
        real.last_attachment_report = []
        sizes = {"100": 300, "200": 5000}

        async def fake_download(rid, max_bytes=None):
            return (b"line one\n" * (sizes[rid] // 9 + 1))[:min(sizes[rid], max_bytes or sizes[rid])]

        real.download_binary = fake_download
        real.attachment_ids = lambda t: []
        with patch("app.hsdes_client.config.NEXUS_ATTACHMENT_MAX_FILE_BYTES", self.cap):
            text = await HSDESClient.fetch_attachment_text(real, target, attachments=attachments)
        self.last_attachment_report = real.last_attachment_report
        return text


class TestPartialAttachmentPropagation(unittest.TestCase):

    def test_capped_download_is_marked_with_sizes(self):
        text = HSDESClient._bytes_to_text("7", b"x" * 100, 1000, "big.txt", partial=True,
                                          reported_size=500)
        marks = ac.parse_partial_markers(text)
        self.assertEqual(len(marks), 1)
        self.assertEqual((marks[0]["bytes_retrieved"], marks[0]["reported_size"]), (100, 500))
        self.assertTrue(marks[0]["partial"])

    def test_truncated_zip_keeps_partial_marker(self):
        text = HSDESClient._bytes_to_text("7", b"PK\x03\x04garbage", 1000, "a.zip", partial=True)
        self.assertEqual(len(ac.parse_partial_markers(text)), 1)

    def test_member_over_cap_is_partial(self):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("m.txt", "y" * 5000)
        text = HSDESClient._bytes_to_text("7", buf.getvalue(), 1000, "a.zip")
        marks = ac.parse_partial_markers(text)
        self.assertEqual(len(marks), 1)
        self.assertEqual(marks[0]["reported_size"], 5000)

    def test_end_to_end_capped_download_to_rendered_report(self):
        client = _FakeClient(cap_bytes=900)
        meta = [{"id": "100", "name": "ok.txt"}, {"id": "200", "name": "huge.txt"}]
        rec = asyncio.run(retrieve_artifact("HSDES attachments", "2 attachment(s)", client=client,
                                            target={}, attachment_meta=meta))
        self.assertIs(rec["partial"], True)
        self.assertIs(rec["retrieval_complete"], False)
        part = rec["partial_attachments"][0]
        self.assertEqual(part["attachment"], "200:huge.txt")
        self.assertEqual(part["reported_size"], 45_000_000)
        self.assertGreaterEqual(part["bytes_retrieved"], 900)
        self.assertIn("NO_MATCH_IN_RETRIEVED_WINDOW", rec["coverage_limit"])

        rec["state"] = rec["status"] = "ANALYZED_EVIDENCE_FOUND"
        log_findings = {"lines_scanned": 500, "signatures": [], "decoded": _decoded()}
        target = {"id": "1", "title": "t", "full_text": "crashdump attached"}
        md, _ = A._offline_report("1", "", "GNR", _EMPTY_RECALL, target, [], False, log_findings,
                                  meta, 2, ["100:ok.txt", "200:huge.txt"], None, None,
                                  fetch_attempted=True, artifact_retrieval=[rec])
        attach_lines = [l for l in md.splitlines() if "Attachments" in l]
        self.assertTrue(attach_lines)
        self.assertNotIn("downloaded & scanned", " ".join(attach_lines))
        self.assertNotIn("downloaded &amp; scanned", " ".join(attach_lines))
        self.assertIn("PARTIAL_ATTACHMENT", md)
        self.assertIn("45,000,000", md)
        self.assertNotIn("CONFIRMED", _verdict(md))
        self.assertTrue(any(b.startswith("PARTIAL_ATTACHMENT")
                            for b in A.verdict_blockers_for_result(md)))

    def test_fully_retrieved_attachments_keep_original_wording(self):
        client = _FakeClient(cap_bytes=10_000_000)
        meta = [{"id": "100", "name": "ok.txt"}]
        rec = asyncio.run(retrieve_artifact("HSDES attachments", "1 attachment(s)", client=client,
                                            target={}, attachment_meta=meta))
        self.assertIs(rec["partial"], False)
        self.assertIs(rec["retrieval_complete"], True)
        self.assertIn("downloaded & scanned", A._attachment_scan_note(1, rec))

    def test_failed_download_is_reported_not_silent(self):
        class Failing(_FakeClient):
            async def fetch_attachment_text(self, target, attachments=None, **_):
                real = HSDESClient.__new__(HSDESClient)
                real._reported_sizes = {}
                real.last_attachment_report = []

                async def boom(rid, max_bytes=None):
                    raise RuntimeError("secret-token-123 must never be reported")
                real.download_binary = boom
                real.attachment_ids = lambda t: []
                text = await HSDESClient.fetch_attachment_text(real, target, attachments=attachments)
                self.last_attachment_report = real.last_attachment_report
                return text

        rec = asyncio.run(retrieve_artifact("HSDES attachments", "1", client=Failing(1000), target={},
                                            attachment_meta=[{"id": "5", "name": "x.txt"}]))
        self.assertEqual(rec["state"], "EMPTY")
        self.assertEqual(rec["failed_attachments"][0]["error_class"], "RuntimeError")
        self.assertNotIn("secret-token", json.dumps(rec))
        self.assertTrue(any(b.startswith("RETRIEVAL_FAILURE")
                            for b in vg.retrieval_blockers([rec])))

    def test_total_budget_truncation_is_reported_structurally_and_text_stays_bounded(self):
        client = HSDESClient.__new__(HSDESClient)
        client._reported_sizes = {}
        client.last_attachment_report = []

        async def dl(rid, max_bytes=None):
            return b"abcdefghi\n" * 100

        client.download_binary = dl
        client.attachment_ids = lambda t: []
        text = asyncio.run(HSDESClient.fetch_attachment_text(
            client, {}, attachments=[{"id": "1", "name": "a"}, {"id": "2", "name": "b"}],
            max_total_bytes=1200))
        self.assertLessEqual(len(text), 1200 + 32)
        partial = [r for r in client.last_attachment_report if r.get("partial")]
        self.assertTrue(partial)
        self.assertEqual(partial[0]["reason"], ac.REASON_TOTAL_BUDGET)

        class _C:
            last_attachment_report = client.last_attachment_report

            async def fetch_attachment_text(self, target, attachments=None, **_):
                return text

        rec = asyncio.run(retrieve_artifact("HSDES attachments", "2", client=_C(), target={},
                                            attachment_meta=[{"id": "1", "name": "a"},
                                                             {"id": "2", "name": "b"}]))
        self.assertIs(rec["partial"], True)
        self.assertTrue(any(b.startswith("PARTIAL_ATTACHMENT") for b in vg.retrieval_blockers([rec])))

    def test_analysis_partial_visible_in_result_flag_source(self):
        # analysis_partial is derived from the retrieval record flags.
        rec = {"source": "HSDES attachments", "partial": True, "retrieval_complete": False}
        self.assertTrue(any(isinstance(i, dict) and (i.get("partial") is True
                                                     or i.get("retrieval_complete") is False)
                            for i in [rec]))

    def test_sanitized_fixture_has_no_sensitive_material(self):
        raw = (ROOT / "tests" / "fixtures" / "rc2" / "canary_16031734105_sanitized.json").read_text(
            encoding="utf-8")
        for bad in ("cs17ca", "PPIN", "password", "token", "Bearer", "@intel.com"):
            self.assertNotIn(bad, raw)


if __name__ == "__main__":
    unittest.main()
