"""Canonical platform taxonomy matching shared by all NEXUS app variants."""

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional

TAXONOMY_PATH = Path(__file__).resolve().parent / "app" / "knowledge" / "platform_taxonomy.json"


def load_platform_taxonomy() -> Dict[str, dict]:
    try:
        data = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


PLATFORM_TAXONOMY: Dict[str, dict] = load_platform_taxonomy()


def _aliases(entry: dict) -> list:
    raw = [entry.get("official_name", ""), *(entry.get("codenames") or []), *(entry.get("aliases") or [])]
    return [str(a or "").strip() for a in raw if str(a or "").strip()]


def _umbrella_aliases() -> Dict[tuple, set]:
    """{(platform, lowercase alias): sibling platform codes} for FAMILY-level names.

    An alias is an umbrella when it is a whole-word part of a different platform's
    alias (e.g. 'Birch Stream Platform' is contained in the SRF alias 'Birch Stream
    Platform SRF AP'): it names a shared family, not a single platform, so it cannot
    identify a platform by itself. Derived from the taxonomy data, not hard-coded."""
    out: Dict[tuple, set] = {}
    for code, entry in PLATFORM_TAXONOMY.items():
        for alias in _aliases(entry):
            pattern = rf"(?<![A-Za-z0-9_]){re.escape(alias)}(?![A-Za-z0-9_])"
            siblings = {other_code for other_code, other in PLATFORM_TAXONOMY.items()
                        if other_code != code
                        and any(len(o) > len(alias) and re.search(pattern, o, re.IGNORECASE)
                                for o in _aliases(other))}
            if siblings:
                out[(code, alias.lower())] = siblings | {code}
    return out


_UMBRELLA = _umbrella_aliases()


def normalize_platform_detail(raw_text: Any) -> Dict[str, Any]:
    """Platform resolution with an explicit ambiguity state.

    * ``RESOLVED``  — a platform-specific alias matched (longest, then earliest).
      A specific token (e.g. 'CWF_AP') always outranks a longer family-level alias.
    * ``AMBIGUOUS_FAMILY`` — only a family-level (umbrella) alias matched, e.g.
      'Birch Stream Platform' shared by several platforms. ``platform`` keeps the
      taxonomy's declared owner for backward compatibility, but ``candidates`` lists
      every sibling and callers choosing a bank map MUST treat it as unverified.
    * ``UNKNOWN``  — nothing matched."""
    text = str(raw_text or "")
    specific, umbrella = [], []
    candidates: set = set()
    for short_code, entry in PLATFORM_TAXONOMY.items():
        for alias in _aliases(entry):
            pattern = rf"(?<![A-Za-z0-9_]){re.escape(alias)}(?![A-Za-z0-9_])"
            found = re.search(pattern, text, re.IGNORECASE)
            if found:
                rec = (len(alias), -found.start(), short_code)
                family = _UMBRELLA.get((short_code, alias.lower()))
                if family:
                    umbrella.append(rec)
                    candidates |= family
                else:
                    specific.append(rec)
    if specific:
        return {"platform": max(specific)[2], "state": "RESOLVED", "candidates": []}
    if umbrella:
        return {"platform": max(umbrella)[2], "state": "AMBIGUOUS_FAMILY",
                "candidates": sorted(candidates)}
    return {"platform": None, "state": "UNKNOWN", "candidates": []}


def normalize_platform(raw_text: Any) -> Optional[str]:
    """Return the canonical platform code using longest platform-specific alias match.

    Underscore counts as an identifier character so register/field names such as
    ``bios_kti_err_misc__COR_ERR`` never read as a platform. Equal-length aliases
    resolve to the earliest mention in the text (title tags precede body text).
    A platform-specific alias always outranks a family-level alias; a family-level
    alias alone keeps its declared owner (see ``normalize_platform_detail`` for the
    ambiguity state)."""
    return normalize_platform_detail(raw_text)["platform"]

