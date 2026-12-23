import glob, json, os, re
pat = re.compile(r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}")
p = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data_rc2", "runs", "canary_16031736237.json")
d = json.load(open(p, encoding="utf-8"))
def walk(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(x, str):
        for m in pat.finditer(x):
            s = max(0, m.start() - 40)
            ctx = x[s:m.start()].replace("\n", " ")[-40:]
            yield path, len(m.group(0)), ctx
seen = {}
for path, n, ctx in walk(d):
    key = re.sub(r"\[\d+\]", "[]", path)
    seen.setdefault(key, []).append((n, ctx))
for k, v in seen.items():
    print(k, "matches:", len(v), "| sample prefix context:", repr(v[0][1]))
md = d.get("report_markdown", "")
print("in report_markdown:", len(pat.findall(md)))
