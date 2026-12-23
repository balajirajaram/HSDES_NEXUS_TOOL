"""Fail-before probe: canary-shaped synthetic scenario against whichever `app` is on sys.path. Prints sentinel counts only."""
import asyncio, json, os, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development", "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app import analyzer
S = {"desc": "RC3SentDescQ7!aa", "raw": "RC3SentRawQ7!cc", "att": "RC3SentAttachQ7!dd"}
target = {"id": "99000000777", "title": "[GNR] hang", "family": "GNR", "status": "open",
          "description": f"root@node-1's password: {S['desc']}", "full_text": f"root@node-1's password: {S['desc']}",
          "comments": [], "comments_structured": [], "raw": {"description": f"root@node-1's password: {S['raw']}", "tenant": "server_platf"}}

class C:
    enabled = True; enumeration_state = "SUCCESS"; retrieval_operational_states = []; _rctx = None; base = "x"; last_attachment_report = []
    async def get_article(self, i): return target
    async def list_attachments(self, i, tenant=""): return [{"id": "100", "name": "ok.txt"}]
    def attachment_ids(self, t): return []
    async def search_similar(self, s, limit=8): return []
    async def fetch_attachment_text(self, t, attachments=None, **k): return f"### attachment 100:ok.txt\nroot@n's password: {S['att']}\nMCACOD 0x0402 Bank 6\n"

r = asyncio.run(analyzer.analyze("99000000777", "hang", target_override=target, preloaded_target=target, fetch_attachments=True,
                                 follow_transferred=False, client_override=C(), persist_knowledge=False))
blob = json.dumps(r, default=str)
print({k: blob.count(v) for k, v in S.items()})
