"""Coherence-fabric evidence layer for GNR/SRF/CWF PythonSV + status_scope dumps.

Reads the hardware structures a RAS/UPI debug engineer looks at when a system
"slows down / hangs" with NO machine check — the class of failure the MCA/BIOS/
POST decoders cannot explain on their own:

  * UPI link TX credits         -> ktilll_tx_crd_p0     (credit starvation)
  * CHA request-table occupancy -> TOR / IRQ / RRQ ...  (coherence congestion)
  * raw core/uncore MCA words   -> mca_dump_gnr()       (VAL-gated, real vs idle)

Every verdict is derived only from register lines actually present in the log —
nothing is inferred. The architectural VAL bit (MCi_STATUS[63]) gates the MCA
dump so an idle status bit (e.g. CHA util.mc_status = 0x20000000000000, bit 53,
VAL=0, printed identically on every CHA) is never mistaken for an error.

Pure / deterministic; no LLM.
"""

import re
from typing import Any, Dict, List, Optional

# --- UPI TX credits -------------------------------------------------------
# e.g. "socket0.io0.uncore.upi.upi0.upi_regs.ktilll_tx_crd_p0 - 0x00003fe6"
_UPI_CRED_RE = re.compile(
    r"(socket(\d+)\.\S*?upi(\d+)\.upi_regs\.ktilll_tx_crd_p\d+)\s*[-=:]\s*(0x[0-9A-Fa-f]+)",
    re.I)
# A populated KTILLL_TX_CRD field is near-full at ~0x3fe0-0x3fff. The original
# 16031138885 starvation signature was 0x00003B02 (VN0_RSP/VNA sub-pool drained).
_UPI_FULL_MIN = 0x3F00      # active link at/above this = healthy (near-full)

# --- CHA structure occupancy ---------------------------------------------
# Row: |skt|...cha.cha56 |w|l|{'occ': N, 'inserts': N, 'latency': F}| IRQ {..}| ...
_CHA_ROW_RE = re.compile(
    r"\.(cha\d+)\s*\|\d+\|\d+\|\{'occ':\s*(\d+),\s*'inserts':\s*(\d+),\s*"
    r"'latency':\s*([\d.]+)\}", re.I)
# Nominal TOR service latency is tens of cycles; sustained hundreds/thousands of
# cycles per entry is coherence-request backpressure (fabric congestion).
_CONGESTION_LATENCY = 150.0    # cyc/entry — above this a TOR is backed up

# --- raw MCA status words (mca_dump_gnr / register dumps) ------------------
# e.g. "socket0.compute0.uncore.cha.cha4.util.mc_status = 0x20000000000000"
_MC_STATUS_RE = re.compile(
    r"(\S*?)\.(\w*mc\w*status)\s*=\s*(0x[0-9A-Fa-f]+)", re.I)


def _to_int(hex_str: str) -> Optional[int]:
    try:
        return int(hex_str, 16)
    except (TypeError, ValueError):
        return None


def parse_upi_tx_credits(text: str) -> List[Dict[str, Any]]:
    """Per-link ktilll_tx_crd_p0 values classified healthy / inactive / depleted.

    - value == 0            -> inactive/unused port (no credits allocated)
    - value >= _UPI_FULL_MIN -> healthy (near-full credits)
    - 0 < value < _UPI_FULL_MIN -> depleted (possible credit starvation)
    """
    out: List[Dict[str, Any]] = []
    seen: set = set()
    for m in _UPI_CRED_RE.finditer(text or ""):
        path, skt, port, val = m.group(1), m.group(2), m.group(3), m.group(4)
        if path in seen:
            continue
        seen.add(path)
        v = _to_int(val) or 0
        if v == 0:
            state = "inactive"
        elif v >= _UPI_FULL_MIN:
            state = "healthy"
        else:
            state = "depleted"
        out.append({"path": path, "socket": int(skt), "port": int(port),
                    "value": val.lower(), "value_int": v, "state": state})
    return out


def parse_cha_occupancy(text: str) -> List[Dict[str, Any]]:
    """CHA TOR occupancy rows (occ = accumulated cycles, latency = cyc/entry)."""
    out: List[Dict[str, Any]] = []
    for m in _CHA_ROW_RE.finditer(text or ""):
        out.append({"cha": m.group(1).lower(), "occ": int(m.group(2)),
                    "inserts": int(m.group(3)), "latency": float(m.group(4))})
    return out


def parse_mca_dump(text: str) -> Dict[str, Any]:
    """Scan raw MCA/uncore status words and VAL-gate them (MCi_STATUS[63]).

    Returns valid (VAL=1) machine checks only; everything else is reported as
    non-error status words so an idle bit is never surfaced as a failure.
    """
    total = 0
    valid: List[Dict[str, Any]] = []
    distinct: set = set()
    for m in _MC_STATUS_RE.finditer(text or ""):
        path, reg, val = m.group(1), m.group(2), m.group(3)
        v = _to_int(val)
        if v is None:
            continue
        total += 1
        distinct.add(val.lower())
        if (v >> 63) & 1:                       # VAL bit set = real machine check
            valid.append({"path": f"{path}.{reg}", "status": val.lower(),
                          "uc": bool((v >> 61) & 1), "pcc": bool((v >> 57) & 1)})
    return {"status_words": total, "valid_mca": valid,
            "distinct_values": sorted(distinct)}


