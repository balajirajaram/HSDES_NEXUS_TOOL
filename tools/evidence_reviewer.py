"""Independent, read-only audit of a completed NEXUS markdown report."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def _section(markdown: str, heading: str) -> str:
    match = re.search(rf"(?ms)^## {re.escape(heading)}\s*$\n?(.*?)(?=^## |\Z)", markdown)
    return match.group(1).strip() if match else ""


def _bullets(text: str) -> list[str]:
    return [line[2:].strip() for line in text.splitlines() if line.startswith("- ")]


def review_report(markdown: str) -> str:
    """Return an independent markdown review without importing NEXUS analysis code."""
    root_cause = _section(markdown, "Root Cause") or _section(markdown, "Cause vs Noise")
    ranking = _section(markdown, "Evidence Ranking")
    level_one = next((line for line in ranking.splitlines() if "Level 1" in line), "")
    level_two = next((line for line in ranking.splitlines() if "Level 2" in line), "")
    has_strong_evidence = any(
        line and "_none" not in line.lower() and "none captured" not in line.lower()
        for line in (level_one, level_two)
    )
    claims = _bullets(root_cause) or [line.strip() for line in root_cause.splitlines() if line.strip()][:1]
    contradictions = _bullets(_section(markdown, "Contradiction Detector"))
    missing = _bullets(_section(markdown, "Required Missing Data"))
    falsification = _section(markdown, "Falsification Test")
    command = next((line for line in falsification.splitlines() if "Command to obtain it:" in line), "")
    stated = re.search(r"(\d{1,3})\s*%", _section(markdown, "Root-Cause Confidence"))
    stated_pct = int(stated.group(1)) if stated else None

    supported = claims if has_strong_evidence else []
    unsupported = [] if has_strong_evidence else claims
    if "Level 3" in ranking or "Level 4" in ranking:
        unsupported.extend([claim for claim in claims if claim not in unsupported and not has_strong_evidence])
    independent = 75 if has_strong_evidence and not contradictions else 50 if has_strong_evidence else 25
    if contradictions:
        independent = min(independent, 40)
    difference = ""
    if stated_pct is not None and stated_pct != independent:
        difference = f" Analyzer states {stated_pct}%; this independent review assesses {independent}% because it does not reuse analyzer scoring."

    lines = ["## SUPPORTED CLAIMS"]
    lines.extend([f"- {claim} — supported by {level_one or level_two}" for claim in supported] or ["- None identified from cited Level-1 or Level-2 evidence."])
    lines.append("\n## UNSUPPORTED CLAIMS")
    lines.extend([f"- {claim} — no cited Level-1/Level-2 evidence supports this claim." for claim in unsupported] or ["- None identified."])
    lines.append("\n## CONTRADICTING EVIDENCE")
    lines.extend([f"- {item}" for item in contradictions] or ["- No unresolved contradiction-detector findings were reported."])
    lines.append("\n## MISSING VALIDATION")
    lines.extend([f"- {item}" for item in missing] or ["- No additional validation was enumerated in the report."])
    if command:
        lines.append(f"- {command}")
    lines.append("\n## FINAL CONFIDENCE")
    lines.append(f"- **{independent}%** — based on {'cited Level-1/Level-2 evidence' if has_strong_evidence else 'no cited Level-1/Level-2 evidence'} and {'unresolved contradictions' if contradictions else 'no reported contradictions'}.{difference}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only independent review of a NEXUS markdown report.")
    parser.add_argument("--report", required=True, type=Path, help="Path to a generated .md report")
    args = parser.parse_args()
    print(review_report(args.report.read_text(encoding="utf-8")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())