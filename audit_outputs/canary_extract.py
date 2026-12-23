"""Offline extraction of one canary result into a compact, secret-free record. Reads only the saved raw JSON."""
import json
import re
import sys
from pathlib import Path

hsd = sys.argv[1]
data_root = Path(sys.argv[2])
raw = json.loads((data_root / "runs" / f"canary_{hsd}.json").read_text(encoding="utf-8"))
rc_root = Path(sys.argv[3]) if len(sys.argv) > 3 else None
if rc_root:
    sys.path.insert(0, str(rc_root))
    import os
    os.environ.setdefault("NEXUS_RUNTIME_MODE", "development")
    os.environ.setdefault("SESSION_SECRET", "offline-extract-synthetic-secret-0000000000")
    os.environ.setdefault("PYTHON_DOTENV_DISABLED", "1")
    os.environ.setdefault("NEXUS_HSDES_CA_BUNDLE", "")
lf = raw.get("log_findings") or {}
dec = lf.get("decoded") or {}
ev = dec.get("evidence") or {}
tgt = raw.get("target") or {}


def short(v, n=160):
    s = json.dumps(v, default=str) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + "..."


out = {
    "top_level_types": {k: type(v).__name__ for k, v in raw.items() if k != "report_markdown"},
    "platform": raw.get("platform"), "family": raw.get("family"),
    "target_keys": sorted(tgt.keys())[:40],
    "target_status": tgt.get("status"), "target_title_chars": len(str(tgt.get("title") or "")),
    "attachments": raw.get("attachments"), "attachments_fetched": raw.get("attachments_fetched"),
    "analysis_partial": raw.get("analysis_partial"),
    "attachment_enumeration_state": raw.get("attachment_enumeration_state"),
    "artifact_retrieval": short(raw.get("artifact_retrieval"), 600),
    "retrieval_operational_states": raw.get("retrieval_operational_states"),
    "retrieval_source_count": raw.get("retrieval_source_count"),
    "attachment_files_sample": short(raw.get("attachment_files"), 800),
    "log_findings_keys": sorted(lf.keys()),
    "lines_scanned": lf.get("lines_scanned"),
    "decoded_keys": sorted(dec.keys()),
    "evidence_keys": sorted(ev.keys()),
    "mc_status": ev.get("mc_status"), "mca_banks": ev.get("mca_banks"),
    "primary_bank_state": ev.get("primary_bank_state"), "bank_map_state": ev.get("bank_map_state"),
    "bank_units": ev.get("bank_units"), "sockets": ev.get("sockets"),
    "ierr_table": dec.get("ierr_table"),
    "mca_record_count": len(ev.get("mca_records") or []),
    "timeline_len": len(lf.get("timeline") or []),
    "kb_recall": short(raw.get("kb_recall"), 300), "similar_n": len(raw.get("similar") or []),
    "reference_hsds_used": raw.get("reference_hsds_used"), "history_mode": raw.get("history_mode"),
    "llm_used": raw.get("llm_used"), "mode": raw.get("mode"),
    "process_isolation": short(raw.get("process_isolation"), 200),
    "routing_decision": short(raw.get("routing_decision"), 300),
}
print(json.dumps(out, indent=1, default=str)[:9000])
