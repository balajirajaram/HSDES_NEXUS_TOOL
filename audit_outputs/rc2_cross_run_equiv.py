import glob, json, os, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development",
                   "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app.error_injection import correlate_cross_run
p = glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "archive", "*", "data", "runs", "canary_16031734105.json"))[0]
d = json.load(open(p, encoding="utf-8"))
text = "\n".join(str(i.get("content") or "") for i in d["artifact_retrieval"] if i.get("content"))
new = correlate_cross_run(text, d["target"], decoded=d["log_findings"]["decoded"], product="CWF")
old = d["log_findings"]["cross_run"]
print("identical to archived rc1 output:", json.dumps(new, sort_keys=True, default=str) == json.dumps(old, sort_keys=True, default=str))
