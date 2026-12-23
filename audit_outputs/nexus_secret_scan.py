"""Bounded secret scan over a tree (clean RC or runtime stores). Never prints values."""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / "nexus_rc_secret_scan.json"
SKIP_DIRS = {".git", ".venv", "venv_rc", "__pycache__", "node_modules", ".pytest_cache"}
TEXT_SUFFIXES = {".md", ".txt", ".json", ".csv", ".html", ".log", ".yaml", ".yml", ".ini", ".cfg", ".py", ".js",
                 ".css", ".env", ".example", ".ps1", ".toml", ".pem", ".crt", ".key"}
PLACEHOLDER = re.compile(
    r"(?i)^(?:\[REDACTED\].*|\\[nrt].*|<[^>]+>|\*{3,}|x{4,}|\$\{[^}]+\}|%[A-Z_]+%|none|null|n/a|changeme|change-me.*|example.*|"
    r"synthetic.*|p0-validation.*|offline-.*|your[_-].*|fake-.*|dummy.*|test.*|sample.*|placeholder.*|required|"
    r"optional|unset|redacted|secret|password|token|\.\.\.|-|_)$")
FINDINGS = {
    "password_shaped": re.compile(r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?([^\s\"',;|<>]{4,})"),
    "api_or_client_secret": re.compile(r"(?i)\b(?:client[_-]?secret|api[_-]?key|session[_-]?secret|secret[_-]?key)\b\s*[:=]\s*[\"']?([^\s\"',;|<>]{8,})"),
    "token": re.compile(r"(?i)\b(?:access[_-]?token|refresh[_-]?token|auth[_-]?token|bearer)\b\s*[:=]?\s*[\"']?([A-Za-z0-9._\-]{20,})"),
    "authorization_header": re.compile(r"(?i)authorization\s*[:=]\s*[\"']?(?:bearer|basic|negotiate)\s+([A-Za-z0-9+/=._\-]{16,})"),
    "cookie_header": re.compile(r"(?i)\b(?:set-cookie|cookie)\s*[:=]\s*[\"']?([A-Za-z0-9_\-]+=[A-Za-z0-9%._\-]{16,})"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----()"),
    "kerberos_ticket_blob": re.compile(r"(?i)\b(?:krb5|kerberos)[_ -]?(?:ticket|tgt|ccache)\b\s*[:=]\s*[\"']?([A-Za-z0-9+/=]{40,})"),
    "ssh_credential": re.compile(r"(?i)\bssh[_-]?(?:password|passphrase|private[_-]?key)\b\s*[:=]\s*[\"']?([^\s\"',;|<>]{4,})"),
    "aws_style_key": re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
}
# Lines that are clearly code reading configuration, not literal values.
CODE_CONTEXT = re.compile(r"os\.getenv|os\.environ|getenv\(|\.get\(|request\.headers|headers\[|re\.compile|r\"|r'|regex|pattern|def |assert|placeholder|redact")
# A Python/JS expression (parameter annotation, attribute access, call) rather than a literal.
CODE_EXPRESSION = re.compile(r"^[A-Za-z_(][\w.\[\]()]*$")
CODE_SUFFIXES = {".py", ".js", ".ps1"}


def classify(path: Path, kind: str, value: str, line: str) -> str:
    if kind == "private_key_block":
        return "UNCLASSIFIED"
    if path.suffix.lower() in CODE_SUFFIXES and CODE_EXPRESSION.match(value) and "=" not in value:
        return "FALSE_POSITIVE_CODE_EXPRESSION"
    if "tests" in path.parts or "test_" in path.name:
        return "TEST_DATA"
    return "UNCLASSIFIED"

files_scanned = 0
findings = []
for path in ROOT.rglob("*"):
    if any(part in SKIP_DIRS for part in path.parts):
        continue
    if not path.is_file() or path.stat().st_size > 50_000_000:
        continue
    if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {"VERSION", ".env.example"}:
        continue
    if path.resolve() == Path(__file__).resolve():
        continue
    files_scanned += 1
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        continue
    for kind, pattern in FINDINGS.items():
        for match in pattern.finditer(text):
            value = match.group(1) if match.groups() else "BLOCK"
            if value != "BLOCK" and PLACEHOLDER.match(value):
                continue
            if value != "BLOCK" and re.fullmatch(r"(?i)[A-Z_]{6,}", value):
                continue
            line_start = text.rfind("\n", 0, match.start()) + 1
            line = text[line_start:text.find("\n", match.start()) if text.find("\n", match.start()) != -1 else len(text)]
            if kind != "private_key_block" and CODE_CONTEXT.search(line):
                continue
            cls = classify(path, kind, value, line)
            findings.append({"file": str(path.relative_to(ROOT)).replace("\\", "/"), "finding_type": kind,
                             "line": text.count("\n", 0, match.start()) + 1,
                             "classification": cls,
                             "remediation_status": "NOT_REQUIRED" if cls != "UNCLASSIFIED" else "OPEN"})
            break

unexplained = [f for f in findings if f["classification"] == "UNCLASSIFIED"]
result = {
    "scan_date": date.today().isoformat(), "root": str(ROOT), "files_scanned": files_scanned,
    "findings": findings, "unexplained_secret_findings": len(unexplained),
    "coverage": "Text-like files <=50MB; .git/.venv skipped; placeholder/env-var-name values and code reading "
                "configuration excluded; code expressions and test fixtures auto-classified; values never stored or printed.",
}
OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "findings"}, indent=2))
for f in findings:
    print(f"  {f['finding_type']:22} {f['classification']:32} {f['file']}:{f['line']}")
sys.exit(1 if unexplained else 0)
