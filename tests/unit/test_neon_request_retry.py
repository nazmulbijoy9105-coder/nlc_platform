from io import BytesIO
from urllib.error import URLError

import pytest

from scripts import rehearse_neon_staging_fresh_install as rehearsal


def test_neon_get_retries_transient_transport_failure(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.get_method(), timeout))
        if len(calls) == 1:
            raise URLError("temporary network failure")
        return BytesIO(b'{"branch":{"current_state":"ready"}}')

    monkeypatch.setenv("NEON_API_KEY", "test-token")
    monkeypatch.setattr(rehearsal, "urlopen", fake_urlopen)
    monkeypatch.setattr(rehearsal.time, "sleep", lambda _: None)

    result = rehearsal._request("GET", "https://example.invalid/branches/test")

    assert result == {"branch": {"current_state": "ready"}}
    assert len(calls) == 2
    assert all(method == "GET" for method, _ in calls)


def test_neon_branch_creation_post_is_not_retried(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.get_method())
        raise URLError("response may have been lost after branch creation")

    monkeypatch.setenv("NEON_API_KEY", "test-token")
    monkeypatch.setattr(rehearsal, "urlopen", fake_urlopen)
    monkeypatch.setattr(rehearsal.time, "sleep", lambda _: None)

    with pytest.raises(RuntimeError, match="URLError"):
        rehearsal._request(
            "POST",
            "https://example.invalid/branches",
            {"branch": {"name": "nlc-test"}},
        )

    assert calls == ["POST"]
