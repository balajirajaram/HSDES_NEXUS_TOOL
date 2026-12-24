"""Bounded process-level worker for expensive CPU operations (resilience).

Runs an importable, module-level callable in a child process with a HARD
wall-clock limit. Because the child is a separate OS process, a GIL-heavy pure
Python loop that ignores async timeouts is still forcibly terminated. The parent
NEXUS process always survives; a timeout/crash never becomes "no evidence".

The child is ANALYSIS-ONLY: it receives a dotted function path plus picklable
args only. No client, credentials, posting capability, SSH authorization or
secrets are passed to it.
"""
from __future__ import annotations

import importlib
import multiprocessing as mp
import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

SUCCESS = "SUCCESS"
PARTIAL = "PARTIAL"
PROCESS_TIMEOUT = "PROCESS_TIMEOUT"
PROCESS_FAILED = "PROCESS_FAILED"
WORKER_CRASHED = "WORKER_CRASHED"
NOT_EXECUTED = "NOT_EXECUTED"
UNSAFE_DISABLED = "UNSAFE_DISABLED"

_ALLOWED_TARGETS = {
    "app.log_analyzer.analyze_log",
    "app.intent_router.dispatch_serializable",
    "app.process_worker._op_fast",
    "app.process_worker._op_busy",
    "app.process_worker._op_crash",
    "app.process_worker._op_bytes",
    "app.process_worker._op_env",
}
_SENSITIVE_ENV_MARKERS = ("TOKEN", "PASSWORD", "SECRET", "CREDENTIAL", "COOKIE",
                          "AUTHORIZATION", "KERBEROS", "SSH", "BEARER")
_ACTIVE_LOCK = threading.Lock()
_ACTIVE_WORKERS: Dict[str, mp.Process] = {}


@dataclass
class WorkerResult:
    status: str = NOT_EXECUTED
    value: Any = None
    error: str = ""
    duration_ms: int = 0
    stage: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"status": self.status, "error": self.error,
                "duration_ms": self.duration_ms, "stage": self.stage}


def _entry(func_path: str, args: Tuple, kwargs: Optional[Dict], sender) -> None:
    """Child entry point. Removes inherited credential variables before imports."""
    try:
        for key in list(os.environ):
            if any(marker in key.upper() for marker in _SENSITIVE_ENV_MARKERS):
                os.environ.pop(key, None)
        mod_name, _, fn_name = func_path.rpartition(".")
        fn = getattr(importlib.import_module(mod_name), fn_name)
        out = fn(*args, **(kwargs or {}))
        sender.send((SUCCESS, out, ""))
    except Exception as exc:  # reported to parent, never crashes parent
        try:
            sender.send((PROCESS_FAILED, None, f"{type(exc).__name__}: {exc}"))
        except Exception:
            pass
    finally:
        sender.close()


def run_bounded(func_path: str, args: Tuple = (), kwargs: Optional[Dict] = None,
                timeout_s: float = 60.0, stage: str = "", *,
                _worker_id: str = "", _cancel_event: Optional[threading.Event] = None) -> WorkerResult:
    """Run ``func_path(*args, **kwargs)`` in a child process bounded by ``timeout_s``.

    Guarantees: the child is dead before returning (no orphan), and the parent
    survives timeouts, crashes and exceptions.
    """
    if func_path not in _ALLOWED_TARGETS:
        return WorkerResult(UNSAFE_DISABLED, None, "worker target is not allowlisted", 0, stage)
    ctx = mp.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_entry, args=(func_path, args, kwargs, sender), daemon=True)
    t0 = time.perf_counter()
    try:
        p.start()
        sender.close()
        if _worker_id:
            with _ACTIVE_LOCK:
                _ACTIVE_WORKERS[_worker_id] = p
        deadline = t0 + max(0.0, timeout_s)
        payload = None
        while time.perf_counter() < deadline:
            if _cancel_event is not None and _cancel_event.is_set():
                if p.is_alive():
                    p.terminate()
                    p.join(5)
                    if p.is_alive():
                        p.kill()
                        p.join(2)
                dur = int((time.perf_counter() - t0) * 1000)
                return WorkerResult(PROCESS_TIMEOUT, None, "parent cancelled worker", dur, stage)
            remaining = max(0.0, deadline - time.perf_counter())
            if receiver.poll(min(0.05, remaining)):
                try:
                    payload = receiver.recv()
                except EOFError:
                    payload = None
                break
            if not p.is_alive():
                break
        if payload is None and p.is_alive():
            p.terminate()
            p.join(5)
            if p.is_alive():
                try:
                    p.kill()
                except Exception:
                    pass
                p.join(2)
            dur = int((time.perf_counter() - t0) * 1000)
            return WorkerResult(PROCESS_TIMEOUT, None, "wall-clock limit exceeded", dur, stage)
        if payload is None and receiver.poll(0):
            try:
                payload = receiver.recv()
            except EOFError:
                payload = None
        p.join(max(0.0, deadline - time.perf_counter()))
        if p.is_alive():
            p.terminate()
            p.join(5)
            if p.is_alive():
                p.kill()
                p.join(2)
            dur = int((time.perf_counter() - t0) * 1000)
            return WorkerResult(PROCESS_TIMEOUT, None, "worker did not exit after result", dur, stage)
        dur = int((time.perf_counter() - t0) * 1000)
        if payload is None:
            return WorkerResult(WORKER_CRASHED, None, f"exitcode={p.exitcode}; no result returned", dur, stage)
        status, value, err = payload
        return WorkerResult(status, value, err, dur, stage)
    finally:
        if _worker_id:
            with _ACTIVE_LOCK:
                _ACTIVE_WORKERS.pop(_worker_id, None)
        try:
            receiver.close()
        except Exception:
            pass
        try:
            sender.close()
        except Exception:
            pass


def active_worker_count() -> int:
    with _ACTIVE_LOCK:
        return sum(1 for process in _ACTIVE_WORKERS.values() if process.is_alive())


async def run_bounded_async(func_path: str, args: Tuple = (), kwargs: Optional[Dict] = None,
                            timeout_s: float = 60.0, stage: str = "") -> WorkerResult:
    """Async wrapper that terminates the child when the parent task is cancelled."""
    import asyncio

    worker_id = uuid.uuid4().hex
    cancel_event = threading.Event()
    task = asyncio.create_task(asyncio.to_thread(
        run_bounded, func_path, args, kwargs, timeout_s, stage,
        _worker_id=worker_id, _cancel_event=cancel_event))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        cancel_event.set()
        try:
            await asyncio.shield(task)
        except Exception:
            pass
        raise


# ---- Importable self-test ops (module-level so spawn can import them) ----
def _op_fast(x: int) -> int:
    return x * 2


def _op_busy(seconds: float) -> int:
    """GIL-heavy pure-Python spin; ignores async timeouts by design."""
    end = time.perf_counter() + seconds
    n = 0
    while time.perf_counter() < end:
        n += 1
    return n


def _op_crash() -> None:
    raise RuntimeError("intentional worker crash")


def _op_bytes(size: int) -> bytes:
    return b"x" * size


def _op_env(name: str) -> Optional[str]:
    return os.environ.get(name)
