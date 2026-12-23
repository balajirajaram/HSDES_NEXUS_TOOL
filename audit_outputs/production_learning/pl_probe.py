"""Probe: time one small page of a saved query with a long read timeout (read-only GET, single attempt per size)."""
import json, os, sys, time, secrets
DEV = os.environ["PL_DEV_ROOT"]; PROD = os.environ["PL_PROD_ROOT"]
cfg = json.load(open(os.path.join(DEV, "audit_outputs", "nexus_canary_env_rc3.json"), encoding="utf-8"))
for k, v in cfg.items():
    if k != "_note": os.environ[k] = v
os.environ.update({"NEXUS_DATA_ROOT": PROD, "NEXUS_REPORT_DIR": os.path.join(PROD, "reports"), "KB_DB_PATH": os.path.join(PROD, "kb", "hsd_kb.sqlite"),
                   "NEXUS_BULK_LEARNING_DIR": os.path.join(PROD, "bulk"), "AUTOHSD_RUN_ROOT": os.path.join(PROD, "runs"),
                   "NEXUS_AXON_TEMP_DIR": os.path.join(PROD, "temporary", "axon"), "SESSION_SECRET": secrets.token_urlsafe(48)})
sys.path.insert(0, os.getcwd())
import requests
from app.hsdes_client import HSDESClient
c = HSDESClient()
for qid in sys.argv[1:]:
    for size in (10,):
        url = f"{c.base}/query/{qid}"
        t0 = time.time()
        try:
            r = requests.get(url, params={"start_at": 0, "max_results": size}, auth=c._kerberos_auth(), verify=c._tls_settings.requests_verify,
                             headers={"Content-type": "application/json"}, timeout=(10, 240))
            body = r.json() if r.ok else {}
            rows = body.get("data") if isinstance(body, dict) else None
            print(qid, "size", size, "HTTP", r.status_code, "seconds", round(time.time() - t0, 1), "rows", len(rows or []), "top-level keys", sorted(k for k in body.keys()) if isinstance(body, dict) else "-", flush=True)
        except Exception as exc:
            print(qid, "size", size, "ERR", type(exc).__name__, "seconds", round(time.time() - t0, 1), flush=True)
        time.sleep(2)
