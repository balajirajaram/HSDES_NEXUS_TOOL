import json, os, re
pat = re.compile(r"(?i)\b(?:password|passwd|pwd)\b\s*[:=]\s*[\"']?(?!\[REDACTED\]|<)([^\s\"',;|<>]{6,})")
p = os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "data_rc2", "runs", "canary_16031736237.json")
d = json.load(open(p, encoding="utf-8"))
def shape(s):
    return "".join("A" if c.isupper() else "a" if c.islower() else "9" if c.isdigit() else "#" for c in s)
for name, text in (("description", d["target"]["raw"].get("description", "")), ("comments", json.dumps(d["target"]["raw"].get("comments", ""))),
                   ("attachment_content", "\n".join(str(a.get("content") or "") for a in d["artifact_retrieval"]))):
    for m in pat.finditer(text):
        tok = m.group(1)
        after = text[m.end():m.end() + 60]
        benign = [w for w in ("denied", "permission", "please", "prompt", "timeout", "incorrect", "authentication", "required", "expired", "failed", "less", "login", "ssh") if w in (tok + after).lower()]
        print(name, "len", len(tok), "benign_keywords_in_token_or_following_text:", benign)
