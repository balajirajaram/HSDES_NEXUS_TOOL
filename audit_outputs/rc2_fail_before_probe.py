"""Fail-before probe: render the P0-1 canary-shaped scenario with whichever `app` is on sys.path.

Usage (read-only against rc.1):  set PYTHONDONTWRITEBYTECODE=1; cd <rc1>; python <this file>
"""
import os
import sys
import tempfile

sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development",
                   "HSDES_WRITE_ENABLED": "false", "AUTOHSD_ALLOW_SSH_COLLECTION": "false",
                   "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app import analyzer as A  # noqa: E402

mc = {"status": None, "mcacod": None, "mscod": None, "bank": None, "bank_unit": "", "decode": "",
      "primary_bank_state": "PRIMARY_BANK_NOT_ESTABLISHED", "candidate_banks": ["0", "4", "6"]}
decoded = {"evidence": {"mc_status": mc, "sockets": ["1"]},
           "ierr_table": [{"socket": "1", "type": "IERR", "priority": "First",
                           "source_unit": "punit_unit_A", "address": "0x0", "note": "Ierr logged"}],
           "mca": {"count": 1, "uncorrected": True, "headline": "fatal", "summary_md": "fatal"}}
lf = {"lines_scanned": 1000, "signatures": [], "decoded": decoded}
target = {"id": "1", "title": "synthetic", "full_text": "crashdump attached."}
art = [{"source": "LOG_EXTRACTOR", "state": "DOWNLOAD_FAILED", "failure_category": "TLS_FAILURE"}]
md, _ = A._offline_report("1", "", "GNR", {"confidence": "None", "matches": [], "best_score": 0},
                          target, [], False, lf, [], 0, [], None, None, fetch_attempted=False,
                          artifact_retrieval=art)
va = A._md_section(md, "## Engineer Verdict Audit")
print("VERDICT:", A._md_line(va, "Verdict type"))
print("GATE   :", A._md_line(va, "Verdict gate") or "(no gate in this build)")
