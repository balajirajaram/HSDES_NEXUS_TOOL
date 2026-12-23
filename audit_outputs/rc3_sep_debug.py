import json, os, re
pat = re.compile(r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?(?!\[REDACTED\]|<)[^\s\"',;|<>]{6,}")
p = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data_rc2", "runs", "canary_16031736237.json")
d = json.load(open(p, encoding="utf-8"))
def kind(c):
    return "LF" if c == "\n" else "CR" if c == "\r" else "SPACE" if c == " " else "TAB" if c == "\t" else "NBSP" if c == "\xa0" else "OTHER"
for path, text in [("raw.description", d["target"]["raw"].get("description", "")), ("raw.comments", str(d["target"]["raw"].get("comments", ""))),
                   ("attachment", "\n".join(str(a.get("content") or "") for a in d["artifact_retrieval"]))]:
    for m in pat.finditer(text):
        after = text[text.lower().find("password", m.start()) + 8:m.end()]
        seps = []
        for c in after:
            if c in ":=" : seps.append(c); continue
            if c.isspace(): seps.append(kind(c)); continue
            break
        print(path, "chars between 'password' and value:", seps, "| value starts on same line:", "LF" not in seps and "CR" not in seps)
