import json, os, collections
p = os.path.join(os.environ["PL_PROD_ROOT"], "inventory", "raw_16022833305.jsonl")
rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
print(len(rows), "rows; first row keys with non-empty values:")
for k, v in rows[0].items():
    print(" ", k, "=", str(v)[:90].replace("\n", " "))
for f in ("platform", "domain", "status", "reason", "status_reason", "report_type", "tag", "reproducibility", "suspect_area", "team_found", "phase_found", "product_found", "priority"):
    print(f, dict(collections.Counter(str(r.get(f)) for r in rows).most_common(6)))
print("title lens", sorted(len(str(r.get("title") or "")) for r in rows))
print("exec_summary non-empty", sum(1 for r in rows if r.get("executive_summary")))
