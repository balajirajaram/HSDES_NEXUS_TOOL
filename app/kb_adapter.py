"""KB storage-adapter boundary — local SQLite, read-only shared snapshot, and a
fail-closed approved-SharePoint-sync path.

Design rules (see docs/SHAREPOINT_KB_ARCHITECTURE.md):
  * The local SQLite KB remains the operational store and is never disabled here.
  * The SharePoint web UI is never scraped.
  * Tokens, usernames, cookies, and credentials are never embedded or logged.
  * Raw HSD attachments, logs, secrets, or confidential material are never
    published — only sanitized, reviewer-approved records.
  * When no approved SharePoint client is configured, sync reports NOT_CONFIGURED,
    writes a sanitized local export package, and never claims an upload succeeded.
"""

from __future__ import annotations

import hashlib
import json
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import config
from .redaction import redact_deep

SCHEMA_VERSION = "1.0.0"

PUBLISHABLE_REQUIRED = [
    "record_id", "schema_version", "product", "platform", "sanitized_signature",
    "validated_rca_summary", "provenance_refs", "reviewer", "approval_state",
    "created_at", "updated_at", "source_hash",
]
ALLOWED_FIELDS = set(PUBLISHABLE_REQUIRED) | {"validation_level", "tags", "notes"}
APPROVAL_STATES = {"DRAFT", "IN_REVIEW", "APPROVED", "REJECTED"}

# Field names and content that must never be published to a shared store.
_SECRET_MARKERS = re.compile(
    r"password|passwd|token|secret|api[_-]?key|cookie|bearer|authorization|credential|private[_-]?key",
    re.I)
# Raw-evidence markers that indicate unsanitized attachment/log content.
_RAW_EVIDENCE_MARKERS = re.compile(
    r"-----BEGIN|BMC-SERIAL|operating-system\.txt|crashdump|\.zip\b|raw_log|attachment_bytes",
    re.I)


def validate_kb_record(record: Dict[str, Any]) -> List[str]:
    """Return a list of schema violations; empty means valid."""
    errors: List[str] = []
    if not isinstance(record, dict):
        return ["record is not an object"]
    for field in PUBLISHABLE_REQUIRED:
        value = record.get(field)
        if value in (None, "", []):
            errors.append(f"missing required field: {field}")
    extra = set(record) - ALLOWED_FIELDS
    if extra:
        errors.append(f"unexpected field(s): {', '.join(sorted(extra))}")
    if record.get("schema_version") not in (None, SCHEMA_VERSION):
        errors.append("schema_version mismatch")
    if record.get("approval_state") not in APPROVAL_STATES:
        errors.append("invalid approval_state")
    if "provenance_refs" in record and not isinstance(record["provenance_refs"], list):
        errors.append("provenance_refs must be a list")
    return errors


def contains_sensitive(record: Dict[str, Any]) -> bool:
    """True if the record carries anything secret-like or raw-evidence-like."""
    blob = json.dumps(record, default=str)
    return bool(_SECRET_MARKERS.search(blob) or _RAW_EVIDENCE_MARKERS.search(blob))


def sanitize_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """Keep only allowed, publishable fields; drop everything else."""
    return {key: value for key, value in record.items() if key in ALLOWED_FIELDS}


