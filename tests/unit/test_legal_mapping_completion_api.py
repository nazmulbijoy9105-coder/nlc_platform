import asyncio

from app.api.legal_provenance import list_rule_mapping_completion, router


def test_authenticated_api_exposes_85_rule_mapping_closure_report():
    payload = asyncio.run(list_rule_mapping_completion())
    assert payload["canonical_rule_count"] == 85
    assert payload["coverage"]["mapping_complete_rules"] == 0
    assert payload["coverage"]["mapping_incomplete_rules"] == 85
    assert payload["coverage"]["scoring_release_eligible_rules"] == 0
    assert payload["coverage"]["file_upload_required_rules"] == 0
    assert len(payload["rules"]) == 85
    assert "/legal-provenance/rules/mapping-completion" in {
        route.path for route in router.routes
    }
