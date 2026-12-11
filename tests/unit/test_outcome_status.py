from types import SimpleNamespace

import pytest

from app.compliance.outcome_status import derive_compliance_outcome


@pytest.mark.parametrize(
    ("state", "evaluation"),
    [
        ("NON_COMPLIANT", "VIOLATION"),
        ("VERIFIED_ABSENT", "VIOLATION"),
        ("NON_COMPLIANT", "NON_COMPLIANT"),
    ],
)
def test_unreviewed_legal_violation_is_not_a_definitive_non_compliance(state, evaluation):
    flag = SimpleNamespace(
        state=state,
        eval_state=evaluation,
        conditional_applies=True,
        resolved=False,
    )
    assert derive_compliance_outcome(flag, legal_review_verified=False) == "REVIEW_REQUIRED"


def test_qualified_legal_review_is_required_for_definitive_non_compliance():
    flag = SimpleNamespace(
        state="NON_COMPLIANT",
        eval_state="VIOLATION",
        conditional_applies=True,
        resolved=False,
    )
    assert derive_compliance_outcome(flag, legal_review_verified=True) == "NON_COMPLIANT"


def test_engine_compliant_state_without_legal_review_remains_review_required():
    flag = SimpleNamespace(
        state="COMPLIANT",
        eval_state="COMPLIANT",
        conditional_applies=True,
        resolved=False,
    )
    assert derive_compliance_outcome(flag, legal_review_verified=False) == "REVIEW_REQUIRED"


def test_engine_compliant_state_with_legal_review_can_be_compliant():
    flag = SimpleNamespace(
        state="COMPLIANT",
        eval_state="COMPLIANT",
        conditional_applies=True,
        resolved=False,
    )
    assert derive_compliance_outcome(flag, legal_review_verified=True) == "COMPLIANT"


@pytest.mark.parametrize("state", ["UNKNOWN", "CONTRADICTORY", "DISPUTED", "REQUIRES_LAWYER_JUDGMENT"])
def test_incomplete_or_conflicting_legal_facts_cannot_be_definitive(state):
    flag = SimpleNamespace(
        state=state,
        eval_state="UNKNOWN",
        conditional_applies=True,
        resolved=False,
    )
    assert derive_compliance_outcome(flag, legal_review_verified=True) == "REVIEW_REQUIRED"
