"""Standalone Log Extractor escalation reproduction.

This script reproduces the three read-only requests used in the NEXUS
investigation, without importing NEXUS code or requiring its configuration.

Findings so far:
  Case 1 (HSD 14028611036) returned HTTP 200 with five header-only files,
  although HSDES independently contained 173,224 meaningful log lines.
  Case 2 (HSD 16031837858) timed out twice after 120 seconds, while HSDES
  contained substantial evidence for the same CWF node and failure window.
  The control request to a different GNR node returned HTTP 200 in about
  eight seconds, with five header-only files, ruling out general reachability.

Run case_1_empty_result(), case_2_timeout(), and
control_healthy_request() in sequence. Expected results are documented in
each function's docstring.

Requirements:
  - Windows Integrated Authentication / SSPI through requests-negotiate-sspi.
  - Network access to https://log-extractor.flex.sova.intel.com/all_logs.
  - Python 3.10+ and the common ``requests`` package.

The script contains no credentials, tokens, API keys, usernames, or
NEXUS-specific file paths. The endpoint URL and request data are included
because they are the reproduction under escalation.
"""

from __future__ import annotations

import io
import argparse
import os
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests
from requests_negotiate_sspi import HttpNegotiateAuth


ENDPOINT = "https://log-extractor.flex.sova.intel.com/all_logs"
REQUEST_TIMEOUT_SECONDS = 120
TIMESTAMP_UNIT = "milliseconds"
_HEADER_ONLY_LINES = {
    "event_time,message",
    "collection_time,bmc_time,message",
    "@timestamp,kubernetes.container_name,log",
}
_RECOGNIZED_FILES = {
    "bmc-eventlog.txt",
    "bmc-journal.txt",
    "bmc-raw-serial-console.txt",
    "bmc-serial-console.txt",
    "operating-system.txt",
}


def _epoch_milliseconds(value: datetime) -> int:
    """Convert an aware UTC timestamp to the service's millisecond contract."""
    return int(value.astimezone(timezone.utc).timestamp() * 1000)


def _print_request(cluster: str, node: str, start: datetime, end: datetime) -> dict[str, Any]:
    params = {
        "cluster": cluster,
        "node": node,
        "tstart": _epoch_milliseconds(start),
        "tend": _epoch_milliseconds(end),
    }
    print("Request:")
    print(f"  endpoint: {ENDPOINT}")
    print(f"  authentication: Windows Integrated Authentication (SSPI)")
    print(f"  timestamp_unit: {TIMESTAMP_UNIT}")
    print(f"  cluster: {cluster}")
    print(f"  node: {node}")
    print(f"  tstart: {params['tstart']} ({start.astimezone(timezone.utc).isoformat()})")
    print(f"  tend:   {params['tend']} ({end.astimezone(timezone.utc).isoformat()})")
    return params


def _classify_zip(payload: bytes) -> None:
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except zipfile.BadZipFile as exc:
        print(f"ZIP: invalid ({exc})")
        return

    recognized = 0
    total_meaningful = 0
    print("Files:")
    for member in archive.namelist():
        if member.endswith("/"):
            continue
        basename = member.rsplit("/", 1)[-1].lower()
        if basename not in _RECOGNIZED_FILES:
            continue
        recognized += 1
        text = archive.read(member).decode("utf-8", errors="replace")
        lines = text.splitlines()
        nonblank = [line for line in lines if line.strip()]
        header = [line for line in nonblank if line.strip() in _HEADER_ONLY_LINES]
        meaningful = [line for line in nonblank if line.strip() not in _HEADER_ONLY_LINES]
        total_meaningful += len(meaningful)
        print(
            f"  {member}: bytes={len(text.encode('utf-8'))}, "
            f"total_lines={len(lines)}, header_lines={len(header)}, "
            f"meaningful_lines={len(meaningful)}"
        )
    print(f"Recognized files: {recognized}")
    print(f"Meaningful lines: {total_meaningful}")
    print(f"Evidence found: {total_meaningful > 0}")


