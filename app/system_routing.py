"""Explicit Cluster vs Benchtop evidence-routing boundary.

A single routing decision object determines which (if any) remote evidence source
may be used for a sighting, from: system_type, platform, hostname, requested
collection mode, configured source availability, and user authorization.

Safety rules enforced here:
  * Cluster systems may use the configured Cluster Log Extractor and must never
    auto-start Benchtop SSH/PythonSV collection.
  * Benchtop systems must never call the Cluster Log Extractor unless an explicit
    confirmed node mapping exists and is approved, and must never SSH
    automatically.
  * Unknown system type performs no remote collection and returns an explicit
    classification-required state.
  * SSH is disabled by default; it requires manual mode, an explicit request, a
    configured target host, and explicit authorization.

This module never performs collection. ``routing_preview`` is a dry-run only.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

from .cluster_log_extractor import extract_cluster_hostname, resolve_cluster

SYSTEM_CLUSTER = "CLUSTER"
SYSTEM_BENCHTOP = "BENCHTOP"
SYSTEM_UNKNOWN = "UNKNOWN"

MODE_AUTOMATIC = "automatic"
MODE_MANUAL = "manual"

SOURCE_CLUSTER_LOG_EXTRACTOR = "CLUSTER_LOG_EXTRACTOR"
SOURCE_SSH = "SSH"
SOURCE_NONE = "NONE"

# A cluster node hostname: two-letter site/fleet prefix, two digits, platform
# segment, three digits, node-type segment, four-digit ordinal.
_CLUSTER_HOST_RE = re.compile(r"^[a-z]{2}\d{2}[a-z]{2}\d{3}[a-z]{2}\d{4}$", re.I)
_BENCHTOP_MARKERS = re.compile(
    r"\bbench\s?top\b|\bbenchtop\b|\bnuc\b|pythonsv\s+bench|itp\s+bench|bkc\s+bench", re.I)
_CLUSTER_MARKERS = re.compile(r"\[cluster\]|\bcluster\b|deacluster|\bctrls\b|\bflex\b", re.I)


def _text_blob(target: Optional[Dict[str, Any]]) -> str:
    tgt = target or {}
    tag = tgt.get("tag_metadata") or {}
    parts = [str(tgt.get(k) or "") for k in ("title", "full_text", "description", "system_type")]
    parts += [str(v) for v in tag.values()]
    return " ".join(parts)


def _host_is_cluster(host: str) -> bool:
    if not host:
        return False
    return bool(_CLUSTER_HOST_RE.match(host)) or bool(resolve_cluster("", host))


def classify_system_type(platform: str = "", hostname: str = "",
                         target: Optional[Dict[str, Any]] = None,
                         explicit: str = "") -> str:
    """Classify the system as CLUSTER, BENCHTOP, or UNKNOWN using explicit hints
    first, then tag metadata, then host grammar and text markers."""
    for candidate in (explicit, ):
        norm = str(candidate or "").strip().lower()
        if norm.startswith("cluster"):
            return SYSTEM_CLUSTER
        if norm in {"benchtop", "bench", "nuc", "bench top"}:
            return SYSTEM_BENCHTOP
    tgt = target or {}
    tag = tgt.get("tag_metadata") or {}
    tag_type = str(tag.get("system_type") or tgt.get("system_type") or "").strip().lower()
    if tag_type.startswith("cluster"):
        return SYSTEM_CLUSTER
    if tag_type in {"benchtop", "bench", "nuc", "bench top"}:
        return SYSTEM_BENCHTOP
    blob = _text_blob(target)
    host = hostname or extract_cluster_hostname(blob)
    host_is_cluster = _host_is_cluster(host)
    if _BENCHTOP_MARKERS.search(blob) and not host_is_cluster:
        return SYSTEM_BENCHTOP
    if host_is_cluster:
        return SYSTEM_CLUSTER
    if _CLUSTER_MARKERS.search(blob) and host:
        return SYSTEM_CLUSTER
    return SYSTEM_UNKNOWN


def decide_routing(*, platform: str = "", hostname: str = "",
                   target: Optional[Dict[str, Any]] = None,
                   mode: str = MODE_AUTOMATIC,
                   ssh_requested: bool = False, ssh_authorized: bool = False,
                   explicit_system_type: str = "",
                   cluster_extractor_available: bool = True) -> Dict[str, Any]:
    """Return the single authoritative routing decision object. Never collects."""
    system_type = classify_system_type(platform, hostname, target, explicit_system_type)
    host = hostname or extract_cluster_hostname(_text_blob(target))
    confirmed_node = bool(host and resolve_cluster("", host))
    cluster = resolve_cluster(platform, host) if system_type == SYSTEM_CLUSTER else ""
    decision: Dict[str, Any] = {
        "system_type": system_type, "platform": platform or "", "hostname": host,
        "requested_mode": mode, "cluster": cluster,
        "ssh_requested": bool(ssh_requested), "ssh_authorized": bool(ssh_authorized),
        "confirmed_node_mapping": confirmed_node,
        "source": SOURCE_NONE, "remote_collection_allowed": False, "ssh_allowed": False,
        "state": "", "reason": "",
    }

    if system_type == SYSTEM_UNKNOWN:
        decision.update(state="CLASSIFICATION_REQUIRED",
                        reason="System type could not be classified as Cluster or Benchtop; "
                               "no remote collection is performed until it is classified.")
        return decision

    if system_type == SYSTEM_CLUSTER:
        if cluster and cluster_extractor_available:
            decision.update(source=SOURCE_CLUSTER_LOG_EXTRACTOR, remote_collection_allowed=True,
                            state="ROUTED",
                            reason=f"Cluster system on cluster '{cluster}': use the configured "
                                   "Cluster Log Extractor. Benchtop SSH/PythonSV is never auto-started.")
        else:
            decision.update(state="NO_SOURCE",
                            reason="Cluster system but no cluster mapping or extractor available; "
                                   "no automatic SSH fallback is permitted.")
        return decision

    # BENCHTOP — never auto-collect; the Cluster Log Extractor is only permitted
    # with an explicit confirmed node mapping, and SSH requires manual approval.
    if ssh_requested:
        if mode != MODE_MANUAL:
            decision.update(state="SSH_REQUIRES_MANUAL",
                            reason="SSH collection requires manual mode and explicit user action.")
            return decision
        if not host:
            decision.update(state="SSH_TARGET_MISSING",
                            reason="SSH requested but no configured target host is available.")
            return decision
        if not ssh_authorized:
            decision.update(state="SSH_UNAUTHORIZED",
                            reason="SSH collection requested but not authorized; SSH is disabled by "
                                   "default and requires explicit authorization and an auditable request.")
            return decision
        decision.update(source=SOURCE_SSH, ssh_allowed=True, remote_collection_allowed=True,
                        state="ROUTED",
                        reason="Benchtop manual SSH collection explicitly requested and authorized.")
        return decision

    decision.update(state="MANUAL_COLLECTION_REQUIRED",
                    reason="Benchtop system: no automatic remote collection. The Cluster Log "
                           "Extractor is not used for benchtop; SSH/PythonSV requires an explicit, "
                           "authorized manual action.")
    return decision


def routing_preview(decision: Dict[str, Any]) -> str:
    """Human-readable dry-run preview of a routing decision. Collects nothing."""
    return "\n".join([
        "Routing preview (dry-run — nothing is collected):",
        f"- System type: {decision.get('system_type')}",
        f"- Platform: {decision.get('platform') or 'unknown'}",
        f"- Hostname: {decision.get('hostname') or 'none'}",
        f"- Requested mode: {decision.get('requested_mode')}",
        f"- Selected source: {decision.get('source')}",
        f"- Remote collection allowed: {decision.get('remote_collection_allowed')}",
        f"- SSH allowed: {decision.get('ssh_allowed')}",
        f"- State: {decision.get('state')}",
        f"- Why: {decision.get('reason')}",
    ])