def compute_source_hash(record: Dict[str, Any]) -> str:
    basis = json.dumps({
        "product": record.get("product"), "platform": record.get("platform"),
        "sanitized_signature": record.get("sanitized_signature"),
        "validated_rca_summary": record.get("validated_rca_summary"),
        "provenance_refs": record.get("provenance_refs"),
    }, sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(basis.encode("utf-8")).hexdigest()


class StorageAdapter(ABC):
    name: str = "adapter"

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        ...

    @abstractmethod
    def list_records(self) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def publish(self, records: List[Dict[str, Any]], *, dry_run: bool = True) -> Dict[str, Any]:
        ...


class LocalSqliteAdapter(StorageAdapter):
    """The operational local KB. Always available; publishing is local-only."""

    name = "local_sqlite"

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or config.KB_DB_PATH

    def status(self) -> Dict[str, Any]:
        return {"adapter": self.name, "state": "AVAILABLE",
                "db_path": self.db_path, "writable": True}

    def list_records(self) -> List[Dict[str, Any]]:
        return []  # projection of KBStore rows into publishable records is out of scope here

    def publish(self, records: List[Dict[str, Any]], *, dry_run: bool = True) -> Dict[str, Any]:
        return {"adapter": self.name, "published_locally": True, "count": len(records),
                "note": "records remain in the local SQLite KB; no external upload"}


class ReadOnlySharePointSnapshotAdapter(StorageAdapter):
    """A read-only local snapshot of an approved shared KB. Never writes."""

    name = "sharepoint_readonly_snapshot"

    def __init__(self, snapshot_path: str = ""):
        self.snapshot_path = snapshot_path or config.SHAREPOINT_KB_SNAPSHOT_PATH

    def status(self) -> Dict[str, Any]:
        available = bool(self.snapshot_path and Path(self.snapshot_path).exists())
        return {"adapter": self.name, "state": "AVAILABLE" if available else "NOT_CONFIGURED",
                "snapshot_path": self.snapshot_path, "writable": False}

    def list_records(self) -> List[Dict[str, Any]]:
        if not (self.snapshot_path and Path(self.snapshot_path).exists()):
            return []
        try:
            data = json.loads(Path(self.snapshot_path).read_text(encoding="utf-8"))
        except Exception:
            return []
        return list(data.get("records", []) if isinstance(data, dict) else data)

    def publish(self, records: List[Dict[str, Any]], *, dry_run: bool = True) -> Dict[str, Any]:
        return {"adapter": self.name, "published": False,
                "error": "read-only snapshot adapter cannot publish"}


class ApprovedSharePointSyncAdapter(StorageAdapter):
    """Approved authenticated SharePoint synchronization. Fails closed: unless an
    approved client is configured, it never uploads and never claims success."""

    name = "sharepoint_sync"

    def __init__(self, enabled: Optional[bool] = None, site_url: str = "",
                 client: Any = None):
        self.enabled = config.SHAREPOINT_KB_ENABLED if enabled is None else enabled
        self.site_url = site_url or config.SHAREPOINT_KB_SITE_URL
        self.client = client  # an approved, injected API client (never web scraping)

    def _configured(self) -> bool:
        return bool(self.enabled and self.site_url and self.client is not None)

    def status(self) -> Dict[str, Any]:
        return {"adapter": self.name,
                "state": "AVAILABLE" if self._configured() else "NOT_CONFIGURED",
                "note": ("approved authenticated client configured" if self._configured()
                         else "no approved SharePoint client configured; sync is disabled")}

    def list_records(self) -> List[Dict[str, Any]]:
        if not self._configured():
            return []
        return list(self.client.list_records())

    def publish(self, records: List[Dict[str, Any]], *, dry_run: bool = True) -> Dict[str, Any]:
        if not self._configured():
            return {"adapter": self.name, "state": "NOT_CONFIGURED", "published": False,
                    "note": "no approved SharePoint client; nothing was uploaded"}
        if dry_run:
            return {"adapter": self.name, "state": "AVAILABLE", "published": False,
                    "dry_run": True, "count": len(records)}
        uploaded = self.client.upload_records(records)
        return {"adapter": self.name, "state": "AVAILABLE", "published": True,
                "count": len(uploaded if isinstance(uploaded, list) else records)}


class KBPublisher:
    """Validates, de-duplicates, and (dry-run) exports approved KB records. Only
    records in APPROVED state, schema-valid, and free of sensitive/raw content are
    eligible for publication."""

    def __init__(self, adapter: StorageAdapter):
        self.adapter = adapter

    def prepare(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        approved: List[Dict[str, Any]] = []
        rejected: List[Dict[str, Any]] = []
        seen: Dict[str, Dict[str, Any]] = {}
        for record in records:
            rid = str(record.get("record_id") or "")
            errors = validate_kb_record(record)
            if record.get("approval_state") != "APPROVED":
                rejected.append({"record_id": rid, "reason": "not approved"})
                continue
            if contains_sensitive(record):
                rejected.append({"record_id": rid, "reason": "sensitive or raw-evidence content"})
                continue
            if errors:
                rejected.append({"record_id": rid, "reason": errors})
                continue
            if rid in seen:
                if seen[rid].get("source_hash") != record.get("source_hash"):
                    rejected.append({"record_id": rid,
                                     "reason": "conflict: duplicate record_id with different source_hash"})
                else:
                    rejected.append({"record_id": rid, "reason": "duplicate (identical source_hash) skipped"})
                continue
            seen[rid] = record
            approved.append(sanitize_record(record))
        return {"approved": approved, "rejected": rejected}

    def dry_run_sync(self, records: List[Dict[str, Any]], export_dir: str) -> Dict[str, Any]:
        """Prepare approved records and write a sanitized local export package.
        Never uploads. The adapter status is reported honestly."""
        prep = self.prepare(records)
        out_dir = Path(export_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        package = out_dir / "nexus_kb_export.json"
        package.write_text(json.dumps({
            "schema_version": SCHEMA_VERSION,
            "records": redact_deep(prep["approved"]),
        }, indent=2) + "\n", encoding="utf-8")
        status = self.adapter.status()
        return {
            "adapter_status": status,
            "published": False,
            "exported_package": str(package),
            "approved_count": len(prep["approved"]),
            "rejected": prep["rejected"],
            "note": "dry-run: sanitized export written locally; no upload performed",
        }
