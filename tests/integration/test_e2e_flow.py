"""End-to-end flow tests."""
import pytest
import pytest_asyncio

import app.rule_engine.engine as engine_module


class TestFullUserJourney:
    @pytest.mark.asyncio
    async def test_health(self, api_client):
        r = await api_client.get("/api/v1/health/live")
        assert r.status_code == 200

    @pytest.mark.asyncio
    async def test_rules_loaded(self, api_client, super_admin_headers):
        r = await api_client.get("/api/v1/rules", headers=super_admin_headers)
        assert r.status_code == 200
        rules = r.json()
        assert len(rules) >= 75
        ids = {x["rule_id"] for x in rules}
        assert "AGM-001" in ids
        assert "AUD-001" in ids
        assert "ESC-003" in ids

    @pytest.mark.asyncio
    async def test_rjsc_forms(self, api_client, super_admin_headers):
        r = await api_client.get("/api/v1/rjsc-forms/reference", headers=super_admin_headers)
        if r.status_code == 200:
            assert r.json().get("total", 0) >= 13

    @pytest.mark.asyncio
    async def test_auth_enforced(self, api_client):
        r = await api_client.post(
            "/api/v1/companies",
            json={
                "company_name": "T",
                "registration_number": "C-1",
                "company_type": "PRIVATE_LIMITED",
                "registered_address": "Dhaka"
            }
        )
        assert r.status_code in (401, 403, 422)

    @pytest.mark.asyncio
    async def test_api_structure(self, api_client, super_admin_headers):
        r = await api_client.get("/api/v1/openapi.json", headers=super_admin_headers)
        assert r.status_code == 200
        paths = list(r.json().get("paths", {}).keys())
        assert any("/auth/login" in p for p in paths)
        assert any("/companies" in p for p in paths)
        assert any("/rules" in p for p in paths)
        assert any("/rjsc-forms" in p for p in paths)

    @pytest.mark.asyncio
    async def test_black_rules(self, api_client, super_admin_headers, monkeypatch):
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
        r = await api_client.get("/api/v1/rules", headers=super_admin_headers)
        assert r.status_code == 200
        # Catalogue rows remain visible, but BLACK-override outcomes are
        # withheld until the legal score publication gate opens.
        rules = r.json()
        assert rules
        assert all(isinstance(x.get("product_scoring_enabled"), bool) for x in rules)
        assert not any(x.get("is_black_override") for x in rules)
        assert all(x["default_severity"] is None for x in rules)
        assert all(x["score_impact"] == 0 for x in rules)

    @pytest.mark.asyncio
    async def test_statutory_refs(self, api_client, super_admin_headers):
        r = await api_client.get("/api/v1/rules", headers=super_admin_headers)
        assert r.status_code == 200
        for rule in r.json()[:10]:
            assert rule.get("statutory_basis"), f"Rule {rule['rule_id']} missing statutory_basis"


    @pytest.mark.asyncio
    async def test_black_override_is_enabled_only_after_complete_release_gate(
        self, api_client, super_admin_headers, monkeypatch
    ):
        required_ids = frozenset(
            engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
                engine_module.RJSC_IN_SCOPE_RULE_IDS
            )
        )
        assert required_ids
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", required_ids)
        monkeypatch.setattr(
            engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"INC-003"})
        )
        assert engine_module.legal_score_is_released() is True

        response = await api_client.get("/api/v1/rules", headers=super_admin_headers)
        assert response.status_code == 200
        rules = response.json()
        assert all(isinstance(rule.get("product_scoring_enabled"), bool) for rule in rules)
        black_overrides = {
            rule["rule_id"] for rule in rules if rule.get("is_black_override")
        }
        assert black_overrides == {"INC-003"}
