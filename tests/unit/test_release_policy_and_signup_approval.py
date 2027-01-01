import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import app.rule_engine.engine as engine
from app.api.admin import approve_signup
from app.models.enums import UserRole


def test_release_needs_only_the_switch_when_review_not_required(monkeypatch):
    monkeypatch.setattr(engine, "LEGAL_REVIEW_REQUIRED", False)
    monkeypatch.setattr(engine, "LEGAL_SCORE_RELEASED", True)
    assert frozenset() == engine.VERIFIED_RULE_IDS
    assert engine.legal_score_is_released() is True
    monkeypatch.setattr(engine, "LEGAL_SCORE_RELEASED", False)
    assert engine.legal_score_is_released() is False


def test_review_gate_can_be_restored(monkeypatch):
    monkeypatch.setattr(engine, "LEGAL_REVIEW_REQUIRED", True)
    monkeypatch.setattr(engine, "LEGAL_SCORE_RELEASED", True)
    assert engine.legal_score_is_released() is False


class _DB:
    def __init__(self, user):
        self.user, self.committed = user, False

    async def execute(self, _stmt):
        return SimpleNamespace(scalar_one_or_none=lambda: self.user)

    async def commit(self):
        self.committed = True


async def test_approval_activates_pending_signup():
    user = SimpleNamespace(is_active=False, role=UserRole.CLIENT_VIEW_ONLY)
    db = _DB(user)
    await approve_signup(str(uuid.uuid4()), admin=None, db=db)
    assert user.is_active and user.role == UserRole.CLIENT_DIRECTOR and db.committed


@pytest.mark.parametrize("active,role", [(True, UserRole.CLIENT_VIEW_ONLY), (False, UserRole.ADMIN_STAFF)])
async def test_approval_rejects_non_pending_users(active, role):
    db = _DB(SimpleNamespace(is_active=active, role=role))
    with pytest.raises(HTTPException) as exc:
        await approve_signup(str(uuid.uuid4()), admin=None, db=db)
    assert exc.value.status_code == 409 and not db.committed


def test_release_policy_never_marks_rules_as_verified():
    import inspect

    import app.services.compliance_service as cs
    import app.services.pdf_report_service as pdf

    for module in (cs, pdf):
        source = inspect.getsource(module)
        assert "legal_review_verified=f.rule_id in release_rule_ids()" not in source
        assert "not in engine_module.release_rule_ids()" not in source
    assert "legal_review_verified=f.rule_id in VERIFIED_RULE_IDS" in inspect.getsource(cs)


def _real_engine(monkeypatch):
    # Deliberately NOT the rule_engine fixture: that one fakes Advocate approvals.
    monkeypatch.setattr(engine, "LEGAL_REVIEW_REQUIRED", False)
    monkeypatch.setattr(engine, "LEGAL_SCORE_RELEASED", True)
    return engine.NLCRuleEngine()


def test_unresolved_core_facts_withhold_the_score(monkeypatch, build_profile):
    out = _real_engine(monkeypatch).evaluate(
        build_profile(agm_count=0, agm_held_this_cycle=False, unfiled_returns_count=2)
    )
    assert out.score_breakdown.final_score is None
    assert out.score_breakdown.override_reason.startswith("UNRESOLVED_FACTS")


def test_blockers_rule():

    def flag(rule_id):
        return SimpleNamespace(rule_id=rule_id, eval_state="UNKNOWN")

    assert engine.unresolved_score_blockers([]) == []
    assert engine.unresolved_score_blockers([flag("AR-001")]) == ["AR-001"]
    assert engine.unresolved_score_blockers([flag("INC-003")]) == []
