"""Fail-closed logout tests for cookie-backed token revocation."""
from __future__ import annotations

import pytest
from fastapi import HTTPException, Response
from starlette.requests import Request

from app.api import auth
from app.core import token_blacklist


def _request(cookie: str | None = None) -> Request:
    headers = []
    if cookie:
        headers.append((b"cookie", f"nlc_refresh_token={cookie}".encode()))
    scope = {"type": "http", "http_version": "1.1", "method": "POST",
             "scheme": "https", "path": "/api/v1/auth/logout",
             "raw_path": b"/api/v1/auth/logout", "query_string": b"",
             "headers": headers, "server": ("test", 443), "client": ("127.0.0.1", 1)}
    return Request(scope)


@pytest.fixture(autouse=True)
def allow_origin_and_cookie_clear(monkeypatch):
    monkeypatch.setattr(auth, "_require_same_origin", lambda request: None)
    monkeypatch.setattr(auth, "_clear_refresh_cookie", lambda response: None)


@pytest.mark.asyncio
async def test_logout_does_not_claim_success_when_access_revocation_fails(monkeypatch):
    monkeypatch.setattr(auth, "decode_token", lambda token, expected_type: {
        "jti": "access-jti", "exp": 1_900_000_000, "sub": "user-1"})
    monkeypatch.setattr(token_blacklist, "revoke", lambda jti, exp: False)
    with pytest.raises(HTTPException) as exc:
        await auth.logout(request=_request(), response=Response(),
                          current_user={"sub": "user-1"}, token="access-token")
    assert exc.value.status_code == 503
    assert "revoke" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_logout_reports_failure_when_refresh_revocation_fails(monkeypatch):
    calls = []
    def decode(token, expected_type):
        if expected_type == "access":
            return {"jti": "access-jti", "exp": 1_900_000_000, "sub": "user-1"}
        return {"jti": "refresh-jti", "exp": 1_900_000_000, "sub": "user-1"}
    def revoke(jti, exp):
        calls.append(jti)
        return jti == "access-jti"
    monkeypatch.setattr(auth, "decode_token", decode)
    monkeypatch.setattr(token_blacklist, "revoke", revoke)
    with pytest.raises(HTTPException) as exc:
        await auth.logout(request=_request("refresh-token"), response=Response(),
                          current_user={"sub": "user-1"}, token="access-token")
    assert calls == ["access-jti", "refresh-jti"]
    assert exc.value.status_code == 503
    assert "refresh-token revocation failed" in exc.value.detail


@pytest.mark.asyncio
async def test_logout_succeeds_only_after_access_and_matching_refresh_are_revoked(monkeypatch):
    calls = []
    def decode(token, expected_type):
        if expected_type == "access":
            return {"jti": "access-jti", "exp": 1_900_000_000, "sub": "user-1"}
        return {"jti": "refresh-jti", "exp": 1_900_000_000, "sub": "user-1"}
    def revoke(jti, exp):
        calls.append(jti)
        return True
    monkeypatch.setattr(auth, "decode_token", decode)
    monkeypatch.setattr(token_blacklist, "revoke", revoke)
    response = Response()
    result = await auth.logout(request=_request("refresh-token"), response=response,
                               current_user={"sub": "user-1"}, token="access-token")
    assert calls == ["access-jti", "refresh-jti"]
    assert result == {"status": "logged_out", "access_revoked": True, "refresh_revoked": True}
