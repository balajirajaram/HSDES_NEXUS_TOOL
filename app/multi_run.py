"""Multi-run comparison for coherence-fabric evidence.

A single log set proves what one config did; the *root-cause lever* usually only
shows up when several runs are compared side by side (e.g. does enabling a fix
change the signature? is one topology worse?). This module takes N runs' fabric
assessments (from ``app.decoders.fabric_scope.assess``) and produces the
cross-run read a debug engineer would write.

Pure / deterministic; no LLM.
"""

from typing import Any, Dict, List, Optional

from .decoders import fabric_scope


def _row(label: str, tags: Dict[str, str], fab: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    fab = fab or {}
    cha = fab.get("cha_occupancy") or {}
    upi = fab.get("upi_credits") or {}
    mca = fab.get("mca_dump") or {}
    return {
        "label": label,
        "tags": tags or {},
        "verdict": fab.get("verdict") or "INSUFFICIENT",
        "peak_occ": cha.get("peak_occ", 0),
        "peak_cha": cha.get("peak_cha", ""),
        "max_latency": cha.get("max_latency", 0.0),
        "upi_depleted": upi.get("depleted", 0),
        "upi_active": upi.get("active", 0),
        "valid_mca": mca.get("valid_mca", 0),
    }


def compare_fabric_runs(runs: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Compare N runs. Each run: ``{label, tags?, fabric?|text?}``.

    ``tags`` is an optional dimension map (e.g. {"sku": "8C", "knob": "Enable",
    "topology": "0-1"}) used for knob-effect analysis. Returns None if <2 runs
    have fabric evidence.
    """
    rows: List[Dict[str, Any]] = []
    for r in runs or []:
        fab = r.get("fabric")
        if fab is None and r.get("text"):
            fab = fabric_scope.assess(r["text"])
        if not fab or not fab.get("present"):
            continue
        rows.append(_row(r.get("label", f"run{len(rows)+1}"), r.get("tags") or {}, fab))
    if len(rows) < 2:
        return None

    verdicts = {r["verdict"] for r in rows}
    all_same = len(verdicts) == 1
    worst = max(rows, key=lambda r: r["peak_occ"])

    # Knob-effect: for each tag dimension, does the verdict change across values?
    knob_effects: List[Dict[str, Any]] = []
    dims = {k for r in rows for k in r["tags"]}
    for dim in sorted(dims):
        by_val: Dict[str, set] = {}
        for r in rows:
            v = r["tags"].get(dim)
            if v is None:
                continue
            by_val.setdefault(v, set()).add(r["verdict"])
        if len(by_val) < 2:
            continue
        val_verdicts = {v: sorted(s) for v, s in by_val.items()}
        changes = len({tuple(s) for s in val_verdicts.values()}) > 1
        knob_effects.append({"dimension": dim, "values": val_verdicts,
                             "changes_verdict": changes})

    narrative: List[str] = []
    if all_same:
        narrative.append(
            f"All {len(rows)} runs show the same signature "
            f"({next(iter(verdicts))}) — the failure is consistent across configs.")
    else:
        narrative.append(
            f"Runs disagree: {', '.join(sorted(verdicts))} — signature is "
            "config-dependent.")
    for ke in knob_effects:
        if not ke["changes_verdict"]:
            vals = " / ".join(ke["values"])
            narrative.append(
                f"`{ke['dimension']}` ({vals}) does not change the verdict — "
                "toggling it neither prevents nor changes the failure.")
        else:
            narrative.append(
                f"`{ke['dimension']}` changes the verdict: "
                + "; ".join(f"{v}={','.join(s)}" for v, s in ke["values"].items()) + ".")
    narrative.append(
        f"Worst config: {worst['label']} (peak TOR occ {worst['peak_occ']:,} on "
        f"{worst['peak_cha']}).")

    return {
        "rows": rows, "all_same_verdict": all_same,
        "verdict": next(iter(verdicts)) if all_same else "MIXED",
        "worst": {"label": worst["label"], "peak_occ": worst["peak_occ"]},
        "knob_effects": knob_effects, "narrative": narrative,
    }


def render_comparison(cmp: Optional[Dict[str, Any]]) -> List[str]:
    """Markdown lines for a multi-run comparison (engineer voice)."""
    if not cmp:
        return []
    L: List[str] = ["## Multi-Run Comparison", ""]
    for line in cmp["narrative"]:
        L.append(f"- {line}")
    L.append("")
    L.append("| Run | Verdict | Peak TOR occ | Max cyc/entry | UPI depleted | Valid MCA |")
    L.append("|-----|---------|--------------|---------------|--------------|-----------|")
    for r in cmp["rows"]:
        L.append(f"| {r['label']} | {r['verdict']} | {r['peak_occ']:,} "
                 f"({r['peak_cha']}) | {r['max_latency']:.0f} | {r['upi_depleted']} | "
                 f"{r['valid_mca']} |")
    L.append("")
    return L
