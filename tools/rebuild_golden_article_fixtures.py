from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from app.hsdes_client import HSDESClient

ROOT = Path(__file__).resolve().parents[1]


async def main() -> None:
    client = HSDESClient()
    summary: dict[str, Any] = {"scanned": 0, "updated": 0, "article_ok": 0, "no_article": []}
    for path in sorted((ROOT / "golden_cases").rglob("*.json")):
        if path.name.startswith("_"):
            continue
        case = json.loads(path.read_text(encoding="utf-8"))
        if not (case.get("expected_socket") or case.get("expected_first_error")):
            continue
        summary["scanned"] += 1
        hsd_id = str(case.get("hsd_id") or "")
        article = await client.get_article(hsd_id)
        if not article or article.get("error"):
            summary["no_article"].append(hsd_id)
            continue
        summary["article_ok"] += 1
        updated = dict(case)
        updated["title"] = str(article.get("title") or case.get("title") or "")
        updated["description"] = str(article.get("full_text") or article.get("description") or "")
        updated.pop("machine_evidence", None)
        updated.pop("log_text", None)
        updated["evidence_source"] = "original_hsd_article"
        updated["source_evidence"] = {
            "original_hsd_id": hsd_id,
            "article_text_chars": len(updated["description"]),
            "attachment_content_recovered": False,
            "note": "Article text is authoritative; attachment payload was not embedded in this rebuild.",
        }
        path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        summary["updated"] += 1
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
