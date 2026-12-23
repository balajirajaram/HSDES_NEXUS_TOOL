"""Stage 1 on rc4: paged, checkpointed, read-only saved-query reads. One run per query; failures keep their checkpoint."""
import asyncio, json, os, sys, time, secrets
DEV = os.environ["PL_DEV_ROOT"]; PROD = os.environ["PL_PROD_ROOT"]
cfg = json.load(open(os.path.join(DEV, "audit_outputs", "nexus_canary_env_rc3.json"), encoding="utf-8"))
for k, v in cfg.items():
    if k != "_note": os.environ[k] = v
os.environ.update({"NEXUS_DATA_ROOT": PROD, "NEXUS_REPORT_DIR": os.path.join(PROD, "reports"), "KB_DB_PATH": os.path.join(PROD, "kb", "hsd_kb.sqlite"),
                   "NEXUS_BULK_LEARNING_DIR": os.path.join(PROD, "bulk"), "AUTOHSD_RUN_ROOT": os.path.join(PROD, "runs"),
                   "NEXUS_AXON_TEMP_DIR": os.path.join(PROD, "temporary", "axon"), "SESSION_SECRET": secrets.token_urlsafe(48)})
sys.path.insert(0, os.getcwd())
from app.config import config
from app.hsdes_client import HSDESClient
from app import query_pager as qp

PAGE = int(os.environ.get("PL_PAGE", "10")); LIMIT = int(os.environ.get("PL_LIMIT", "500"))
os.makedirs(os.path.join(PROD, "inventory_rc4"), exist_ok=True)


async def main():
    client = HSDESClient()
    out = {}
    for qid in sys.argv[1:]:
        meta = {}

        async def page(start_at, size, _qid=qid):
            data = await client._get_json(f"{client.base}/query/{_qid}", {"start_at": start_at, "max_results": size}, timeout=float(config.NEXUS_QUERY_READ_TIMEOUT_S))
            if isinstance(data, dict):
                meta.setdefault("total", data.get("total"))
            return data

        t0 = time.time()
        res = await qp.fetch_query_paged(page, qid, checkpoint_path=os.path.join(PROD, "inventory_rc4", f"query_{qid}.json"), page_size=PAGE, limit=LIMIT,
                                         max_page_failures=2, pause_between_pages_s=0.5)
        out[qid] = {"state": res.state, "rows": len(res.rows), "pages": res.pages, "next_start": res.next_start, "page_size": res.page_size, "total_reported": meta.get("total"),
                    "detail": res.detail, "seconds": round(time.time() - t0, 1)}
        print(qid, json.dumps(out[qid]), flush=True)
        await asyncio.sleep(3)

asyncio.run(main())
