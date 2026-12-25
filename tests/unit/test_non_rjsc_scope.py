"""Scope contract tests for non-RJSC regulatory duties.

These tests preserve BSEC rule identities without asserting that the RJSC
private-limited assessment evaluates securities/listing obligations.
"""
import pytest

from canonical_architecture.rjsc_scope import (
    RJSC_PARTIAL_RULE_IDS,
    RJSC_RULE_SCOPE,
    is_rjsc_rule_in_scope,
)


@pytest.mark.parametrize(
    "rule_id",
    ("BSEC-001", "BSEC-002", "BSEC-003", "BSEC-004"),
)
def test_bsec_rules_are_outside_rjsc_product_scope(rule_id):
    row = RJSC_RULE_SCOPE[rule_id]
    assert row["scope_class"] == "OUT_OF_SCOPE"
    assert row["scope"] == "DISABLED"
    assert row["boundary"] == "NON_RJSC_EXTERNAL_REGULATORY"
    assert not is_rjsc_rule_in_scope(rule_id)
    assert row["score_eligible"] is False
    assert row["risk_eligible"] is False
    assert row["rescue_eligible"] is False
    assert row["release_eligible"] is False


def test_inc007_is_partial_and_not_an_rjsc_release_finding():
    row = RJSC_RULE_SCOPE["INC-007"]
    assert row["scope_class"] == "PARTIAL"
    assert "INC-007" in RJSC_PARTIAL_RULE_IDS
    assert not is_rjsc_rule_in_scope("INC-007")
    assert row["score_eligible"] is False
    assert row["risk_eligible"] is False
    assert row["rescue_eligible"] is False
    assert row["release_eligible"] is False
