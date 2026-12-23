"""Offline replay of the saved canary result through the CURRENT analyzer (no HSDES, no network)."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
os.environ.setdefault("PYTHON_DOTENV_DISABLED", "1")
os.environ.setdefault("NEXUS_RUNTIME_MODE", "development")
os.environ.setdefault("HSDES_WRITE_ENABLED", "false")
os.environ.setdefault("AUTOHSD_ALLOW_SSH_COLLECTION", "false")
import tempfile
os.environ.setdefault("KB_DB_PATH", os.path.join(tempfile.mkdtemp(), "kb.sqlite"))

from app import analyzer  # noqa: E402

path = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data", "runs", "canary_16031734105.json")
d = json.load(open(path, encoding="utf-8"))
mode = sys.argv[1] if len(sys.argv) > 1 else "as_saved"
art = d["artifact_retrieval"]
if mode == "no_retrieval_flags":
    art = [a for a in art if a.get("source") == "HSDES attachments"]
md, _ = analyzer._offline_report(
    str(d["target"].get("id") or "16031734105"), "", d["platform"], d["kb_recall"], d["target"],
    d["similar"], d["hsdes_enabled"], d["log_findings"], d["attachments"], d["attachments_fetched"],
    d["attachment_files"], d["comment_findings"], d["transferred_sync"], fetch_attempted=True,
    artifact_retrieval=art)
sec = analyzer._md_section(md, "## Engineer Verdict Audit")
print("MODE", mode)
print(sec[:1200])
sc = analyzer._md_section(md, "## RCA Scorecard")
print(sc[:400])
print(analyzer._md_section(md, "## Ownership Evidence Ladder")[:900])
