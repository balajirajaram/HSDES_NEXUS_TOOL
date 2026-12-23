import os, sys, time, re, glob, json
sys.path.insert(0, os.getcwd())
from app.redaction import redact_text, redact_deep
S = "ZqSentinelA9!x"
cases = [f"root@node's password: {S}", f"user@host password: {S}", f"Password for lab: {S}", f"password = {S}", f"passwd:{S}",
         f"pwd={S}", f"api_key={S}", f"Authorization: Bearer {S}{S}", f"Cookie: sid={S}; other=1", f"https://u:{S}@host/x",
         "-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----", '{"password": "' + S + '"}', f"client secret: {S}{S}",
         "root@node's password: Permission denied, please try again.", "Password: ", "password policy unchanged", "token: 0x1a2b3c4d5e",
         "MCACOD 0x0402 MSCOD 0x4A00 status 0xBA0000004A000402 bank 6 PORT_ID 0x502c BDF 0000:3a:00.0 10.1.2.3 BIOS 2.3.4 POST 0xB0",
         "pwd: /home/user"]
for c in cases:
    print(repr(redact_text(c))[:110], "| leaked" if S in redact_text(c) else "")
p = glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "archive", "*", "data", "runs", "canary_16031734105.json"))[0]
d = json.load(open(p, encoding="utf-8"))
t = "\n".join(str(i.get("content") or "") for i in d["artifact_retrieval"] if i.get("content"))
t0 = time.perf_counter(); r = redact_text(t); print("12MB redact seconds", round(time.perf_counter() - t0, 2), "changed", r != t, "len diff", len(r) - len(t))
