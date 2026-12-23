"""Rebuild Golden Case evidence from original HSDES articles/attachments.

Default is audit-only. Pass --apply to update fixtures. Expected labels are
never changed; synthetic machine_evidence is removed when raw source evidence
is successfully recovered.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from app.hsdes_client import HSDESClient

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "golden_cases"


async def rebuild(apply: bool) -> dict[str, Any]:
    client = HSDESClient()
    summary = {"scanned": 0, "article_ok": 0, "updated": 0, "no_article": [], "attachment_text": 0, "article_text": 0}
    for path in sorted(CASES.rglob("*.json")):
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
        raw_text = str(article.get("full_text") or article.get("description") or "")
        attachment_text = ""
        try:
            tenant = str((article.get("raw") or {}).get("tenant") or "server_platf")
            metadata = await client.list_attachments(hsd_id, tenant=tenant)
            if metadata:
                attachment_text = await client.fetch_attachment_text(article, attachments=metadata)
        except Exception:
            attachment_text = ""
        if raw_text:
            summary["article_text"] += 1
        if attachment_text.strip():
            summary["attachment_text"] += 1
        if not apply:
            continue
        updated = dict(case)
        updated["title"] = str(article.get("title") or case.get("title") or "")
        updated["description"] = raw_text
        if attachment_text.strip():
            updated["log_text"] = attachment_text
        else:
            updated.pop("log_text", None)
        updated.pop("machine_evidence", None)
        updated["evidence_source"] = "original_hsdes_article_with_attachments" if attachment_text.strip() else "original_hsdes_article"
        updated["source_evidence"] = {
            "original_hsd_id": hsd_id,
            "article_text_chars": len(raw_text),
            "attachment_text_chars": len(attachment_text),
            "attachment_content_recovered": bool(attachment_text.strip()),
        }
        path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        summary["updated"] += 1
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Write rebuilt fixtures")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(rebuild(args.apply)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
