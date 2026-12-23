"""Single machine-generated release-metrics artifact and loader.

``audit_outputs/release_metrics.json`` is the ONLY source of truth for release
test and benchmark counts. Dashboards and deck generators must read it via
``load()`` instead of hard-coding numbers. Stale fixed claims (0/30, 0/47, 190,
192, 199, 232) are replaced by values resolved from this artifact.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "audit_outputs" / "release_metrics.json"


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8", errors="replace").stdout.strip()
    except Exception:
        return ""


def _run(cmd: list) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout + proc.stderr)


def golden_validation_levels() -> Dict[str, int]:
    counts: Counter = Counter()
    for path in (ROOT / "golden_cases").rglob("*.json"):
        if path.name.startswith("_"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            counts[str(data.get("validation_level", "UNKNOWN")).upper()] += 1
        except Exception:
            continue
    return dict(counts)


def candidate_tiers() -> Dict[str, int]:
    counts: Counter = Counter()
    path = ROOT / "golden_mining_results.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                counts[str(row.get("suggested_tier", "")).upper() or "NONE"] += 1
    return {tier: counts.get(tier, 0) for tier in ("PLATINUM", "GOLD", "SILVER", "BRONZE")}


def _parse_benchmark(out: str, code: int) -> Dict[str, Any]:
    def find(pat: str) -> Optional[str]:
        m = re.search(pat, out)
        return m.group(1) if m else None
    return {
        "exit_code": code,
        "case_count": find(r"Running (\d+) golden case"),
        "core_rca_pass": find(r"Core RCA pass\s*:\s*(\d+/\d+)"),
        "full_field_pass": find(r"Full-field pass\s*:\s*(\d+/\d+)"),
        "actionable": find(r"Actionable owner preds\s*:\s*(\d+/\d+)"),
        "evidence_blocked": find(r"Insufficient evidence\s*:\s*(\d+/\d+)"),
        "strict_accuracy": find(r"Owning-IP accuracy \(strict\)\s*:\s*([\d.]+%)"),
        "normalized_accuracy": find(r"Owning-IP accuracy \(normalized\)\s*:\s*([\d.]+%)"),
        "first_error_accuracy": find(r"First-error accuracy\s*:\s*([\d.]+%)"),
        "false_attribution_rate": find(r"False-attribution rate\s*:\s*([\d.]+%)"),
    }


def generate(run_tests: bool = True) -> Dict[str, Any]:
    metrics: Dict[str, Any] = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "pytest": None,
        "unittest": None,
        "benchmark": None,
        "golden_validation_levels": golden_validation_levels(),
        "candidate_tiers": candidate_tiers(),
    }
    if run_tests:
        code, out = _run([sys.executable, "-m", "pytest", "tests/", "-q",
                          "--no-header", "-p", "no:cacheprovider"])
        m = re.search(r"(\d+) passed", out)
        metrics["pytest"] = {"passed": int(m.group(1)) if m else None, "exit_code": code}
        code, out = _run([sys.executable, "-m", "unittest", "discover", "-s", "tests",
                          "-p", "test_*.py"])
        m = re.search(r"Ran (\d+) tests", out)
        metrics["unittest"] = {"ran": int(m.group(1)) if m else None,
                               "status": "OK" if re.search(r"\nOK\b", out) else "FAIL"}
        code, out = _run([sys.executable, "-m", "tools.rca_benchmark", "--dir",
                          "golden_cases", "--no-attachments", "--gate-tier", "core"])
        metrics["benchmark"] = _parse_benchmark(out, code)
    return metrics


def write(metrics: Dict[str, Any]) -> Path:
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return ARTIFACT


def load() -> Optional[Dict[str, Any]]:
    """Return the release metrics artifact, or None if it has not been generated.

    Consumers must treat None as 'not yet measured' and show a neutral placeholder
    rather than a stale hard-coded number."""
    if ARTIFACT.exists():
        try:
            return json.loads(ARTIFACT.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def metric_text(path: str, fallback: str = "(see audit_outputs/release_metrics.json)") -> str:
    """Resolve a dotted path (e.g. 'pytest.passed' or 'benchmark.actionable') from
    the artifact for dashboards/decks; returns the fallback when unavailable."""
    data = load()
    if not data:
        return fallback
    node: Any = data
    for part in path.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return fallback
    return str(node) if node is not None else fallback


def main() -> int:
    metrics = generate(run_tests=True)
    write(metrics)
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
