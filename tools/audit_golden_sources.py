"""Read-only audit of Golden Case source HSD evidence availability."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from app.hsdes_client import HSDESClient

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "golden_cases"


async def main() -> None:
    client = HSDESClient()
    rows: list[dict[str, Any]] = []
    for path in sorted(CASES.rglob("*.json")):
        if path.name.startswith("_"):
            continue
        case = json.loads(path.read_text(encoding="utf-8"))
        if not (case.get("expected_socket") or case.get("expected_first_error")):
            continue
        hsd_id = str(case.get("hsd_id") or "")
        article = await client.get_article(hsd_id)
        record: dict[str, Any] = {
            "fixture": path.relative_to(ROOT).as_posix(),
            "hsd_id": hsd_id,
            "expected_socket": case.get("expected_socket"),
            "expected_first_error": case.get("expected_first_error"),
            "current_evidence_source": case.get("evidence_source"),
            "article_ok": bool(article and not article.get("error")),
            "article_error": (article or {}).get("error", "") if isinstance(article, dict) else "",
            "title": (article or {}).get("title", "") if isinstance(article, dict) else "",
            "description_chars": len(str((article or {}).get("full_text", "") or "")) if isinstance(article, dict) else 0,
            "raw_python_sv_markers": 0,
            "raw_ierr_markers": 0,
            "attachment_count": 0,
            "attachments": [],
        }
        text = str((article or {}).get("full_text", "") or "") if isinstance(article, dict) else ""
        lowered = text.lower()
        record["raw_python_sv_markers"] = sum(lowered.count(marker) for marker in ("pythonsv", "ubox", "show_mca_status", "show_ww", "source: reg"))
        record["raw_ierr_markers"] = sum(lowered.count(marker) for marker in ("ierr", "mcerr", "first error", "error source"))
        if record["article_ok"]:
            try:
                tenant = str(((article or {}).get("raw") or {}).get("tenant") or "server_platf")
                attachments = await client.list_attachments(hsd_id, tenant=tenant)
                record["attachment_count"] = len(attachments)
                record["attachments"] = [{"id": item.get("id"), "name": item.get("name"), "size": item.get("size")} for item in attachments]
            except Exception as exc:
                record["attachment_error"] = f"{type(exc).__name__}: {exc}"
        rows.append(record)
    print(json.dumps({"count": len(rows), "rows": rows}, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
