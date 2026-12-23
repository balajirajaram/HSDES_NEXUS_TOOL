"""User-facing checkpointed bulk-learning jobs. Credentials stay in process memory."""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from . import bulk_learning as bl
from . import retrieval_resilience as rr
from .config import config
from .hsdes_csv import parse_hsdes_csv
from .redaction import redact_deep

_HSD_ID = re.compile(r"^\d{8,12}$")
_QUERY_ID = re.compile(r"[?&]queryId=(\d{5,})", re.I)
_FORBIDDEN_EQL = re.compile(r"\b(insert|update|delete|drop|alter|truncate|merge|exec|execute|post|put)\b", re.I)


def parse_bulk_input(source_type: str, content: str) -> Dict[str, Any]:
    """Normalize one user-supplied source without performing retrieval."""
    kind = str(source_type or "").strip().lower()
    text = str(content or "").strip()
    base: Dict[str, Any] = {"source_type": kind, "source": text, "ids": [],
                            "duplicates": 0, "invalid_ids": []}
    if kind in {"list", "plain_list", "ids"}:
        raw = re.split(r"[,;\s]+", text) if text else []
        accepted = []
        for item in raw:
            if not item:
                continue
            candidate = item.strip()
            if _HSD_ID.fullmatch(candidate):
                accepted.append(candidate)
            else:
                base["invalid_ids"].append(candidate)
        base.update(_unique(accepted))
        base["source_type"] = "list"
        return base
    if kind == "csv":
        parsed = parse_hsdes_csv(text)
        if parsed.get("error"):
            raise ValueError(parsed["error"])
        accepted = [str(row.get("hsd_id") or row.get("id") or "") for row in parsed["records"]]
        valid = [item for item in accepted if _HSD_ID.fullmatch(item)]
        base["invalid_ids"].extend(item for item in accepted if not _HSD_ID.fullmatch(item))
        base["invalid_ids"].extend(str(row.get("raw") or "") for row in parsed.get("rejected", []))
        base.update(_unique(valid))
        base["records"] = parsed["records"]
        base["id_column"] = parsed.get("id_column")
        base["source_type"] = "csv"
        return base
    if kind in {"saved_query", "query_url", "query"}:
        match = _QUERY_ID.search(text)
        query_id = match.group(1) if match else (text if re.fullmatch(r"\d{5,}", text) else "")
        if not query_id:
            raise ValueError("Provide an HSDES saved-query URL containing queryId or a query ID.")
        base.update({"source_type": "saved_query", "query_id": query_id})
        return base
    if kind == "eql":
        if not text or not text.lstrip().lower().startswith("select "):
            raise ValueError("EQL input must be a read-only SELECT query.")
        if ";" in text or _FORBIDDEN_EQL.search(text):
            raise ValueError("Only one read-only EQL SELECT statement is allowed.")
        base.update({"eql": text, "source_type": "eql"})
        return base
    raise ValueError("Input type must be saved_query, eql, csv, or list.")


def _unique(values: List[str]) -> Dict[str, Any]:
    seen, ids, duplicates = set(), [], 0
    for value in values:
        if value in seen:
            duplicates += 1
        else:
            seen.add(value)
            ids.append(value)
    return {"ids": ids, "duplicates": duplicates}


def _target_hash(target: Optional[Dict[str, Any]]) -> str:
    if not isinstance(target, dict):
        return ""
    raw = target.get("raw") if isinstance(target.get("raw"), dict) else {}
    material = {
        "id": target.get("hsd_id") or target.get("id"),
        "title": target.get("title"),
        "description": target.get("full_text") or target.get("description"),
        "comments": target.get("comments_structured") or target.get("comments"),
        "updated": raw.get("updated_at") or raw.get("modified_date") or raw.get("last_modified"),
    }
    return hashlib.sha256(json.dumps(material, sort_keys=True, default=str).encode()).hexdigest()


