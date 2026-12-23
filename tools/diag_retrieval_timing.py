"""Phase 4 read-only retrieval timing diagnostic.

Replays the Single-HSD retrieval stages for ONE HSD with per-stage timing,
WITHOUT modifying any production code and WITHOUT posting/writing. Downloads are
bounded so the diagnostic itself always terminates. Emits only sizes and
millisecond timings — never tokens, headers, cookies, or Kerberos data.

Usage:
    python -m tools.diag_retrieval_timing <hsd_id> [--downloads N] [--per-file-timeout S]
"""
from __future__ import annotations

import argparse
import asyncio
import time

from app.hsdes_client import HSDESClient


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


async def main(hsd_id: str, downloads: int, per_file_timeout: float) -> None:
    client = HSDESClient()
    print(f"HSD: {hsd_id}")
    print(f"client.enabled={client.enabled} kerberos={client.kerberos}")

    # Stage 1+2: metadata + comments (single get_article)
    t0 = time.perf_counter()
    try:
        rec = await asyncio.wait_for(client.get_article(hsd_id), timeout=100)
        meta_ms = _ms(t0)
        if isinstance(rec, dict) and rec.get("error"):
            print(f"metadata_ms={meta_ms} status=FAILED")
            return
        n_comments = len((rec or {}).get("comments_structured") or []) if isinstance(rec, dict) else 0
        print(f"metadata_ms={meta_ms} status=PASS comments={n_comments}")
    except asyncio.TimeoutError:
        print(f"metadata_ms>{_ms(t0)} status=TIMEOUT")
        return

    target = rec if isinstance(rec, dict) else {}

    # Stage 3: attachment enumeration (EQL)
    t0 = time.perf_counter()
    try:
        atts = await asyncio.wait_for(client.list_attachments(hsd_id), timeout=100)
        enum_ms = _ms(t0)
    except asyncio.TimeoutError:
        print(f"attachment_enumeration_ms>{_ms(t0)} status=TIMEOUT")
        return
    sizes = []
    for a in atts:
        try:
            sizes.append(int(a.get("size") or 0))
        except ValueError:
            sizes.append(0)
    total_adv = sum(sizes)
    print(f"attachment_enumeration_ms={enum_ms} status=PASS count={len(atts)} "
          f"advertised_total_bytes={total_adv} sizes={sizes[:12]}")

    # Stage 6: bounded serial download timing on the first N attachments
    fetch_order = atts[:8]  # production max_files=8
    probe = fetch_order[:downloads]
    print(f"-- downloading first {len(probe)} of {len(fetch_order)} (prod max_files=8), "
          f"per-file timeout {per_file_timeout}s --")
    cumulative = 0
    for i, a in enumerate(probe):
        rid = a.get("id", "")
        t0 = time.perf_counter()
        try:
            data = await asyncio.wait_for(client.download_binary(rid), timeout=per_file_timeout)
            dl_ms = _ms(t0)
            cumulative += dl_ms
            print(f"  attachment[{i}] download_ms={dl_ms} bytes={len(data)} status=PASS")
        except asyncio.TimeoutError:
            dl_ms = _ms(t0)
            cumulative += dl_ms
            print(f"  attachment[{i}] download_ms>{dl_ms} status=TIMEOUT (bound {per_file_timeout}s)")
        except Exception as exc:  # noqa: BLE001
            print(f"  attachment[{i}] download_ms={_ms(t0)} status=ERROR:{type(exc).__name__}")
    avg = (cumulative / len(probe)) if probe else 0
    projected_serial_8 = int(avg * len(fetch_order))
    print(f"measured_avg_per_file_ms={int(avg)} "
          f"projected_serial_for_{len(fetch_order)}_files_ms={projected_serial_8} "
          f"(220s budget = 220000ms)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("hsd_id")
    ap.add_argument("--downloads", type=int, default=3)
    ap.add_argument("--per-file-timeout", type=float, default=100.0)
    args = ap.parse_args()
    asyncio.run(main(args.hsd_id, args.downloads, args.per_file_timeout))