def _run_case(name: str, cluster: str, node: str, start: datetime, end: datetime,
              ca_bundle: str | bool) -> None:
    print(f"\n=== {name} ===")
    params = _print_request(cluster, node, start, end)
    print(f"  tls_verify: {ca_bundle}")
    started = time.perf_counter()
    try:
        response = requests.get(
            ENDPOINT,
            params=params,
            headers={"Accept": "application/zip, application/octet-stream, */*"},
            auth=HttpNegotiateAuth(),
            verify=ca_bundle,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        elapsed = time.perf_counter() - started
        print(f"Elapsed seconds: {elapsed:.3f}")
        print(f"HTTP status: {response.status_code}")
        print(f"Content type: {response.headers.get('content-type', '')}")
        if response.ok:
            _classify_zip(response.content)
        else:
            print(f"Response error: {response.text[:500]}")
    except requests.Timeout as exc:
        elapsed = time.perf_counter() - started
        print(f"Elapsed seconds: {elapsed:.3f}")
        print(f"Timeout/exception: {type(exc).__name__}: {exc}")
    except requests.RequestException as exc:
        elapsed = time.perf_counter() - started
        print(f"Elapsed seconds: {elapsed:.3f}")
        print(f"Request exception: {type(exc).__name__}: {exc}")


def case_1_empty_result(ca_bundle: str | bool = True) -> None:
    """HSD 14028611036; expected HTTP 200 with five header-only files.

    The ticket failure was 2026-09-09T03:26:40.448Z. NEXUS requested the
    surrounding +/-24-hour window, which historically returned zero meaningful
    lines despite HSDES holding 173,224 meaningful attachment lines.
    """
    failure = datetime(2026, 9, 9, 3, 26, 40, 448000, tzinfo=timezone.utc)
    _run_case(
        "Case 1 - HSD 14028611036 empty/header-only result",
        "CtrlS1",
        "cs17ca101ks1210",
        failure - timedelta(hours=24),
        failure + timedelta(hours=24),
        ca_bundle,
    )


def case_2_timeout(ca_bundle: str | bool = True) -> None:
    """HSD 16031837858; expected timeout after 120 seconds.

    This is the literal HSD time range and the same CWF request that timed out
    twice while HSDES independently contained 224,155 meaningful lines across
    three attachments.
    """
    start = datetime(2026, 9, 18, 18, 44, 19, tzinfo=timezone.utc)
    end = datetime(2026, 9, 19, 2, 45, 23, tzinfo=timezone.utc)
    _run_case("Case 2 - HSD 16031837858 timeout", "cwf", "cs17ca101ls0401", start, end, ca_bundle)


def control_healthy_request(ca_bundle: str | bool = True) -> None:
    """Different-node control; expected prompt HTTP 200 and five files.

    The current UTC timestamp is used as the center of the same +/-24-hour
    request pattern used by the earlier healthy control. No failure is claimed.
    """
    center = datetime.now(timezone.utc)
    _run_case(
        "Control - recent GNR request",
        "CtrlS1",
        "cs17ca101ks1210",
        center - timedelta(hours=24),
        center + timedelta(hours=24),
        ca_bundle,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reproduce Log Extractor escalation cases")
    parser.add_argument(
        "--ca-bundle",
        default=os.getenv("LOG_EXTRACTOR_CA_BUNDLE", ""),
        help="CA bundle path; use Intel's approved bundle when the system store lacks it",
    )
    args = parser.parse_args()
    ca_bundle: str | bool = args.ca_bundle or True
    if isinstance(ca_bundle, str) and not Path(ca_bundle).is_file():
        raise SystemExit(
            f"CA bundle not found: {ca_bundle}. Provide --ca-bundle PATH or "
            "LOG_EXTRACTOR_CA_BUNDLE, or use a machine with the issuing CA trusted."
        )
    case_1_empty_result(ca_bundle)
    case_2_timeout(ca_bundle)
    control_healthy_request(ca_bundle)