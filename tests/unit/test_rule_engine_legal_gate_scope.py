import inspect

from app.rule_engine.engine import NLCRuleEngine


def test_legal_authorization_gate_covers_all_in_scope_rjsc_findings_not_only_scored_rules():
    source = inspect.getsource(NLCRuleEngine.evaluate)
    # Partial rules are informational-only before proposition authorization.
    assert 'scope_row.get("scope_class") == "PARTIAL"' in source
    assert '"release_eligible": False' in source
    assert "require_persisted=True" in source
    assert "if flag.rule_id not in PRODUCT_SCORING_RULE_IDS" not in source
