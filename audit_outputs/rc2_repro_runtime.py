"""Offline reproduction of the canary's 70-minute runtime from the archived result (no network, no HSDES).

Rebuilds the combined attachment text from the archived artifact_retrieval record and times the decode
stages. faulthandler dumps the Python stack if a stage exceeds a threshold, revealing the hotspot.
Never prints log content.
"""
import faulthandler
import glob
import json
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development",
                   "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
STAGE = sys.argv[1] if len(sys.argv) > 1 else "analyze_log"
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else 240.0

path = glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "archive", "*", "data", "runs",
                              "canary_16031734105.json"))[0]
d = json.load(open(path, encoding="utf-8"))
parts = [str(i.get("content") or "") for i in d["artifact_retrieval"] if i.get("content")]
text = "\n".join(parts)
print(f"combined chars={len(text):,} lines={text.count(chr(10)) + 1:,} parts={len(parts)}", flush=True)

from app.log_analyzer import analyze_log  # noqa: E402
from app.log_triage import triage_logs  # noqa: E402
from app.error_injection import detect_injection, correlate_cross_run  # noqa: E402

target = d["target"]
fn = {"analyze_log": lambda: analyze_log(text),
      "triage_logs": lambda: triage_logs(text, product="CWF"),
      "detect_injection": lambda: detect_injection(text, target),
      "cross_run": lambda: correlate_cross_run(text, target, decoded=d["log_findings"]["decoded"], product="CWF"),
      }[STAGE]
faulthandler.dump_traceback_later(min(LIMIT, 120), repeat=True, file=sys.stderr)
t0 = time.perf_counter()
box = {}
th = threading.Thread(target=lambda: box.setdefault("v", fn()), daemon=True)
th.start()
th.join(LIMIT)
print(f"STAGE={STAGE} elapsed={time.perf_counter() - t0:.1f}s finished={not th.is_alive()}", flush=True)
os._exit(0)
