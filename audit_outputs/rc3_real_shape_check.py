import json, os, re, sys, time
sys.path.insert(0, os.getcwd())
from app.redaction import redact_deep
pat = re.compile(r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}")
p = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data_rc2", "runs", "canary_16031736237.json")
d = json.load(open(p, encoding="utf-8"))
before = len(pat.findall(json.dumps(d, default=str)))
t0 = time.perf_counter(); r = redact_deep(d); dt = time.perf_counter() - t0
after = len(pat.findall(json.dumps(r, default=str)))
print("harness-pattern matches before:", before, "after:", after, "redact_deep seconds:", round(dt, 1))
