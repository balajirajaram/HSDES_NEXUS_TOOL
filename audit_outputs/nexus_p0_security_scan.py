"""Bounded password-shaped finding scan over report/data stores. Never prints values."""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORES = ["output", "kb", "autohsd_runs", "audit_outputs"]
TEXT_SUFFIXES = {".md", ".txt", ".json", ".csv", ".html", ".log", ".yaml", ".yml", ".ini", ".cfg"}
PATTERN = re.compile(
    r"(?i)\b(?:password|passwd|pwd|client[_ -]?secret|api[_ -]?key|access[_ -]?token|refresh[_ -]?token)\b"
    r"\s*[:=]\s*[\"']?([^\s\"',;|<>]{4,})")
PLACEHOLDERS = re.compile(r"(?i)^(?:\[REDACTED\]|<[^>]+>|\*{3,}|x{4,}|\$\{[^}]+\}|%[A-Z_]+%|none|null|n/a|changeme|example|synthetic.*|p0-validation.*|offline-.*|your[_-].*)$")

files_scanned = 0
candidates: list[str] = []
for store in STORES:
    base = ROOT / store
    if not base.exists():
        continue
    for path in base.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES or path.stat().st_size > 50_000_000:
            continue
        if path.name == Path(__file__).name:
            continue
        files_scanned += 1
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in PATTERN.finditer(text):
            value = match.group(1)
            if PLACEHOLDERS.match(value):
                continue
            # Skip obvious documentation/code mentions of the env var names themselves.
            if re.fullmatch(r"(?i)[A-Z_]{6,}", value):
                continue
            candidates.append(str(path.relative_to(ROOT)))
            break

result = {
    "scan_date": date.today().isoformat(),
    "files_scanned": files_scanned,
    "candidate_filenames": sorted(set(candidates)),
    "unexplained_password_shaped_report_findings": len(set(candidates)),
    "coverage": "Text-like files <=50MB in output, kb, autohsd_runs, audit_outputs; [REDACTED]/placeholder/env-var-name values excluded; values never stored or printed.",
}
out = ROOT / "audit_outputs" / "nexus_p0_security_scan.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
sys.exit(1 if candidates else 0)
