"""Regression checks for the production HTTP transport and runtime dependency boundary."""
from __future__ import annotations

import ssl
from pathlib import Path

import aiohttp
import pytest

from app.core.http_transport import create_http_session, create_verified_ssl_context


def test_production_manifest_excludes_unapproved_http_clients_and_ca_bundle():
    runtime_requirements = Path("requirements-runtime.txt").read_text(encoding="utf-8")
    for dependency in (
        "certifi==",
        "requests==",
        "httpx==",
        "httpx2==",
        "openai==",
        "anthropic==",
        "google-genai==",
    ):
        assert dependency not in runtime_requirements


def test_verified_system_ssl_context_requires_chain_and_hostname_validation():
    context = create_verified_ssl_context()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


@pytest.mark.asyncio
async def test_aiohttp_session_has_bounded_timeout_and_verified_ssl():
    session = create_http_session(4.5)
    try:
        assert isinstance(session, aiohttp.ClientSession)
        assert session.timeout.total == 4.5
        assert isinstance(session.connector, aiohttp.TCPConnector)
        context = session.connector._ssl
        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True
    finally:
        await session.close()


def test_invalid_http_timeouts_fail_closed():
    for value in (0, -1, float("inf"), float("nan"), True, "5"):
        with pytest.raises(ValueError, match="positive finite number"):
            create_http_session(value)
