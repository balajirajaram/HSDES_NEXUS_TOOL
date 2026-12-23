"""Parse real HSDES CSV/Excel query exports into clean analysis records.

Real HSDES exports do not use a clean ``hsd_id`` column. Instead they carry an
``id`` column whose cells are Excel ``=HYPERLINK(...)`` formulas, plus a Phoenix
``tag`` column with comma-separated pre-classified metadata. This module turns
those into structured records without touching analyzer scoring.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Any, Dict, List, Optional, Tuple

# Column names accepted for the HSD identifier, in priority order.
_ID_COLUMNS: Tuple[str, ...] = ("hsd_id", "id", "hsd id", "hsd", "article_id")

# Pull the LAST quoted string in an Excel HYPERLINK formula (its display text).
_HYPERLINK_QUOTED = re.compile(r'"([^"]*)"')
# hsdes.intel.com/resource/<id> path form.
_RESOURCE_URL = re.compile(r"hsdes\.intel\.com/resource/(\d{5,})", re.IGNORECASE)
# A bare numeric id.
_PLAIN_ID = re.compile(r"^\s*(\d{5,})\s*$")
# Excel =TEXT(...) wrappers to ignore in non-id columns.
_TEXT_FORMULA = re.compile(r"^\s*=TEXT\(", re.IGNORECASE)

# Phoenix tag prefixes -> structured field names.
_TAG_FIELDS: Dict[str, str] = {
    "cluster": "failure_type",
    "cluster_content": "triggering_workload",
    "cluster_elasticindex": "available_log_index",
    "cluster_nodetype": "node_state",
    "cluster_pipeline": "test_pipeline",
    "cluster_timestamp": "failure_timestamp",
}

# Node states (lowercased) that mean the node is already unreachable.
_LOST_NODE_STATES = {"lost", "not_ready", "not ready"}


def extract_hsd_id(raw_value: str) -> Optional[str]:
    """Return the numeric HSD id from a HYPERLINK formula, URL, or plain value."""
    value = str(raw_value or "").strip()
    if not value:
        return None
    if value.upper().startswith("=HYPERLINK"):
        quoted = _HYPERLINK_QUOTED.findall(value)
        for candidate in reversed(quoted):
            match = _PLAIN_ID.match(candidate) or _RESOURCE_URL.search(candidate)
            if match:
                return match.group(1)
        return None
    url_match = _RESOURCE_URL.search(value)
    if url_match:
        return url_match.group(1)
    plain_match = _PLAIN_ID.match(value)
    if plain_match:
        return plain_match.group(1)
    return None


def parse_phoenix_tag(raw_tag: str) -> Dict[str, Any]:
    """Split a Phoenix ``tag`` cell into structured metadata fields."""
    parsed: Dict[str, Any] = {}
    node_states: List[str] = []
    for part in re.split(r"[,;]", str(raw_tag or "")):
        token = part.strip()
        if "/" not in token:
            continue
        prefix, _, value = token.partition("/")
        field = _TAG_FIELDS.get(prefix.strip().lower())
        value = value.strip()
        if not field or not value:
            continue
        if field == "node_state":
            node_states.append(value)
            continue
        parsed.setdefault(field, value)
    if node_states:
        parsed["node_state"] = node_states[0]
        parsed["node_states"] = node_states
        parsed["node_marked_lost"] = any(
            state.strip().lower() in _LOST_NODE_STATES for state in node_states)
    else:
        parsed["node_marked_lost"] = False
    return parsed


def _find_id_column(fieldnames: List[str]) -> Optional[str]:
    lowered = {name.strip().lower(): name for name in fieldnames if name}
    for candidate in _ID_COLUMNS:
        if candidate in lowered:
            return lowered[candidate]
    return None


_PASSTHROUGH_COLUMNS = (
    "title", "owner", "co_owner", "status", "report_type", "priority",
    "platform", "product_found",
)


def parse_hsdes_csv(text: str) -> Dict[str, Any]:
    """Parse HSDES CSV text into records plus a list of rejected rows.

    Returns ``{"records": [...], "rejected": [{"row": n, "raw": value}], ...}``.
    Never raises on a bad row; that row is reported and skipped.
    """
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or []
    id_column = _find_id_column(fieldnames)
    records: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    if id_column is None:
        return {"records": [], "rejected": [], "id_column": None,
                "error": "No HSD id column found (expected one of: "
                         + ", ".join(_ID_COLUMNS) + ")"}
    for row_number, row in enumerate(reader, start=2):
        raw_id = row.get(id_column, "")
        hsd_id = extract_hsd_id(raw_id)
        if not hsd_id:
            rejected.append({"row": row_number, "raw": str(raw_id or "")})
            continue
        record: Dict[str, Any] = {"id": hsd_id, "hsd_id": hsd_id}
        for column in _PASSTHROUGH_COLUMNS:
            value = row.get(column)
            if value and not _TEXT_FORMULA.match(str(value)):
                record[column] = str(value).strip()
        tag_value = row.get("tag")
        if tag_value:
            record["tag_metadata"] = parse_phoenix_tag(tag_value)
        records.append(record)
    return {"records": records, "rejected": rejected, "id_column": id_column}
