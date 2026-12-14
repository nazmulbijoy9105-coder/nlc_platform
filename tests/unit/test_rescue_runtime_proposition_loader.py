from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RESCUE_API = ROOT / "app/api/rescue.py"


def test_rescue_evaluation_loads_persisted_legal_approvals_before_engine():
    source = RESCUE_API.read_text(encoding="utf-8")
    loader = source.index("load_runtime_legal_propositions(db)")
    engine = source.index("engine = NLCRuleEngine()", loader)
    assert loader < engine
    assert "profile.legal_proposition_registry" in source
    assert "profile.qualified_legal_reviewer_ids" in source
    assert "No candidate-registry fallback is permitted." in source
    assert "resolve_current_fact_versions(fact_rows)" in source
    assert '"preserved_verified_hold": bool(' in source

def test_rescue_step_actions_recheck_approval_and_court_order_holds():
    source = RESCUE_API.read_text(encoding="utf-8")
    action = source.index("async def update_rescue_step")
    end = source.index("# POST /rescue/plans/{plan_id}/engagement", action)
    body = source[action:end]
    assert "load_runtime_legal_propositions(db)" in body
    assert "proposition_authorization_status(" in body
    assert "require_persisted=True" in body
    assert "agm_court_order_evidence" in body
    assert "resolve_current_fact_versions(fact_rows)" in body
    company_lock = body.index("with_for_update()")
    fact_read = body.index("select(CompanyFact)")
    step_update = body.index("rescue_svc.update_step(")
    assert company_lock < fact_read < step_update
    assert "Rescue action blocked by a verified court-order review hold." in body
