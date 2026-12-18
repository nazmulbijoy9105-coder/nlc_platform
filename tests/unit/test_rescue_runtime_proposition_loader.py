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
    assert "statutory rescue findings remain unauthorized" in source