async def resolve_bulk_preview(source_type: str, content: str, *, client: Any,
                               manager: "BulkLearningJobManager", limit: int = 1000,
                               owner: str = "") -> Dict[str, Any]:
    """Resolve one source and compare completed checkpoints without starting analysis."""
    preview = parse_bulk_input(source_type, content)
    safe_limit = max(1, min(int(limit or 1000), 1000))
    if preview["source_type"] == "saved_query":
        raw_ids = await client.get_query_results(preview["query_id"], safe_limit)
        state = getattr(client, "last_retrieval_state", rr.SUCCESS)
        if state not in {rr.SUCCESS, rr.GENUINELY_NO_ATTACHMENTS}:
            raise RuntimeError(f"Saved-query discovery failed ({state}); preview was not treated as empty.")
        accepted = [str(value) for value in raw_ids]
        valid = [value for value in accepted if _HSD_ID.fullmatch(value)]
        preview["invalid_ids"].extend(value for value in accepted if not _HSD_ID.fullmatch(value))
        preview.update(_unique(valid))
    elif preview["source_type"] == "eql":
        raw_ids = await client.get_eql_results(preview["eql"], safe_limit)
        state = getattr(client, "last_retrieval_state", rr.SUCCESS)
        if state not in {rr.SUCCESS, rr.GENUINELY_NO_ATTACHMENTS}:
            raise RuntimeError(f"EQL discovery failed ({state}); preview was not treated as empty.")
        accepted = [str(value) for value in raw_ids]
        valid = [value for value in accepted if _HSD_ID.fullmatch(value)]
        preview["invalid_ids"].extend(value for value in accepted if not _HSD_ID.fullmatch(value))
        preview.update(_unique(valid))

    discovered = list(preview["ids"][:safe_limit])
    completed_index = manager.completed_index(owner=owner)
    already_completed: List[str] = []
    changed: List[str] = []
    requiring: List[str] = []
    for hsd_id in discovered:
        prior_hash = completed_index.get(hsd_id)
        if not prior_hash:
            requiring.append(hsd_id)
            continue
        try:
            current = await client.get_article(hsd_id)
        except Exception:
            requiring.append(hsd_id)
            continue
        if not isinstance(current, dict) or current.get("error"):
            requiring.append(hsd_id)
            continue
        current_hash = _target_hash(current)
        if current_hash and current_hash == prior_hash:
            already_completed.append(hsd_id)
        else:
            changed.append(hsd_id)
            requiring.append(hsd_id)

    resolved = {**preview, "discovered_ids": discovered, "ids": requiring,
                "cases_discovered": len(discovered), "already_completed": already_completed,
                "changed_since_completion": changed, "cases_requiring_analysis": len(requiring),
                "limit_applied": safe_limit}
    resolved["source_fingerprint"] = _fingerprint(resolved)
    return resolved


