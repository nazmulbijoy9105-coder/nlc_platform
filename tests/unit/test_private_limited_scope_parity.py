from collections import Counter

from canonical_architecture.private_limited_applicability import (
    PRIVATE_LIMITED_RULE_APPLICABILITY,
)
from canonical_architecture.rjsc_scope import RJSC_RULE_SCOPE
from canonical_architecture.applicability_model import (
    APPLICABILITY_REGISTRY,
    UNRESOLVED_APPLICABILITY_RULE_IDS,
    applicability_assessment_for,
)


def test_private_limited_applicability_has_exact_canonical_85_rule_scope_parity():
    assert set(PRIVATE_LIMITED_RULE_APPLICABILITY) == set(RJSC_RULE_SCOPE)
    counts = Counter(row["rjsc_scope_class"] for row in PRIVATE_LIMITED_RULE_APPLICABILITY.values())
    assert counts == {"IN_SCOPE_RJSC": 28, "PARTIAL": 39, "OUT_OF_SCOPE": 18}


def test_all_85_applicability_records_remain_non_eligible_until_legal_review():
    assert len(PRIVATE_LIMITED_RULE_APPLICABILITY) == 85
    for rule_id, row in PRIVATE_LIMITED_RULE_APPLICABILITY.items():
        scope_class = RJSC_RULE_SCOPE[rule_id]["scope_class"]
        expected_status = {
            "IN_SCOPE_RJSC": "UNASSESSED",
            "PARTIAL": "CONDITIONAL_CANDIDATE_UNVERIFIED",
            "OUT_OF_SCOPE": "OUT_OF_RJSC_SCOPE",
        }[scope_class]
        assert row["private_limited_applicability_status"] == expected_status
        assert row["assessment_eligible"] is False


def test_26_unresolved_policies_keep_candidate_inputs_out_of_legal_conditions():
    assert len(UNRESOLVED_APPLICABILITY_RULE_IDS) == 26
    for rule_id in UNRESOLVED_APPLICABILITY_RULE_IDS:
        policy = APPLICABILITY_REGISTRY[rule_id]
        assessment = applicability_assessment_for(rule_id)
        assert policy.applicability_unresolved is True
        assert policy.conditions == ()
        assert assessment["applicability_verified"] is False
        assert assessment["assessment_eligible"] is False
        assert assessment["candidate_fact_inputs"] == tuple(policy.required_facts)
        assert assessment["candidate_evidence_requirements"] == tuple(policy.evidence_requirements)
        assert not set(policy.required_facts).intersection(policy.conditions)
