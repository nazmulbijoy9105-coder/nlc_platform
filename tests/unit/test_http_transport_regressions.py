"""HTTP transport behavior regressions for AI drafting and webhook delivery."""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.webhook import DeliveryStatus
from app.services import document_service, webhook_service


class FakeResponse:
    def __init__(self, payload, *, status=200, body="ok"):
        self._payload = payload
        self.status = status
        self._body = body
        self.raise_for_status_called = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def raise_for_status(self):
        self.raise_for_status_called = True
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")

    async def json(self):
        return self._payload

    async def text(self):
        return self._body


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


@pytest.mark.asyncio
async def test_ai_provider_calls_preserve_payloads_and_parse_provider_responses(monkeypatch):
    settings = SimpleNamespace(ai_key="test-secret", ai_request_timeout_seconds=12)
    openai_session = FakeSession(
        FakeResponse({"choices": [{"message": {"content": "openai draft"}}]})
    )
    monkeypatch.setattr(
        document_service, "create_http_session", lambda timeout: openai_session
    )
    assert await document_service._call_openai("system", "user", settings) == "openai draft"
    url, request = openai_session.calls[0]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer test-secret"
    assert request["json"]["messages"] == [
        {"role": "system", "content": "system"},
        {"role": "user", "content": "user"},
    ]

    anthropic_session = FakeSession(
        FakeResponse({"content": [{"text": "anthropic draft"}]})
    )
    monkeypatch.setattr(
        document_service, "create_http_session", lambda timeout: anthropic_session
    )
    assert await document_service._call_anthropic("system", "user", settings) == "anthropic draft"
    url, request = anthropic_session.calls[0]
    assert url == "https://api.anthropic.com/v1/messages"
    assert request["headers"]["x-api-key"] == "test-secret"
    assert request["json"]["system"] == "system"

    local_session = FakeSession(FakeResponse({"message": {"content": "local draft"}}))
    settings.local_llm_base_url = "http://127.0.0.1:11434"
    settings.local_llm_model = "test-model"
    monkeypatch.setattr(
        document_service, "create_http_session", lambda timeout: local_session
    )
    assert await document_service._call_local_llm("system", "user", settings) == "local draft"
    url, request = local_session.calls[0]
    assert url == "http://127.0.0.1:11434/api/chat"
    assert request["json"]["stream"] is False


class FakeWebhookDB:
    def __init__(self, endpoint):
        self.endpoint = endpoint
        self.added = []

    async def get(self, model, key):
        return self.endpoint

    def add(self, value):
        self.added.append(value)

    async def flush(self):
        return None


@pytest.mark.asyncio
async def test_webhook_delivery_keeps_no_redirect_and_retry_semantics(monkeypatch):
    endpoint = SimpleNamespace(
        id=uuid4(),
        url="https://hooks.example.test/events",
        secret="webhook-secret",
        is_active=True,
        last_delivery_at=None,
        last_response_code=None,
    )
    db = FakeWebhookDB(endpoint)
    service = webhook_service.WebhookService(db)
    delivery = SimpleNamespace(
        id=uuid4(),
        endpoint_id=endpoint.id,
        event_type="company.fact.updated",
        payload={"company_id": "company-1"},
        attempts=0,
        max_attempts=3,
        status=DeliveryStatus.PENDING,
        response_code=None,
        response_body=None,
        delivered_at=None,
        next_retry_at=None,
        error_message=None,
    )
    session = FakeSession(FakeResponse({}, status=503, body="temporarily unavailable"))
    monkeypatch.setattr(
        webhook_service, "create_http_session", lambda timeout: session
    )

    async def allow_validated_url(url):
        assert url == endpoint.url

    monkeypatch.setattr(webhook_service, "validate_webhook_url", allow_validated_url)
    await service._attempt_delivery(delivery)

    url, request = session.calls[0]
    assert url == endpoint.url
    assert request["allow_redirects"] is False
    assert request["headers"]["X-NLC-Event"] == "company.fact.updated"
    assert request["headers"]["X-NLC-Signature"]
    assert delivery.response_code == 503
    assert delivery.response_body == "temporarily unavailable"
    assert delivery.status is DeliveryStatus.PENDING
    assert delivery.next_retry_at is not None
    assert delivery.error_message == "HTTP 503, will retry"
    assert endpoint.last_response_code == 503
    assert delivery in db.added and endpoint in db.added
