import inspect

from app.rule_engine.engine import NLCRuleEngine


def test_legal_authorization_gate_covers_all_in_scope_rjsc_findings_not_only_scored_rules():
    source = inspect.getsource(NLCRuleEngine.evaluate)
    gate_start = source.index("for flag in self._flags:")
    gate_end = source.index("proposition_gate = proposition_authorization_status", gate_start)
    gate = source[gate_start:gate_end]
    assert "scope_row = RJSC_RULE_SCOPE.get(flag.rule_id, {})" in gate
    assert "if scope_row.get(\"scope_class\") == \"PARTIAL\"" in gate
    assert "if not is_rjsc_rule_in_scope(flag.rule_id)" in gate
    assert "if flag.rule_id not in PRODUCT_SCORING_RULE_IDS" not in gate
    assert "require_persisted=True" in gate
