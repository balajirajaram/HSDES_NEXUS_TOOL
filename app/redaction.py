"""Central credential / sensitive-text redaction boundary.

Trust boundary
--------------
Text read from HSDES (ticket fields, the verbatim ``raw`` record, comments), from attachments, from
the Log Extractor, Axon or pasted by the operator is UNTRUSTED with respect to credentials: people
paste passwords into tickets and logs capture interactive prompts. Every such value is passed
through ``redact_text`` / ``redact_deep`` at the point where it ENTERS NEXUS (HSDES client
normalisation, attachment/artifact retrieval, Axon, pasted log text) and again as defence in depth
before anything is returned, rendered, cached or written (API result, reports, run JSON, KB, bulk
records, audit). Unredacted source text exists only transiently inside the HSDES client while a
response is parsed; it is never stored, returned, logged or put in an exception message.

Redaction replaces only the VALUE, keeping the key / prompt, host context and surrounding error text.
It never prints or returns a matched value.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[REDACTED]"

# Values that are obviously prompt prose or an error, not a credential ("password: Permission denied").
_BENIGN = (r"(?!(?:permission\s+denied|access\s+denied|authentication\s+(?:fail|error)|"
           r"please\s+try\s+again|login\s+incorrect|incorrect|expired|required|timed?\s*out|"
           r"is\s+(?:required|invalid|incorrect)|policy|prompt)\b)")
_VALUE = r"(?!\[REDACTED\])(?!\s)[^\s\"',;|<>]+"
_NOT_ALNUM_BEFORE = r"(?<![A-Za-z0-9])"
_KEYSEP = r"[\"']?[ \t]*[:=][ \t]*[\"']?"

# 1. Interactive prompts that carry the value on the same line.
_PROMPT_RE = re.compile(
    r"(?i)(\b[\w.\-]+@[\w.\-:\[\]]+(?:'s)?[ \t]+password(?:[ \t]+for[ \t]+[\w.@\-]+)?[ \t]*:[ \t]*)" + _BENIGN + r"(" + _VALUE + r")")
_PROMPT_FOR_RE = re.compile(
    r"(?i)(\bpassword[ \t]+for[ \t]+['\"]?[\w.@\-]+['\"]?[ \t]*:[ \t]*)" + _BENIGN + r"(" + _VALUE + r")")

# 2. Authorization headers (scheme kept, credential redacted).
_AUTH_RE = re.compile(
    r"(?i)(" + _NOT_ALNUM_BEFORE + r"authorization" + _KEYSEP + r"(?:(?:bearer|basic|negotiate|digest|token)\s+)?)(" + _VALUE + r")")
_BEARER_RE = re.compile(r"(?i)(\bbearer\s+)(?!\[REDACTED\])([^\s\"',;|<>]{12,})")

# 3. Cookies: redact the whole remaining header value.
_COOKIE_RE = re.compile(r"(?i)(" + _NOT_ALNUM_BEFORE + r"(?:set-)?cookie" + _KEYSEP + r")(?!\[REDACTED\])([^\r\n\"']+)")

# 4. password-like assignments (value may be short).
_PASSWORD_RE = re.compile(
    r"(?i)(" + _NOT_ALNUM_BEFORE + r"(?:password|passwd|passphrase)(?![A-Za-z0-9])" + _KEYSEP + r")" + _BENIGN + r"(" + _VALUE + r")")
_PWD_RE = re.compile(
    r"(?i)(" + _NOT_ALNUM_BEFORE + r"pwd(?![A-Za-z0-9])" + _KEYSEP + r")(?![/~.\\])(?!\[REDACTED\])(" + _VALUE + r")")

# 5. token / secret / key assignments (require a real-looking value to spare ordinary prose and registers).
_SECRET_RE = re.compile(
    r"(?i)(" + _NOT_ALNUM_BEFORE + r"(?:client[_ -]?secret|session[_ -]?secret|api[_ -]?key|apikey|"
    r"access[_ -]?token|refresh[_ -]?token|auth[_ -]?token|secret[_ -]?key|private[_ -]?key|token|secret)"
    r"(?![A-Za-z0-9])" + _KEYSEP + r")(?!\[REDACTED\])(?!0x[0-9a-fA-F]+\b)([^\s\"',;|<>]{8,})")

# 6. URI userinfo: scheme://user:password@host
_URI_RE = re.compile(r"(?i)(\b[a-z][a-z0-9+.\-]*://[^\s/:@]+:)(?!\[REDACTED\])([^\s/@]+)(@)")

# 7. Private-key material, including a block truncated by a capped attachment (no END marker).
_KEY_BLOCK_RE = re.compile(
    r"-----BEGIN ((?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?)-----[\s\S]*?(?:-----END \1-----|\Z)")

_TRIGGER_RE = re.compile(r"(?i)pass|pwd|secret|token|bearer|authoriz|cookie|api[_ -]?key|private key|://")

# 8. A bare 'password:' prompt whose value sits alone on the next line (pasted credentials).
_NEXTLINE_RE = re.compile(
    r"(?i)(password(?:[ \t]+for[ \t]+\S+)?[ \t]*:[ \t]*\r?\n[ \t]*)"
    r"(?!\[REDACTED\])(?=[^\s]*[A-Za-z])(?=[^\s]*[0-9!@#$%^&*_+=~-])(\S{8,})(?=[ \t]*(?:\r?\n|\Z))")


def redact_text(text: Any) -> Any:
    """Return ``text`` with credential VALUES replaced by ``[REDACTED]`` (idempotent)."""
    if not isinstance(text, str) or not text or not _TRIGGER_RE.search(text):
        return text
    if "PRIVATE KEY-----" in text:
        text = _KEY_BLOCK_RE.sub(lambda m: f"-----BEGIN {m.group(1)}-----{REDACTED}-----END {m.group(1)}-----", text)
    text = _PROMPT_RE.sub(r"\1" + REDACTED, text)
    text = _PROMPT_FOR_RE.sub(r"\1" + REDACTED, text)
    text = _AUTH_RE.sub(r"\1" + REDACTED, text)
    text = _BEARER_RE.sub(r"\1" + REDACTED, text)
    text = _COOKIE_RE.sub(r"\1" + REDACTED, text)
    text = _PASSWORD_RE.sub(r"\1" + REDACTED, text)
    text = _PWD_RE.sub(r"\1" + REDACTED, text)
    text = _SECRET_RE.sub(r"\1" + REDACTED, text)
    text = _NEXTLINE_RE.sub(r"\1" + REDACTED, text)
    text = _URI_RE.sub(r"\1" + REDACTED + r"\3", text)
    return text


_SECRET_KEYS = frozenset({
    "authorization", "cookie", "set-cookie", "token", "password", "passwd", "pwd", "passphrase", "secret",
    "client_secret", "session_secret", "api_key", "apikey", "private_key", "credentials", "access_token",
    "refresh_token", "auth_token"})


def redact_deep(value: Any) -> Any:
    """Recursively redact every string in dict/list/tuple structures; secret-named keys lose their value."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {k: (REDACTED if (isinstance(k, str) and k.lower() in _SECRET_KEYS and isinstance(v, str) and v)
                    else redact_deep(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_deep(v) for v in value]
    if isinstance(value, tuple):
        return tuple(redact_deep(v) for v in value)
    return value
