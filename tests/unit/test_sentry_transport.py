"""Tests for the privacy-safe, Certifi-free Sentry envelope transport."""
from __future__ import annotations

import asyncio

import pytest

from app.core import sentry_transport


class _Response:
    def __init__(self, status: int = 200):
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None


class _Session:
    def __init__(self, status: int = 200):
        self.status = status
        self.posts = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        return _Response(self.status)


def test_parse_sentry_dsn_builds_https_envelope_endpoint_and_strips_userinfo_secret():
    endpoint, public_dsn, public_key = sentry_transport.parse_sentry_dsn(
        "https://public-key@errors.example.test/sentry/12345"
    )

    assert endpoint == "https://errors.example.test/sentry/api/12345/envelope/"
    assert public_dsn == "https://public-key@errors.example.test/sentry/12345"
    assert public_key == "public-key"


@pytest.mark.parametrize(
    "dsn",
    [
        "http://public-key@errors.example.test/12345",
        "https://errors.example.test/12345",
        "https://public-key@errors.example.test/",
        "https://public-key:secret@errors.example.test/12345",
        "https://public-key@errors.example.test/12345?token=secret",
    ],
)
def test_parse_sentry_dsn_rejects_unsafe_or_incomplete_values(dsn):
    with pytest.raises(ValueError):
        sentry_transport.parse_sentry_dsn(dsn)


def test_capture_exception_sends_only_redacted_metadata_over_verified_transport(monkeypatch):
    session = _Session()
    captured_timeout = []
    monkeypatch.setenv("SENTRY_DSN", "https://public-key@errors.example.test/12345")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(
        sentry_transport,
        "create_http_session",
        lambda timeout: captured_timeout.append(timeout) or session,
    )

    delivered = asyncio.run(
        sentry_transport.capture_exception(
            RuntimeError("raw secret-bearing exception text"),
            request_id="req-123",
            method="POST",
            path="/api/v1/companies",
        )
    )

    assert delivered is True
    assert captured_timeout == [1.0]
    assert len(session.posts) == 1
    url, kwargs = session.posts[0]
    assert url == "https://errors.example.test/api/12345/envelope/"
    assert kwargs["allow_redirects"] is False
    assert kwargs["headers"]["Content-Type"] == "application/x-sentry-envelope"
    assert "sentry_key=public-key" in kwargs["headers"]["X-Sentry-Auth"]
    body = kwargs["data"].decode("utf-8")
    assert "RuntimeError" in body
    assert "req-123" in body
    assert "raw secret-bearing exception text" not in body
    assert "SENTRY_DSN" not in body
    assert "secret@" not in body


def test_capture_exception_fails_closed_on_non_success_response(monkeypatch):
    session = _Session(status=302)
    monkeypatch.setenv("SENTRY_DSN", "https://public-key@errors.example.test/12345")
    monkeypatch.setattr(
        sentry_transport,
        "create_http_session",
        lambda _timeout: session,
    )

    assert asyncio.run(sentry_transport.capture_exception(RuntimeError("hidden"))) is False
    assert session.posts[0][1]["allow_redirects"] is False


def test_capture_exception_is_noop_without_dsn(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    assert asyncio.run(sentry_transport.capture_exception(RuntimeError("hidden"))) is False
