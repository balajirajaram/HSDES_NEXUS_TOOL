"""Portable NEXUS installation verifier.

Usage:
    python verify_install.py [--root <NEXUS checkout>] [--port 8765]

Starts the application with the current interpreter (the fresh employee venv),
checks health and read-only endpoints, then stops it and reports PASS/FAIL.
No credentials are required and no external network call is made.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


def get(url: str, timeout: float = 8):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return None, str(e)


def main() -> int:
    here = pathlib.Path(__file__).resolve().parent
    # The script may live in <repo>/scripts/ or at the repo root.
    default_root = here.parent if here.name.lower() == "scripts" else here
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(default_root))
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    root = pathlib.Path(args.root).resolve()
    if not (root / "app" / "main.py").is_file():
        print(json.dumps({"error": "NEXUS_ROOT_INVALID", "root": str(root)}))
        return 2

    scratch = pathlib.Path(tempfile.mkdtemp(prefix="nexus_verify_"))
    (scratch / "kb").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({
        "PYTHONPATH": str(root),
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHON_DOTENV_DISABLED": "1",
        "NEXUS_RUNTIME_MODE": "development",
        "NEXUS_DATA_ROOT": str(scratch),
        "KB_DB_PATH": str(scratch / "kb" / "hsd_kb.sqlite"),
        "NEXUS_DATA_ACL_VERIFIED": "true",
    })
    log = open(scratch / "startup.log", "wb")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(args.port)],
        cwd=str(root), env=env, stdout=log, stderr=subprocess.STDOUT)

    base = f"http://127.0.0.1:{args.port}"
    health = None
    deadline = time.time() + 60
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        status, body = get(base + "/api/health")
        if status == 200:
            try:
                health = json.loads(body)
                break
            except Exception:
                pass
        time.sleep(1)

    results = {}
    if health:
        for path in ("/", "/api/products", "/api/kb", "/api/bugscout/features", "/api/bugscout/runs"):
            results[path] = get(base + path)[0]
    results["/api/me (expected 401 before sign-in)"] = get(base + "/api/me")[0]
    results["POST /api/analyze unauthenticated (expected 401)"] = None
    try:
        req = urllib.request.Request(
            base + "/api/analyze",
            data=json.dumps({"hsd_id": "16031704251", "symptoms": "verifier"}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as r:
            results["POST /api/analyze unauthenticated (expected 401)"] = r.status
    except urllib.error.HTTPError as e:
        results["POST /api/analyze unauthenticated (expected 401)"] = e.code
    except Exception:
        pass

    proc.terminate()
    try:
        proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.wait()
    log.close()
    time.sleep(1)
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", args.port)); port_free = True
    except OSError:
        port_free = False
    finally:
        s.close()

    verdict = {
        "health_status": 200 if health else None,
        "commit_sha": health.get("commit_sha") if health else None,
        "read_only_mode": health.get("read_only_mode") if health else None,
        "mode": health.get("mode") if health else None,
        "endpoints": results,
        "port_released": port_free,
        "pass": bool(health and health.get("read_only_mode") and port_free
                     and results.get("/api/products") == 200
                     and results.get("POST /api/analyze unauthenticated (expected 401)") == 401),
    }
    print(json.dumps(verdict, indent=2, sort_keys=True))
    return 0 if verdict["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