class BulkLearningJobManager:
    """Single-process job controller with atomic state and per-HSD checkpoints."""

    def __init__(self, root: str | Path, *, analyze_case: Optional[Callable[..., Awaitable[Dict[str, Any]]]] = None):
        self.root = Path(root)
        self.analyze_case = analyze_case
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._tasks: Dict[str, asyncio.Task] = {}
        self._pause: Dict[str, asyncio.Event] = {}
        self._stop: Dict[str, asyncio.Event] = {}
        self._client: Dict[str, Any] = {}
        self._inspect_case: Dict[str, Callable[..., Awaitable[Dict[str, Any]]]] = {}

    def _job_dir(self, job_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", job_id):
            raise ValueError("Invalid bulk job ID.")
        return self.root / job_id

    def completed_index(self, owner: str = "") -> Dict[str, str]:
        completed: Dict[str, str] = {}
        if not self.root.exists():
            return completed
        for path in self.root.glob("*/checkpoint.csv"):
            try:
                if owner:
                    state_path = path.parent / "state.json"
                    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
                    if state.get("owner") != owner:
                        continue
                with path.open(newline="", encoding="utf-8") as handle:
                    for row in csv.DictReader(handle):
                        if row.get("status") in {"DONE", "SKIPPED_COMPLETED", "SKIPPED_UNCHANGED"}:
                            hsd_id = str(row.get("hsd_id") or "")
                            if hsd_id:
                                completed[hsd_id] = str(row.get("content_hash") or "")
            except (OSError, csv.Error):
                continue
        return completed

    def _persist(self, job_id: str) -> None:
        directory = self._job_dir(job_id)
        directory.mkdir(parents=True, exist_ok=True)
        payload = redact_deep(dict(self._jobs[job_id]))
        temp = directory / "state.json.tmp"
        temp.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        temp.replace(directory / "state.json")

    def _load(self, job_id: str) -> Dict[str, Any]:
        if job_id in self._jobs:
            return self._jobs[job_id]
        state_path = self._job_dir(job_id) / "state.json"
        if not state_path.exists():
            raise KeyError("Bulk job not found.")
        job = json.loads(state_path.read_text(encoding="utf-8"))
        self._jobs[job_id] = job
        return job

    async def create_job(self, preview: Dict[str, Any], *, existing_job_id: Optional[str] = None,
                         owner: str = "") -> Dict[str, Any]:
        ids = list(preview.get("ids") or [])
        if not ids:
            raise ValueError("No valid HSD IDs remain to analyze.")
        if existing_job_id:
            job = self._load(existing_job_id)
            if owner and job.get("owner") != owner:
                raise PermissionError("Bulk job belongs to another user.")
            if job.get("source_fingerprint") != preview.get("source_fingerprint"):
                raise ValueError("Resume source does not match the saved job.")
            return await self.status(existing_job_id)
        job_id = uuid.uuid4().hex
        now = time.time()
        job = {
            "job_id": job_id, "owner": owner, "source": preview.get("source_type", "list"),
            "source_fingerprint": preview.get("source_fingerprint") or _fingerprint(preview),
            "ids": ids, "status": "PREVIEWED", "created_at": now, "updated_at": now,
            "checkpoint_status": "CREATED", "checkpoint_updated_at": now,
            "current_hsd": "", "capabilities_selected": [], "error": "",
            "counts": {key: 0 for key in ("total", "pending", "running", "completed",
                "partial", "failed", "throttled", "cached", "skipped")},
            "knowledge_classes": {name: 0 for name in bl.KNOWLEDGE_CLASSES},
            "source_summary": {key: preview.get(key) for key in
                ("duplicates", "invalid_ids", "query_id", "id_column")},
        }
        already_completed = list(preview.get("already_completed") or [])
        job["counts"]["total"] = int(preview.get("cases_discovered", len(ids)))
        job["counts"]["pending"] = len(ids)
        job["counts"]["skipped"] = len(already_completed)
        job["counts"]["completed"] = len(already_completed)
        self._jobs[job_id] = job
        self._pause[job_id] = asyncio.Event()
        self._pause[job_id].set()
        self._stop[job_id] = asyncio.Event()
        directory = self._job_dir(job_id)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "checkpoint.csv").write_text(
            "hsd_id,status,content_hash,knowledge_class,partial,retrieval_state,updated_at\n",
            encoding="utf-8")
        self._persist(job_id)
        return await self.status(job_id)

    async def start(self, job_id: str, *, analyze_case: Optional[Callable[..., Awaitable[Dict[str, Any]]]] = None,
                    client: Any = None,
                    inspect_case: Optional[Callable[..., Awaitable[Dict[str, Any]]]] = None) -> Dict[str, Any]:
        job = self._load(job_id)
        task = self._tasks.get(job_id)
        if task and not task.done():
            return await self.status(job_id)
        callback = analyze_case or self.analyze_case
        if callback is None:
            raise RuntimeError("Bulk analysis callback is not configured.")
        self._client[job_id] = client
        if inspect_case:
            self._inspect_case[job_id] = inspect_case
        self._stop[job_id] = asyncio.Event()
        self._pause[job_id] = asyncio.Event()
        self._pause[job_id].set()
        job["status"] = "RUNNING"
        job["updated_at"] = time.time()
        job["error"] = ""
        self._persist(job_id)
        self._tasks[job_id] = asyncio.create_task(self._run(job_id, callback))
        return await self.status(job_id)

    async def _run(self, job_id: str, analyze_case: Callable[..., Awaitable[Dict[str, Any]]]) -> None:
        job = self._load(job_id)
        directory = self._job_dir(job_id)
        ledger = bl.CheckpointLedger(str(directory / "checkpoint.csv"))
        cb = rr.CircuitBreaker(failure_threshold=config.NEXUS_CIRCUIT_FAILURE_THRESHOLD,
                       cooldown_s=config.NEXUS_CIRCUIT_COOLDOWN_S)
        try:
            for hsd_id in job["ids"]:
                if self._stop[job_id].is_set():
                    job["status"] = "STOPPED"
                    break
                if not self._pause[job_id].is_set():
                    job["status"] = "PAUSED"
                    break
                row = ledger.rows.get(hsd_id, {})
                job["current_hsd"] = hsd_id
                job["counts"]["pending"] = max(0, job["counts"]["pending"] - 1)
                job["counts"]["running"] = 1
                job["updated_at"] = time.time()
                self._persist(job_id)
                try:
                    target = None
                    inspect = self._inspect_case.get(job_id)
                    if inspect:
                        target = await inspect(hsd_id, self._client.get(job_id))
                    content_hash = _target_hash(target) if target else ""
                    if row.get("status") == "DONE" and content_hash and row.get("content_hash") == content_hash:
                        job["counts"]["skipped"] += 1
                        continue
                    if row.get("status") in {"DONE", "PARTIAL", "ERROR"}:
                        old_bucket = {"DONE": "completed", "PARTIAL": "partial", "ERROR": "failed"}[row["status"]]
                        job["counts"][old_bucket] = max(0, job["counts"][old_bucket] - 1)
                        old_class = row.get("knowledge_class")
                        if old_class in job["knowledge_classes"]:
                            job["knowledge_classes"][old_class] = max(0, job["knowledge_classes"][old_class] - 1)
                    running = bl.HSDOutcome(
                        hsd_id, "RUNNING", bl.INCOMPLETE_RETRIEVAL, content_hash,
                        False, False, None, notes="analysis in progress")
                    self._checkpoint(ledger, running, partial=True, retrieval_state="NOT_STARTED")
                    result = await analyze_case(hsd_id, client=self._client.get(job_id), preloaded_target=target,
                                                persist_knowledge=False)
                    frozen = _freeze_pass1(hsd_id, result, directory)
                    retrieval_state = _retrieval_state(result)
                    partial = bool(result.get("analysis_partial") or result.get("attachment_enumeration_state")
                                   in {"ENUMERATION_FAILED", "TICKET_FETCH_FAILED"}
                                   or retrieval_state not in {rr.SUCCESS, rr.GENUINELY_NO_ATTACHMENTS})
                    classification, comparison = _qualify_frozen(result, frozen)
                    content_hash = _target_hash(result.get("target")) or content_hash
                    outcome = bl.HSDOutcome(hsd_id, "DONE" if not partial else "PARTIAL",
                        classification, content_hash, bool(frozen.get("machine_evidence")),
                        bool(comparison.get("historical_present")), comparison.get("agrees"),
                        notes="machine-qualified; not human-validated")
                    self._checkpoint(ledger, outcome, partial=partial, retrieval_state=retrieval_state)
                    _append_namespace(directory, classification, {
                        "hsd_id": hsd_id, "content_hash": content_hash,
                        "pass1_snapshot": frozen, "pass2_historical_comparison": comparison,
                        "pass3_knowledge_class": classification,
                        "qualification": "machine-qualified; not human-validated"})
                    job["knowledge_classes"][classification] += 1
                    plan = result.get("autonomous_capability_plan") or {}
                    for cap in plan.get("selected", []):
                        name = cap.get("adapter") or cap.get("capability_id")
                        if name and name not in job["capabilities_selected"]:
                            job["capabilities_selected"].append(name)
                    operational = list((result.get("process_isolation") or {}).values()) + list(
                        (result.get("retrieval_operational_states") or []))
                    job["counts"]["cached"] += sum(1 for state in operational if state == "CACHE_HIT")
                    job["counts"]["partial"] += int(partial)
                    job["counts"]["completed"] += int(not partial)
                    job["counts"]["throttled"] += int(retrieval_state in {rr.THROTTLED, rr.RATE_LIMITED, rr.BACKEND_CIRCUIT_OPEN})
                    client = self._client.get(job_id)
                    client_context = getattr(client, "_rctx", None)
                    client_circuit_open = bool(
                        client_context and client_context.circuit.state == rr.OPEN)
                    if retrieval_state in {rr.THROTTLED, rr.RATE_LIMITED, rr.TIMEOUT, rr.SERVER_ERROR}:
                        cb.record_failure(retrieval_state)
                    else:
                        cb.record_success()
                    if (retrieval_state == rr.BACKEND_CIRCUIT_OPEN or client_circuit_open
                            or rr.batch_should_pause(cb)):
                        job["status"] = bl.BATCH_PAUSED_BACKEND_THROTTLING
                        break
                except asyncio.CancelledError:
                    job["status"] = "PAUSED"
                    raise
                except Exception as exc:
                    outcome = bl.HSDOutcome(hsd_id, "ERROR", bl.INCOMPLETE_RETRIEVAL, "", False, False, None,
                                            notes=type(exc).__name__)
                    self._checkpoint(ledger, outcome, partial=True, retrieval_state="UNKNOWN")
                    job["counts"]["failed"] += 1
                    job["counts"]["partial"] += 1
                    job["error"] = f"{hsd_id}: {type(exc).__name__}"
                finally:
                    job["counts"]["running"] = 0
                    job["current_hsd"] = ""
                    job["updated_at"] = time.time()
                    self._persist(job_id)
            else:
                job["status"] = "COMPLETED"
        finally:
            job["counts"]["running"] = 0
            job["updated_at"] = time.time()
            self._persist(job_id)

    def _checkpoint(self, ledger: bl.CheckpointLedger, outcome: bl.HSDOutcome, *,
                    partial: bool, retrieval_state: str) -> None:
        ledger.record(outcome)
        row_path = ledger.path
        rows = list(ledger.rows.values())
        fields = bl.CheckpointLedger._FIELDS
        temp = row_path.with_suffix(".csv.tmp")
        with temp.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                hsd_id = str(row.get("hsd_id") or "")
                saved = dict(row)
                if hsd_id == outcome.hsd_id:
                    saved["partial"] = partial
                    saved["retrieval_state"] = retrieval_state
                else:
                    saved.setdefault("partial", "")
                    saved.setdefault("retrieval_state", "")
                ledger.rows[hsd_id] = saved
                writer.writerow(saved)
        temp.replace(row_path)
        job_id = row_path.parent.name
        if job_id in self._jobs:
            self._jobs[job_id]["checkpoint_status"] = "SAVED"
            self._jobs[job_id]["checkpoint_updated_at"] = time.time()

    async def pause(self, job_id: str) -> Dict[str, Any]:
        self._load(job_id)
        if job_id in self._pause:
            self._pause[job_id].clear()
        if not self._tasks.get(job_id) or self._tasks[job_id].done():
            self._jobs[job_id]["status"] = "PAUSED"
            self._persist(job_id)
        return await self.status(job_id)

    async def resume(self, job_id: str, **kwargs: Any) -> Dict[str, Any]:
        self._load(job_id)
        return await self.start(job_id, **kwargs)

    async def stop(self, job_id: str) -> Dict[str, Any]:
        self._load(job_id)
        if job_id in self._stop:
            self._stop[job_id].set()
        if not self._tasks.get(job_id) or self._tasks[job_id].done():
            self._jobs[job_id]["status"] = "STOPPED"
            self._persist(job_id)
        return await self.status(job_id)

    async def wait(self, job_id: str) -> None:
        task = self._tasks.get(job_id)
        if task:
            await task

    async def status(self, job_id: str) -> Dict[str, Any]:
        job = self._load(job_id)
        task = self._tasks.get(job_id)
        if task and task.done() and job.get("status") == "RUNNING":
            job["status"] = "COMPLETED"
            self._persist(job_id)
        return json.loads(json.dumps(job))

    async def list_jobs(self) -> List[Dict[str, Any]]:
        found = dict(self._jobs)
        if self.root.exists():
            for path in self.root.glob("*/state.json"):
                job_id = path.parent.name
                if job_id not in found:
                    try:
                        found[job_id] = json.loads(path.read_text(encoding="utf-8"))
                    except Exception:
                        continue
        return sorted((json.loads(json.dumps(job)) for job in found.values()),
                      key=lambda item: item.get("created_at", 0), reverse=True)


