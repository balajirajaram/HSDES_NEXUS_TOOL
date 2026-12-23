import json, os, re
cp = json.load(open(os.path.join("audit_outputs", "NEXUS_RC3_CANARY_CHECKPOINT.json"), encoding="utf-8-sig"))
for hid, e in cp["cases"].items():
    d = json.load(open(e["raw_result_path"], encoding="utf-8"))
    for a in d.get("artifact_retrieval") or []:
        if a.get("source") == "LOG_EXTRACTOR":
            det = str(a.get("details") or "")
            det = re.sub(r"[0-9]{6,}", "<n>", det)[:170]
            print(hid, a.get("state"), "| category:", a.get("failure_category"), "| tls_verified:", a.get("tls_verified"), "| attempts:", [(x.get("category"), x.get("result")) for x in (a.get("attempts") or [])], "| detail:", det)
    print("   health tls at start:", e.get("tls_configured_at_start"))
