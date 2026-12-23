import json, os, re, sys
sys.path.insert(0, os.getcwd())
from app.redaction import redact_text
pat = re.compile(r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}")
p = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data_rc2", "runs", "canary_16031736237.json")
d = json.load(open(p, encoding="utf-8"))
def shape(s): return "".join("A" if c.isupper() else "a" if c.islower() else "9" if c.isdigit() else c if c in " :='<>&;/\\\"" else "#" for c in s)
seen = 0
for path, text in [("desc", d["target"]["raw"].get("description", "")), ("att", "\n".join(str(a.get("content") or "") for a in d["artifact_retrieval"]))]:
    for m in pat.finditer(text):
        ctx = text[max(0, m.start() - 25): m.end() + 12]
        print(path, "ORIG ctx shape:", shape(ctx))
        print(path, "REDACTED ctx shape:", shape(redact_text(ctx)))
        seen += 1
        if seen >= 3: sys.exit()