def _fingerprint(preview: Dict[str, Any]) -> str:
    payload = {key: preview.get(key) for key in ("source_type", "ids", "query_id", "eql")}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _freeze_pass1(hsd_id: str, result: Dict[str, Any], directory: Path) -> Dict[str, Any]:
    target = result.get("target") or {}
    plan = result.get("autonomous_capability_plan") or {}
    log_findings = result.get("log_findings") or {}
    decoded = log_findings.get("decoded") or {}
    evidence = decoded.get("evidence") or {}
    machine_evidence = evidence.get("mc_status") or {}
    frozen = {
        "hsd_id": hsd_id, "captured_at": time.time(), "content_hash": _target_hash(target),
        "retrieval_state": _retrieval_state(result), "partial": bool(result.get("analysis_partial")),
        "machine_evidence": machine_evidence, "decoded": decoded,
        "autonomous_intents": plan.get("detected_intents", []),
        "capabilities_selected": plan.get("selected", []),
        "evidence": plan.get("merged_evidence", []),
        "provenance": result.get("sources", []),
        "contradictions": result.get("contradictions", []),
        "missing_evidence": result.get("missing_evidence", []),
    }
    digest = frozen["content_hash"] or hashlib.sha256(hsd_id.encode()).hexdigest()
    pass1 = directory / "pass1" / f"{hsd_id}_{digest[:20]}.json"
    pass1.parent.mkdir(parents=True, exist_ok=True)
    if not pass1.exists():
        temp = pass1.with_suffix(".tmp")
        temp.write_text(json.dumps(redact_deep(frozen), indent=2, default=str), encoding="utf-8")
        temp.replace(pass1)
    return frozen


