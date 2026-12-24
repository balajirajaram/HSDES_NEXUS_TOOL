"""Analyzer-level feature matrix: prove router ON never changes RCA semantics.

Read-only. Runs analyze() offline on a fixed evidence sample across 5 flag
configurations and compares the RCA-relevant fields. Writes
audit_outputs/NEXUS_ANALYZER_FEATURE_MATRIX.csv.
"""
import asyncio
import csv
from pathlib import Path

from app import analyzer
from app.config import Config

_TARGET = {
    "title": "MCA machine check on GNR",
    "full_text": "Machine Check MCA bank 20 MCACOD 0x90 UPI TOR timeout; crashdump attached",
    "description": "", "comments_structured": [], "raw": {
        "attachments": [{"filename": "node0_crashdump.tar.gz"}]}, "family": "GNR",
}
_LOG = "Machine Check MCA bank 20 status 0x9000000000000090 UPI TOR timeout fatal; POST 0x3A"

_FLAGS = ["NEXUS_ENABLE_TARGETED_LOG_SEARCH", "NEXUS_ENABLE_EXTERNAL_CRASH_PARSER",
          "NEXUS_ENABLE_MCA_SPECIALIST", "NEXUS_ENABLE_BIOS_POST_DECODER",
          "NEXUS_ENABLE_HANDBOOK_GUIDANCE"]

_CONFIGS = [
    ("A_ALL_OFF", False, []),
    ("B_TARGETED_SEARCH", True, ["NEXUS_ENABLE_TARGETED_LOG_SEARCH"]),
    ("C_CRASH_PARSER", True, ["NEXUS_ENABLE_EXTERNAL_CRASH_PARSER"]),
    ("D_HANDBOOK", True, ["NEXUS_ENABLE_HANDBOOK_GUIDANCE"]),
    ("E_VALIDATED_ON", True, ["NEXUS_ENABLE_TARGETED_LOG_SEARCH",
                              "NEXUS_ENABLE_EXTERNAL_CRASH_PARSER",
                              "NEXUS_ENABLE_MCA_SPECIALIST",
                              "NEXUS_ENABLE_HANDBOOK_GUIDANCE"]),
]


def _reset():
    Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = False
    for f in _FLAGS:
        setattr(Config, f, False)


def _fields(result):
    try:
        canon = analyzer.resolve_canonical_rca(result)
    except Exception:
        canon = {}
    rca = result.get("root_cause") or {}
    plan = result.get("autonomous_capability_plan")
    return {
        "verdict": canon.get("verdict") or result.get("verdict") or "",
        "owner": canon.get("owner") or rca.get("owner") or "",
        "confidence": str(canon.get("confidence") if canon.get("confidence") is not None
                          else rca.get("confidence") or ""),
        "mechanism": (canon.get("mechanism") or rca.get("mechanism") or "")[:40],
        "plan_present": plan is not None,
        "plan_completion": (plan or {}).get("completion", "n/a"),
        "merged_evidence": len((plan or {}).get("merged_evidence", [])),
    }


def main():
    rows = []
    baseline = None
    for name, master, on in _CONFIGS:
        _reset()
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = master
        for f in on:
            setattr(Config, f, True)
        result = asyncio.run(analyzer.analyze(
            "15000000097", "mca failure", target_override=dict(_TARGET),
            offline_mode=True, log_text=_LOG))
        f = _fields(result)
        f["config"] = name
        if baseline is None:
            baseline = f
        f["rca_semantics_match_baseline"] = all(
            f[k] == baseline[k] for k in ("verdict", "owner", "confidence", "mechanism"))
        rows.append(f)
    _reset()

    cols = ["config", "verdict", "owner", "confidence", "mechanism",
            "plan_present", "plan_completion", "merged_evidence",
            "rca_semantics_match_baseline"]
    out = Path("audit_outputs")
    out.mkdir(exist_ok=True)
    with open(out / "NEXUS_ANALYZER_FEATURE_MATRIX.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows({k: r[k] for k in cols} for r in rows)
    for r in rows:
        print(r["config"], "verdict=", r["verdict"] or "-", "owner=", r["owner"] or "-",
              "conf=", r["confidence"] or "-", "match=", r["rca_semantics_match_baseline"],
              "plan=", r["plan_completion"])


if __name__ == "__main__":
    main()
