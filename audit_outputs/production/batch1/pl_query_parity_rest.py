"""B3 live: strict paged REST reads of the four unique saved queries (read-only, id-only projection, small pages,
bounded timeout, at most 2 retries per page). Writes one JSON per query to the local data root and prints a summary."""
import asyncio, json, os, secrets, sys, time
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

PAGE = int(os.environ.get("PL_PAGE", "5")); FIELDS = os.environ.get("PL_FIELDS", "id")
TIMEOUT = float(os.environ.get("PL_TIMEOUT", "45")); LIMIT = int(os.environ.get("PL_LIMIT", "200"))
os.makedirs(os.path.join(PROD, "query_parity"), exist_ok=True)


async def main():
    client = HSDESClient()
    for qid in sys.argv[1:]:
        async def page(start_at, size, _q=qid):
            params = {"start_at": start_at, "max_results": size}
            if FIELDS: params["fields"] = FIELDS
            return await client._get_json(f"{client.base}/query/{_q}", params, timeout=TIMEOUT)
        cp = os.path.join(PROD, "query_parity", f"rest_{qid}.json")
        if os.path.exists(cp): os.remove(cp)
        t0 = time.time()
        res = await qp.fetch_query_paged(page, qid, checkpoint_path=cp, page_size=PAGE, limit=LIMIT, pause_between_pages_s=0.5)
        summary = {"query_id": qid, "transport": "REST_PAGED_STRICT", "state": res.state, "raw_rows": res.raw_rows_fetched, "unique_rows": res.unique_rows,
                   "pages": res.pages, "total_reported": res.total_reported, "retries_used": res.retries_used, "detail": res.detail,
                   "violations": res.violations[:3], "first_ids": res.ids[:5], "elapsed_s": round(time.time() - t0, 1), "page_size": PAGE, "fields": FIELDS,
                   "row_keys": sorted({k for r in res.rows[:3] for k in r})}
        open(os.path.join(PROD, "query_parity", f"rest_{qid}_summary.json"), "w", encoding="utf-8").write(json.dumps(summary))
        print(json.dumps(summary), flush=True)
        await asyncio.sleep(2)

asyncio.run(main())