def _retrieval_state(result: Dict[str, Any]) -> str:
    target = result.get("target") or {}
    state = str(target.get("retrieval_state") or "")
    if state:
        return state
    operational = set(result.get("retrieval_operational_states") or [])
    for transient in (rr.BACKEND_CIRCUIT_OPEN, rr.RATE_LIMITED, rr.THROTTLED, rr.TIMEOUT, rr.SERVER_ERROR):
        if transient in operational:
            return transient
    if target.get("error"):
        return rr.UNKNOWN
    if result.get("attachment_enumeration_state") in {"ENUMERATION_FAILED", "TICKET_FETCH_FAILED"}:
        return rr.ENUMERATION_FAILED
    return rr.SUCCESS


def _qualify_frozen(result: Dict[str, Any], frozen: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    partial = frozen.get("partial") or frozen.get("retrieval_state") not in {rr.SUCCESS, ""}
    if partial:
        return bl.INCOMPLETE_RETRIEVAL, {"historical_present": False, "agrees": None}
    reconstructed = bl.reconstruct_evidence(result)
    comparison = bl.compare_historical(result, reconstructed)
    if frozen.get("contradictions"):
        comparison["agrees"] = False
    classification = bl.qualify(result, reconstructed, comparison, retrieval_ok=True)
    return classification, comparison


def _append_namespace(directory: Path, knowledge_class: str, payload: Dict[str, Any]) -> None:
    folder = directory / "knowledge"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{knowledge_class.lower()}.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(redact_deep(payload), default=str) + "\n")
