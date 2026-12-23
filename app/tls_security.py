"""Fail-closed TLS trust configuration for internal service clients."""

from __future__ import annotations

import ssl
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union
from urllib.parse import urlparse


class TLSConfigurationError(RuntimeError):
    """A stable, credential-free TLS configuration error code."""


@dataclass(frozen=True)
class TLSSettings:
    requests_verify: Union[bool, str]
    httpx_verify: ssl.SSLContext


# Trust sources, in resolution order, for the Log Extractor.
SOURCE_EXTRACTOR_CA = "EXTRACTOR_CA"
SOURCE_HSDES_CA = "HSDES_CA"
SOURCE_SYSTEM_STORE = "SYSTEM_STORE"


@dataclass(frozen=True)
class TrustResolution:
    """Resolved verification material. ``requests_verify`` is a CA file path, or
    ``True`` meaning 'use ``ssl_context``' (the OS trust store). Never False."""
    source: str
    requests_verify: Union[bool, str]
    ssl_context: ssl.SSLContext


def _app_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve_ca_path(ca_bundle: str, base_dir: Optional[str] = None) -> Path:
    """Resolve a CA path. A relative path is anchored to the explicitly configured
    base directory (or the application root) — NEVER the process working directory."""
    bundle = Path(str(ca_bundle)).expanduser()
    if not bundle.is_absolute():
        anchor = Path(base_dir).expanduser() if base_dir else _app_root()
        if not anchor.is_absolute():
            anchor = _app_root() / anchor
        bundle = anchor / bundle
    return bundle


def _load_ca_context(ca_bundle: str, base_dir: Optional[str] = None):
    bundle = resolve_ca_path(ca_bundle, base_dir)
    if not bundle.is_file():
        raise TLSConfigurationError("TLS_TRUST_NOT_CONFIGURED")
    try:
        context = ssl.create_default_context(cafile=str(bundle.resolve()))
        if not context.get_ca_certs(binary_form=True):
            raise ssl.SSLError("empty trust store")
    except (OSError, ssl.SSLError, ValueError):
        raise TLSConfigurationError("TLS_TRUST_INVALID") from None
    return str(bundle.resolve()), context


def build_tls_settings(*, runtime_mode: str, ca_bundle: str | None,
                       verify: bool = True, base_dir: Optional[str] = None) -> TLSSettings:
    """Build verified Requests/httpx settings; insecure verification is never allowed."""
    if verify is not True:
        raise TLSConfigurationError("TLS_VERIFICATION_REQUIRED")

    mode = str(runtime_mode or "").strip().lower()
    if mode not in {"development", "production", "qualification", "real-hsd"}:
        raise TLSConfigurationError("TLS_TRUST_NOT_CONFIGURED")

    if ca_bundle:
        path, context = _load_ca_context(ca_bundle, base_dir)
        return TLSSettings(path, context)

    if mode != "development":
        raise TLSConfigurationError("TLS_TRUST_NOT_CONFIGURED")

    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except (ImportError, OSError, ssl.SSLError, ValueError):
        raise TLSConfigurationError("TLS_TRUST_NOT_CONFIGURED") from None
    return TLSSettings(True, context)


def _registrable_domain(url: str) -> str:
    host = (urlparse(str(url or "")).hostname or "").lower().strip(".")
    parts = [p for p in host.split(".") if p]
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def same_corporate_domain(url_a: str, url_b: str) -> bool:
    """True when both URLs sit under the same registrable domain (e.g. intel.com),
    i.e. they are served from the same corporate certificate chain."""
    a, b = _registrable_domain(url_a), _registrable_domain(url_b)
    return bool(a) and a == b


def resolve_extractor_trust(*, extractor_url: str, hsdes_url: str,
                            explicit_ca: str = "", hsdes_ca: str = "",
                            verify: bool = True,
                            base_dir: Optional[str] = None) -> TrustResolution:
    """Resolve Log Extractor TLS trust, fail closed.

    Order: (1) explicit extractor CA; (2) the HSDES/Intel CA when the extractor is
    on the same corporate domain; (3) the OS/system trust store; else
    ``TLS_TRUST_NOT_CONFIGURED``. An explicitly configured extractor CA that is
    missing or invalid is an error — it never silently falls through. Verification
    is never disabled.
    """
    if verify is not True:
        raise TLSConfigurationError("TLS_VERIFICATION_REQUIRED")

    if explicit_ca:
        path, context = _load_ca_context(explicit_ca, base_dir)
        return TrustResolution(SOURCE_EXTRACTOR_CA, path, context)

    if hsdes_ca and same_corporate_domain(extractor_url, hsdes_url):
        try:
            path, context = _load_ca_context(hsdes_ca, base_dir)
            return TrustResolution(SOURCE_HSDES_CA, path, context)
        except TLSConfigurationError:
            pass  # unusable fallback tier; continue to the OS store

    try:
        context = ssl.create_default_context()
        if not context.get_ca_certs(binary_form=True):
            raise ssl.SSLError("empty trust store")
    except (OSError, ssl.SSLError, ValueError):
        raise TLSConfigurationError("TLS_TRUST_NOT_CONFIGURED") from None
    return TrustResolution(SOURCE_SYSTEM_STORE, True, context)