def assess(text: str) -> Optional[Dict[str, Any]]:
    """Synthesize a coherence-fabric verdict from whatever registers are present.

    Verdicts: UPI_CREDIT_STARVATION | COHERENCE_FABRIC_CONGESTION |
    FABRIC_HEALTHY | INSUFFICIENT. Returns None when no fabric registers exist.
    """
    credits = parse_upi_tx_credits(text)
    cha = parse_cha_occupancy(text)
    mca = parse_mca_dump(text)
    if not credits and not cha and not mca["status_words"]:
        return None

    active = [c for c in credits if c["state"] != "inactive"]
    depleted = [c for c in credits if c["state"] == "depleted"]
    inactive = [c for c in credits if c["state"] == "inactive"]

    congested = [r for r in cha if r["latency"] >= _CONGESTION_LATENCY]
    peak = max(cha, key=lambda r: r["occ"], default=None)
    worst_lat = max(cha, key=lambda r: r["latency"], default=None)
    valid_mca = mca["valid_mca"]

    # --- verdict ---------------------------------------------------------
    if depleted:
        verdict = "UPI_CREDIT_STARVATION"
    elif congested and not valid_mca:
        verdict = "COHERENCE_FABRIC_CONGESTION"
    elif valid_mca:
        verdict = "MACHINE_CHECK_PRESENT"
    elif (active or cha):
        verdict = "FABRIC_HEALTHY"
    else:
        verdict = "INSUFFICIENT"

    # --- engineer-voice narrative (grounded lines only) ------------------
    lines: List[str] = []
    if credits:
        rng = ""
        if active:
            lo = min(c["value_int"] for c in active)
            hi = max(c["value_int"] for c in active)
            rng = f" {hex(lo)}–{hex(hi)}" if lo != hi else f" {hex(lo)}"
        if depleted:
            worst = min(depleted, key=lambda c: c["value_int"])
            lines.append(
                f"UPI TX credits: {len(depleted)} active link(s) DEPLETED "
                f"(worst {worst['value']} on {worst['path']}) — credit starvation, "
                "matches the 16031138885 signature.")
        else:
            lines.append(
                f"UPI TX credits (ktilll_tx_crd_p0): {len(active)} active link(s) "
                f"near-full{rng}; {len(inactive)} unused port(s) at 0x0 (expected for "
                "the populated topology). No credit starvation.")
    if cha:
        if congested and peak and worst_lat:
            lines.append(
                f"CHA request table backed up: TOR occupancy peaks at {peak['occ']:,} "
                f"({peak['cha']}); worst service latency {worst_lat['latency']:.0f} "
                f"cyc/entry ({worst_lat['cha']}) vs tens nominal — coherence-fabric "
                f"congestion across {len(congested)} CHA(s).")
        elif peak:
            lines.append(
                f"CHA TOR occupancy nominal (peak {peak['occ']:,} on {peak['cha']}, "
                "latency within range).")
    if mca["status_words"]:
        if valid_mca:
            m0 = valid_mca[0]
            sev = "uncorrected/fatal" if (m0["uc"] and m0["pcc"]) else "valid"
            lines.append(
                f"mca_dump: {len(valid_mca)} VALID machine check(s) (VAL=1), first "
                f"{sev} at {m0['path']} = {m0['status']}.")
        else:
            others = [v for v in mca["distinct_values"] if v != "0x0"]
            idle = f" (non-error status bit {others[0]}, VAL=0)" if others else ""
            lines.append(
                f"mca_dump: {mca['status_words']} status word(s) scanned, "
                f"0 with VAL=1 — no valid machine check{idle}.")

    headline = {
        "UPI_CREDIT_STARVATION":
            "UPI credit starvation on active link(s) — same class as 16031138885.",
        "COHERENCE_FABRIC_CONGESTION":
            "Coherence-fabric (CHA/TOR) congestion / slowness — no MCA, no UPI "
            "credit starvation.",
        "MACHINE_CHECK_PRESENT":
            "Valid machine check present — see MCA analysis.",
        "FABRIC_HEALTHY":
            "Fabric registers healthy — no credit starvation or TOR congestion.",
        "INSUFFICIENT":
            "Fabric registers present but insufficient to reach a verdict.",
    }[verdict]

    return {
        "present": True,
        "verdict": verdict,
        "headline": headline,
        "narrative": lines,
        "upi_credits": {
            "active": len(active), "inactive": len(inactive),
            "depleted": len(depleted), "links": credits,
        },
        "cha_occupancy": {
            "rows": len(cha), "congested": len(congested),
            "peak_occ": peak["occ"] if peak else 0,
            "peak_cha": peak["cha"] if peak else "",
            "max_latency": worst_lat["latency"] if worst_lat else 0.0,
            "max_latency_cha": worst_lat["cha"] if worst_lat else "",
        },
        "mca_dump": {
            "status_words": mca["status_words"],
            "valid_mca": len(valid_mca),
            "distinct_values": mca["distinct_values"],
        },
    }
