import inspect

from app.rule_engine.engine import NLCRuleEngine


def test_legal_authorization_gate_covers_all_in_scope_rjsc_findings_not_only_scored_rules():
    source = inspect.getsource(NLCRuleEngine.evaluate)
    gate_start = source.index("for flag in self._flags:")
    gate_end = source.index("flag.detail = detail", gate_start)
    gate = source[gate_start:gate_end]
    assert "if not is_rjsc_rule_in_scope(flag.rule_id)" in gate
    assert "if flag.rule_id not in PRODUCT_SCORING_RULE_IDS" not in gate
    # Runtime authorization remains fail-closed against the empty legal
    # approval allowlist; persisted approval loading is a separate open gate.
    assert "if flag.rule_id not in VERIFIED_RULE_IDS" in gate
    assert '"statutory_finding_authorized": False' in gate
