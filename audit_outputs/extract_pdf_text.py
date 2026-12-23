"""Read-only text extraction of the SPR EDS Vol 1 PDFs into audit_outputs for inspection."""
import re
import sys
from pathlib import Path

from pypdf import PdfReader

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])
reader = PdfReader(str(SRC))
meta = reader.metadata or {}
print("pages:", len(reader.pages), "| title:", meta.get("/Title"), "| subject:", meta.get("/Subject"))
lines = []
for idx, page in enumerate(reader.pages):
    text = page.extract_text() or ""
    lines.append(f"\n===== PDF_PAGE {idx + 1} =====\n{text}")
OUT.write_text("".join(lines), encoding="utf-8")
blob = "".join(lines)
for needle in ("Revision", "Processor Error Reporting Banks", "MCA Banks Based Error Logging",
               "MCA Banks Capability of Reporting", "UPI links Error Reporting", "Document Number"):
    hits = [m.start() for m in re.finditer(re.escape(needle), blob)]
    print(f"{needle!r}: {len(hits)} hits")
