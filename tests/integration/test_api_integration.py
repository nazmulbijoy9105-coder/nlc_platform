"""Real HTTP integration tests."""
import pytest
import app.rule_engine.engine as engine_module
import pytest_asyncio


class TestHealthEndpoints:
    @pytest.mark.asyncio
    async def test_root(self, api_client):
        r = await api_client.get("/")
        assert r.status_code == 200

    @pytest.mark.asyncio
    async def test_health(self, api_client):
        r = await api_client.get("/api/v1/health/live")
        assert r.status_code == 200

    @pytest.mark.asyncio
    async def test_docs(self, api_client):
        r = await api_client.get("/api/v1/docs")
        assert r.status_code == 200

    @pytest.mark.asyncio
    async def test_openapi(self, api_client):
        r = await api_client.get("/api/v1/openapi.json")
        assert r.status_code == 200
        assert "paths" in r.json()


class TestRulesAPI:
    @pytest.mark.asyncio
    async def test_rules_list(self, api_client, super_admin_headers):
        r = await api_client.get("/api/v1/rules", headers=super_admin_headers)
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 65
        assert "rule_id" in data[0]

    @pytest.mark.asyncio
    async def test_black_overrides(self, api_client, super_admin_headers, monkeypatch):
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
        r = await api_client.get("/api/v1/rules", headers=super_admin_headers)
        assert r.status_code == 200
        # The catalogue remains visible, but no BLACK override is active while
        # the global legal-score publication gate remains closed.
        rules = r.json()
        assert rules
        assert all(not x["is_black_override"] for x in rules)
        assert all(x["default_severity"] is None for x in rules)
        assert all(x["score_impact"] == 0 for x in rules)
        assert all(
            x["score_impact"] == 0
            for x in rules
            if not x["product_scoring_enabled"]
        )


class TestAuthFlow:
    @pytest.mark.asyncio
    async def test_bad_login(self, api_client):
        r = await api_client.post(
            "/api/v1/auth/login",
            json={"email": "bad@test.com", "password": "BadPass1!"}
        )
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_me_no_token(self, api_client):
        r = await api_client.get("/api/v1/auth/me")
        assert r.status_code in (401, 403)


class TestErrors:
    @pytest.mark.asyncio
    async def test_404(self, api_client):
        r = await api_client.get("/api/v1/nonexistent")
        assert r.status_code == 404
