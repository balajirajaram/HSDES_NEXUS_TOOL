"""Fix-validation report for a set of runs (batch/compare entrypoint).

Ties the three fabric engines into one debug-engineer read for a fix-validation
HSD that ships several log sets (knob / topology / SKU sweeps):

  fabric_scope  -> per-run coherence-fabric verdict
  multi_run     -> cross-run comparison + knob-effect
  fix_validation-> original-mechanism vs current-mechanism four-way call

Point it at a folder of extracted runs (each run = a sub-folder with a
``pysv_log`` and/or a ``reg-CHA structure occupancy.log``); tags (sku / knob /
topology) are parsed from the folder name. The original mechanism is either
passed in or inferred from the linked bug's text.

Usage:
    python -m app.fabric_report <logs_dir> [--original-mechanism UPI_CREDIT_STARVATION]
                                           [--fix-present | --fix-absent]

Pure / deterministic; no LLM, no network.
"""

import argparse
import os
import re
import sys
from typing import Any, Dict, List, Optional

from .decoders import fabric_scope
from . import multi_run, fix_validation

# Keyword -> fabric mechanism, for inferring the ORIGINAL bug's mechanism from the
# linked ticket text when it is not passed explicitly.
_MECH_CUES = [
    (r"credit\s+starvation|tx[_ ]?crd|ktilll|vn0[_ ]?rsp|vna\b", "UPI_CREDIT_STARVATION"),
    (r"cha|tor\b|coherence|congest|backpressure|slowness", "COHERENCE_FABRIC_CONGESTION"),
    (r"mca|machine\s*check|mcacod|mscod|ierr|caterr", "MACHINE_CHECK_PRESENT"),
]


def infer_mechanism_from_text(text: str) -> Optional[str]:
    """Best-effort ORIGINAL mechanism from a ticket's description/comments."""
    t = (text or "").lower()
    for pat, mech in _MECH_CUES:
        if re.search(pat, t):
            return mech
    return None


def _tags_from_name(name: str) -> Dict[str, str]:
    """Parse sku / knob / topology from a run folder name."""
    tags: Dict[str, str] = {}
    m = re.search(r"(\d{1,2}C)(?![A-Za-z])", name)
    if m:
        tags["sku"] = m.group(1)
    m = re.search(r"CreditSelectionEn[-_ ]?(\w+)", name, re.I)
    if m:
        tags["knob"] = m.group(1)
    m = re.search(r"(\d-\d)", name)
    if m:
        tags["topo"] = m.group(1)
    return tags


def _read_run_text(run_dir: str, max_bytes: int = 8_000_000) -> str:
    """Concatenate the fabric-relevant files under a run folder."""
    parts: List[str] = []
    wanted = ("pysv_log", "reg-cha structure occupancy.log", "reg-mca.log")
    for base, _dirs, files in os.walk(run_dir):
        for fn in files:
            if fn.lower() in wanted or fn.lower().startswith("pysv_log"):
                try:
                    with open(os.path.join(base, fn), encoding="utf-8", errors="ignore") as f:
                        parts.append(f.read(max_bytes))
                except Exception:
                    continue
    return "\n".join(parts)


def build_runs_from_dir(logs_dir: str) -> List[Dict[str, Any]]:
    """One run per immediate sub-folder that contains fabric evidence."""
    runs: List[Dict[str, Any]] = []
    if not os.path.isdir(logs_dir):
        return runs
    for entry in sorted(os.listdir(logs_dir)):
        run_dir = os.path.join(logs_dir, entry)
        if not os.path.isdir(run_dir):
            continue
        text = _read_run_text(run_dir)
        if not text.strip():
            continue
        fab = fabric_scope.assess(text)
        if not fab or not fab.get("present"):
            continue
        runs.append({"label": entry, "tags": _tags_from_name(entry), "fabric": fab})
    return runs


def analyze_runs(runs: List[Dict[str, Any]],
                 original_mechanism: Optional[str] = None,
                 fix_present: Optional[bool] = None,
                 reproduced: bool = True) -> Dict[str, Any]:
    """Combine per-run fabric, cross-run comparison, and the fix-validation call."""
    comparison = multi_run.compare_fabric_runs(runs)
    fv = None
    if original_mechanism and runs:
        # Adjudicate against the worst (most-congested) run's mechanism.
        worst = max(runs, key=lambda r: (r.get("fabric") or {})
                    .get("cha_occupancy", {}).get("peak_occ", 0))
        fv = fix_validation.classify_fix_validation(
            original_mechanism, worst.get("fabric"), fix_present, reproduced)
    return {"runs": runs, "comparison": comparison, "fix_validation": fv}


def render(result: Dict[str, Any]) -> str:
    """Full markdown: fix-validation verdict -> comparison -> per-run fabric."""
    L: List[str] = []
    if result.get("fix_validation"):
        L += fix_validation.render_fix_validation(result["fix_validation"])
    if result.get("comparison"):
        L += multi_run.render_comparison(result["comparison"])
    for r in result.get("runs", []):
        fab = r.get("fabric") or {}
        L.append(f"### {r.get('label','run')}")
        L.append("")
        L.append(f"**Read:** {fab.get('headline','')}")
        for line in fab.get("narrative", []):
            L.append(f"- {line}")
        L.append("")
    return "\n".join(L)


def _main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Fabric fix-validation report over a runs folder.")
    ap.add_argument("logs_dir", help="Folder whose sub-folders are individual runs.")
    ap.add_argument("--original-mechanism", default="",
                    help="Original bug mechanism (e.g. UPI_CREDIT_STARVATION). "
                         "If omitted, the fix-validation verdict is skipped.")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--fix-present", action="store_true", help="Fix confirmed in the failing build.")
    g.add_argument("--fix-absent", action="store_true", help="Fix confirmed NOT present.")
    args = ap.parse_args()

    runs = build_runs_from_dir(args.logs_dir)
    if not runs:
        print(f"No runs with fabric evidence found under: {args.logs_dir}")
        return
    fix_present = True if args.fix_present else (False if args.fix_absent else None)
    result = analyze_runs(runs, args.original_mechanism or None, fix_present)
    print(render(result))


if __name__ == "__main__":
    _main()
