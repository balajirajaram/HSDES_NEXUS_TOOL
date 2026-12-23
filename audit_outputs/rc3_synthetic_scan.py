"""Generate synthetic outputs (raw result, reports, checkpoint, KB dump) from the rc.3 code path with unique sentinel
credentials, write them to an output dir, and report sentinel counts only. Run the secret scanner on that dir afterwards."""
import asyncio, json, os, sqlite3, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development",
                   "HSDES_WRITE_ENABLED": "false", "AUTOHSD_ALLOW_SSH_COLLECTION": "false"})
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.environ["KB_DB_PATH"] = os.path.join(out, "kb.sqlite")
from app import analyzer
from app.report_html import render_structured_report_html
from app import attachment_coverage as ac
S = {k: f"Snt{k}Zq7!{k[::-1]}9" for k in ("desc", "comment", "raw", "att", "art", "log")}
target = {"id": "99000000777", "title": "[Cluster][CWF_AP] hang", "family": "Birch Stream Platform", "status": "open",
          "description": f"console root@node-1's password: {S['desc']}\nMCA bank 6 status 0xBA0000004A000402",
          "full_text": f"root@node-1's password: {S['desc']}\npassword: {S['comment']}",
          "comments": [f"password: {S['comment']}"], "comments_structured": [{"author": "p", "ts": "1", "text": f"password: {S['comment']}"}],
          "raw": {"description": f"root@node-1's password: {S['raw']}", "comments": f"++++1 p password = {S['raw']}", "tenant": "server_platf"}}

class C:
    enabled = True; enumeration_state = "SUCCESS"; retrieval_operational_states = []; _rctx = None; base = "x"; last_attachment_report = []
    async def get_article(self, i): return target
    async def list_attachments(self, i, tenant=""): return [{"id": "100", "name": "ok.txt"}, {"id": "200", "name": "big.txt"}]
    def attachment_ids(self, t): return []
    async def search_similar(self, s, limit=8): return []
    async def fetch_attachment_text(self, t, attachments=None, **k):
        m = ac.marker(ac.REASON_FILE_CAP, 8000000, 45000000)
        return (f"### attachment 100:ok.txt\nssh: root@n's password: {S['att']}\nMCACOD 0x0402 MSCOD 0x4A00 Bank 6\n"
                f"### attachment 200:big.txt {m}\nPassword: {S['art']}\nAuthorization: Bearer {S['art']}{S['art']}\n")

r = asyncio.run(analyzer.analyze("99000000777", "hang", target_override=target, preloaded_target=target,
                                 log_text=f"user@host password: {S['log']}\nmce bank 6", fetch_attachments=True,
                                 follow_transferred=False, client_override=C(), persist_knowledge=True))
open(os.path.join(out, "raw_result.json"), "w", encoding="utf-8").write(json.dumps(r, default=str, indent=1))
open(os.path.join(out, "report.md"), "w", encoding="utf-8").write(r["report_markdown"])
open(os.path.join(out, "report.html"), "w", encoding="utf-8").write(render_structured_report_html(r, title="t"))
open(os.path.join(out, "checkpoint.json"), "w", encoding="utf-8").write(json.dumps({"case": "99000000777", "status": "COMPLETED", "analysis_partial": r["analysis_partial"], "verdict_blockers": r["verdict_blockers"]}))
con = sqlite3.connect(os.environ["KB_DB_PATH"]); dump = "\n".join(con.iterdump()); con.close()
open(os.path.join(out, "kb_dump.sql"), "w", encoding="utf-8").write(dump)
tot = {}
for name in os.listdir(out):
    if name.endswith(".sqlite"): continue
    text = open(os.path.join(out, name), encoding="utf-8", errors="replace").read()
    tot[name] = sum(text.count(v) for v in S.values())
print("sentinel matches per synthetic output:", tot, "TOTAL", sum(tot.values()))
