import json, os, re
pat = re.compile(r"(?i)\b(?:password|passwd|pwd)\b[ \t]*[:=][ \t]*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}")
p = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data_rc3", "runs", "canary_16031736237.json")
d = json.load(open(p, encoding="utf-8"))
dump = json.dumps(d, default=str)
print("harness-style matches in json.dumps:", len(pat.findall(dump)))
def mask(s): return re.sub(r"[A-Za-z]", "a", re.sub(r"[0-9]", "9", s))
def walk(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items(): yield from walk(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from walk(v, f"{path}[{i}]")
    elif isinstance(x, str):
        for m in pat.finditer(x):
            yield path, x[max(0, m.start() - 30):m.end() + 5]
n = 0
for path, ctx in walk(d):
    print(re.sub(r"\[\d+\]", "[]", path), "|", repr(mask(ctx)))
    n += 1
    if n >= 8: break
# marker for escaped-newline case
print("matches in report_markdown:", len(pat.findall(d.get("report_markdown", ""))))
