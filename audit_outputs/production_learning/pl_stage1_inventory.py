"""Stage 1: read-only HSDES saved-query inventory (no attachment download, no writes).
Run with the clean rc.3 worktree as cwd/PYTHONPATH and the rc.3 venv. Raw rows (incl. titles) stay in the LOCAL production
data root; the audit_outputs CSVs carry ids and classification metadata only."""
import asyncio, collections, csv, json, os, re, sys, time
from datetime import datetime, timezone

DEV = os.environ["PL_DEV_ROOT"]
PROD = os.environ["PL_PROD_ROOT"]
OUT = os.path.join(DEV, "audit_outputs", "production_learning")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(PROD, "inventory"), exist_ok=True)
cfg = json.load(open(os.path.join(DEV, "audit_outputs", "nexus_canary_env_rc3.json"), encoding="utf-8"))
for k, v in cfg.items():
    if k != "_note":
        os.environ[k] = v
root = PROD
os.environ.update({"NEXUS_DATA_ROOT": root, "NEXUS_REPORT_DIR": os.path.join(root, "reports"), "KB_DB_PATH": os.path.join(root, "kb", "hsd_kb.sqlite"),
                   "NEXUS_BULK_LEARNING_DIR": os.path.join(root, "bulk"), "AUTOHSD_RUN_ROOT": os.path.join(root, "runs"),
                   "NEXUS_AXON_TEMP_DIR": os.path.join(root, "temporary", "axon")})
import secrets
os.environ["SESSION_SECRET"] = secrets.token_urlsafe(48)
sys.path.insert(0, os.getcwd())
from app.hsdes_client import HSDESClient
from platform_taxonomy import normalize_platform

QUERIES = [("16026853717", "Q1"), ("16027811005", "Q2"), ("16022833305", "Q3"), ("14012297882", "Q4")]
PAGE = 100
CAP = int(os.environ.get("PL_ROW_CAP", "20000"))
PAUSE = float(os.environ.get("PL_PAGE_PAUSE_S", "0.6"))


def g(row, *names):
    for n in names:
        if row.get(n) not in (None, ""):
            return str(row[n])
    for n in names:
        for k, v in row.items():
            if v not in (None, "") and k.endswith("." + n):
                return str(v)
    return ""


async def fetch_query(client, qid):
    rows, state, start, pages, meta_keys = [], "SUCCESS", 0, 0, set()
    url = f"{client.base}/query/{qid}"
    while len(rows) < CAP:
        try:
            data = await client._get_json(url, {"start_at": start, "max_results": PAGE})
        except Exception as exc:
            msg = f"{type(exc).__name__}"
            state = "THROTTLED_OR_ERROR:" + msg
            resp = getattr(exc, "response", None)
            if resp is not None:
                state += f":HTTP{getattr(resp, 'status_code', '')}"
            break
        if isinstance(data, dict):
            meta_keys |= {k for k in data.keys() if k != "data"}
        page = (data or {}).get("data") if isinstance(data, dict) else data
        page = page or []
        pages += 1
        if not page:
            break
        rows.extend(r for r in page if isinstance(r, dict) or r)
        if len(page) < PAGE:
            break
        start += PAGE
        await asyncio.sleep(PAUSE)
    if len(rows) >= CAP:
        state = "CAPPED_AT_%d" % CAP
    return rows, state, pages, meta_keys


async def main():
    client = HSDESClient()
    inventory, union = [], collections.OrderedDict()
    keyset = collections.Counter()
    for qid, label in QUERIES:
        t0 = time.time()
        rows, state, pages, meta = await fetch_query(client, qid)
        with open(os.path.join(PROD, "inventory", f"raw_{qid}.jsonl"), "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, default=str) + "\n")
        ids = []
        plat, comp, stat, rel, upd = (collections.Counter() for _ in range(5))
        upd_vals = []
        for r in rows:
            row = r if isinstance(r, dict) else {"id": str(r)}
            keyset.update(row.keys())
            hid = str(row.get("id") or row.get("hsd_id") or "")
            if not hid:
                continue
            ids.append(hid)
            title = g(row, "title", "subject")
            platform = normalize_platform(" ".join([g(row, "family", "soc_family", "family_affected"), title, g(row, "tag")])) or ""
            component = g(row, "component", "subcomponent")
            status = g(row, "status")
            release = g(row, "release", "release_affected")
            updated = g(row, "updated_date", "last_updated", "updated_on", "updated", "last_modified", "submitted_date", "created_date")
            plat[platform or "UNKNOWN"] += 1; comp[component or "UNKNOWN"] += 1; stat[status or "UNKNOWN"] += 1; rel[release or "UNKNOWN"] += 1
            if updated:
                upd_vals.append(updated)
            ent = union.setdefault(hid, {"hsd_id": hid, "queries": [], "platform": platform, "component": component, "status": status, "release": release, "last_modified": updated,
                                         "attachments_available": "UNKNOWN_UNTIL_STAGE3"})
            ent["queries"].append(label + ":" + qid)
        top = lambda c: ";".join(f"{k}={v}" for k, v in c.most_common(6))
        inventory.append({"query_id": qid, "query_label": label, "query_name": "(not exposed by REST row; metadata keys: %s)" % ",".join(sorted(meta)) if meta else "(not exposed)",
                          "execution_result": state, "pages": pages, "total_records": len(rows), "unique_hsd_ids": len(set(ids)),
                          "platform": top(plat), "domain_component": top(comp), "status": top(stat), "release": top(rel),
                          "attachments_available": "UNKNOWN_UNTIL_STAGE3", "last_modification_min": min(upd_vals) if upd_vals else "", "last_modification_max": max(upd_vals) if upd_vals else "",
                          "seconds": round(time.time() - t0, 1)})
        print(qid, state, "rows", len(rows), "unique", len(set(ids)), "pages", pages, flush=True)
    with open(os.path.join(OUT, "query_inventory.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(inventory[0].keys()))
        w.writeheader(); w.writerows(inventory)
    with open(os.path.join(OUT, "deduplicated_hsds.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["hsd_id", "queries", "n_queries", "platform", "component", "status", "release", "last_modified", "attachments_available"])
        w.writeheader()
        for e in union.values():
            w.writerow({**e, "queries": "|".join(e["queries"]), "n_queries": len(set(q.split(":")[0] for q in e["queries"]))})
    raw_total = sum(i["total_records"] for i in inventory)
    cross = sum(1 for e in union.values() if len(set(e["queries"])) > 1)
    print(json.dumps({"raw_records": raw_total, "unique_hsds": len(union), "duplicate_records": raw_total - len(union), "cross_query_hsds": cross,
                      "row_keys_seen": dict(keyset.most_common(40))}, indent=1))


asyncio.run(main())
