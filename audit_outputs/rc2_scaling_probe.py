"""Offline scaling probe (no network): time analyze_log / triage_logs on synthetic text built from Golden fixtures."""
import glob
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.getcwd())
os.environ.update({"PYTHON_DOTENV_DISABLED": "1", "NEXUS_RUNTIME_MODE": "development",
                   "KB_DB_PATH": os.path.join(tempfile.mkdtemp(), "kb.sqlite")})
from app.log_analyzer import analyze_log  # noqa: E402
from app.log_triage import triage_logs  # noqa: E402

texts = []
for p in glob.glob("golden_cases/**/*.json", recursive=True):
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    t = d.get("log_text") or ""
    if len(t) > 2000:
        texts.append(t)
texts.sort(key=len, reverse=True)
seed = "\n".join(texts[:6])
seed_lines = seed.count("\n") + 1
print("seed lines", seed_lines)
noise = "\n".join(f"2026-09-08 15:{i%60:02d}:{i%60:02d} kernel: EDAC MC0: 1 CE memory read error on CPU_SrcID#0_Ha#0_Chan#1_DIMM#0 (addr 0x{i:08x})" for i in range(20000))
for target in (10000, 30000, 60000):
    reps = max(1, target // (seed_lines + 20000))
    text = ("\n".join([seed, noise] * reps)) if reps else seed
    n = text.count("\n") + 1
    t0 = time.perf_counter(); analyze_log(text); a = time.perf_counter() - t0
    t0 = time.perf_counter(); triage_logs(text); b = time.perf_counter() - t0
    print(f"lines={n:>7} analyze_log={a:7.2f}s triage_logs={b:7.2f}s")
