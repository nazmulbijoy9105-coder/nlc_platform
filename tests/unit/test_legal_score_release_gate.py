import pytest

from app.rule_engine import engine as engine_module
from canonical_architecture.rjsc_scope import RJSC_IN_SCOPE_RULE_IDS


@pytest.mark.parametrize(
    "closed_gate",
    ["LEGAL_SCORE_RELEASED", "LEGAL_RELEASE_AUTHORIZED", "SCORING_RELEASE_AUTHORIZED"],
)
def test_any_closed_release_gate_blocks_customer_scoring(monkeypatch, closed_gate):
    for gate in (
        "LEGAL_SCORE_RELEASED",
        "LEGAL_RELEASE_AUTHORIZED",
        "SCORING_RELEASE_AUTHORIZED",
    ):
        monkeypatch.setattr(engine_module, gate, gate != closed_gate)
    monkeypatch.setattr(
        engine_module,
        "VERIFIED_RULE_IDS",
        frozenset(engine_module.PRODUCT_SCORING_RULE_IDS & RJSC_IN_SCOPE_RULE_IDS),
    )

    assert engine_module.legal_score_is_released() is False


def test_missing_rule_specific_legal_verification_blocks_scoring_even_if_switches_open(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_RELEASE_AUTHORIZED", True)
    monkeypatch.setattr(engine_module, "SCORING_RELEASE_AUTHORIZED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())

    assert engine_module.legal_score_is_released() is False


def test_current_repository_release_position_is_fail_closed(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "LEGAL_RELEASE_AUTHORIZED", False)
    monkeypatch.setattr(engine_module, "SCORING_RELEASE_AUTHORIZED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())

    assert engine_module.legal_score_is_released() is False
