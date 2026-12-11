"""Shared outbound HTTP transport with explicit system-CA TLS verification."""
from __future__ import annotations

import math
import ssl

import aiohttp


def create_verified_ssl_context() -> ssl.SSLContext:
    """Use the operating-system trust store with hostname and chain verification."""
    context = ssl.create_default_context()
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    return context


def create_http_session(timeout_seconds: float) -> aiohttp.ClientSession:
    """Create a bounded async HTTP session without a Certifi dependency."""
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise ValueError("HTTP timeout must be a positive finite number")
    connector = aiohttp.TCPConnector(ssl=create_verified_ssl_context())
    return aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=float(timeout_seconds)),
        connector=connector,
        trust_env=True,
    )
