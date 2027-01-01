"""Regression tests for the canonical three-state applicability contract."""

from canonical_architecture.evaluator import evaluate_rule
from canonical_architecture.lifecycle_engine import CanonicalLifecycleEngine
from canonical_architecture.statutory_rules import (
    RuleState,
    STATUTORY_RULE_REGISTRY,
    evaluate_applicability,
)


def test_inc005_uses_a_typed_foreign_shareholder_fact():
    rule = STATUTORY_RULE_REGISTRY["INC-005"]

    assert rule.applies_if == "has_foreign_shareholder"
    assert evaluate_applicability(rule, {}) is RuleState.UNKNOWN
    assert evaluate_applicability(rule, {"has_foreign_shareholder": False}) is RuleState.NOT_APPLICABLE
    assert evaluate_applicability(rule, {"has_foreign_shareholder": True}) is None
    assert evaluate_applicability(rule, {"has_foreign_shareholder": "true"}) is RuleState.UNKNOWN


def test_inc006_requires_all_three_screening_conditions():
    rule = STATUTORY_RULE_REGISTRY["INC-006"]

    assert rule.applies_if_all == ("has_foreign_shareholder", "bida_registered")
    assert rule.applies_if_lt == (("remittance_amount_usd", 50000),)
    assert evaluate_applicability(
        rule,
        {
            "has_foreign_shareholder": True,
            "bida_registered": True,
            "remittance_amount_usd": 49999.99,
        },
    ) is None


def test_inc006_missing_required_fact_is_unknown_not_not_applicable():
    rule = STATUTORY_RULE_REGISTRY["INC-006"]

    assert evaluate_applicability(
        rule,
        {"has_foreign_shareholder": True, "bida_registered": True},
    ) is RuleState.UNKNOWN


def test_inc006_false_predicate_is_not_applicable_even_if_another_fact_is_missing():
    rule = STATUTORY_RULE_REGISTRY["INC-006"]

    assert evaluate_applicability(
        rule,
        {"has_foreign_shareholder": False},
    ) is RuleState.NOT_APPLICABLE


def test_inc006_threshold_boundary_is_not_applicable():
    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    for amount in (50000, 50000.01, 100000):
        assert evaluate_applicability(
            rule,
            {
                "has_foreign_shareholder": True,
                "bida_registered": True,
                "remittance_amount_usd": amount,
            },
        ) is RuleState.NOT_APPLICABLE


def test_inc006_boolean_or_non_numeric_remittance_is_unknown():
    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    for amount in (True, "49999", None):
        assert evaluate_applicability(
            rule,
            {
                "has_foreign_shareholder": True,
                "bida_registered": True,
                "remittance_amount_usd": amount,
            },
        ) is RuleState.UNKNOWN


def test_descriptive_tax_applicability_is_not_executed_as_a_fact_key():
    rule = STATUTORY_RULE_REGISTRY["TAX-002"]

    assert rule.applicability_unresolved is True
    assert rule.applicability_notes.startswith("CONDITIONAL")
    assert evaluate_applicability(rule, {}) is RuleState.UNKNOWN
    finding = evaluate_rule(rule, {}, {})
    assert finding.state is RuleState.UNKNOWN


def test_descriptive_charge_and_membership_scope_remain_unknown():
    for rule_id in ("CHG-001", "MEM-001"):
        rule = STATUTORY_RULE_REGISTRY[rule_id]
        assert rule.applicability_unresolved is True
        assert evaluate_applicability(rule, {}) is RuleState.UNKNOWN


def test_canonical_evaluator_returns_unknown_for_missing_inc005_fact():
    rule = STATUTORY_RULE_REGISTRY["INC-005"]
    finding = evaluate_rule(rule, {}, {})
    assert finding.state is RuleState.UNKNOWN
    assert "applicability unresolved" in finding.reason


def test_lifecycle_and_canonical_evaluator_share_inc005_applicability_states():
    from canonical_architecture.evaluator import EvidenceStatus

    engine = CanonicalLifecycleEngine()
    rule = STATUTORY_RULE_REGISTRY["INC-005"]
    verified_evidence = {
        key: EvidenceStatus.VERIFIED_PRESENT for key in rule.evidence_required
    }

    assert engine.evaluate_finding("INC-005", {}) is RuleState.UNKNOWN
    assert engine.evaluate_finding(
        "INC-005", {}, facts={"has_foreign_shareholder": False}
    ) is RuleState.NOT_APPLICABLE
    assert engine.evaluate_finding(
        "INC-005", verified_evidence, facts={"has_foreign_shareholder": True}
    ) is RuleState.COMPLIANT
    # A bare boolean is not a verification record.
    assert engine.evaluate_finding(
        "INC-005",
        {key: True for key in rule.evidence_required},
        facts={"has_foreign_shareholder": True},
    ) is RuleState.UNKNOWN


def test_lifecycle_preserves_unknown_for_unstructured_tax_scope():
    engine = CanonicalLifecycleEngine()
    assert engine.evaluate_finding(
        "TAX-002", {"DOCUMENTARY_EVIDENCE": True}
    ) is RuleState.UNKNOWN



def test_lbr001_missing_exception_facts_keep_applicability_unknown():
    rule = STATUTORY_RULE_REGISTRY["LBR-001"]

    assert evaluate_applicability(
        rule, {"LABOUR_LICENSE_SCOPE_VERIFIED": True}
    ) is RuleState.UNKNOWN
    assert evaluate_applicability(
        rule,
        {
            "LABOUR_LICENSE_SCOPE_VERIFIED": True,
            "VERIFIED_NON_APPLICABLE_ESTABLISHMENT_CATEGORY": False,
            "VERIFIED_NO_APPLICABLE_DIRECTION": False,
        },
    ) is None


def test_verified_lbr001_exception_makes_rule_not_applicable():
    rule = STATUTORY_RULE_REGISTRY["LBR-001"]

    assert evaluate_applicability(
        rule,
        {
            "LABOUR_LICENSE_SCOPE_VERIFIED": True,
            "VERIFIED_NON_APPLICABLE_ESTABLISHMENT_CATEGORY": True,
            "VERIFIED_NO_APPLICABLE_DIRECTION": False,
        },
    ) is RuleState.NOT_APPLICABLE



def test_inc006_canonical_and_lifecycle_evaluators_have_identical_applicability_results():
    """Facts and evidence are separate inputs; both paths must agree on INC-006."""
    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    engine = CanonicalLifecycleEngine()
    cases = (
        ({}, RuleState.UNKNOWN),
        (
            {"has_foreign_shareholder": False},
            RuleState.NOT_APPLICABLE,
        ),
        (
            {
                "has_foreign_shareholder": True,
                "bida_registered": True,
            },
            RuleState.UNKNOWN,
        ),
        (
            {
                "has_foreign_shareholder": True,
                "bida_registered": True,
                "remittance_amount_usd": "49999",
            },
            RuleState.UNKNOWN,
        ),
        (
            {
                "has_foreign_shareholder": True,
                "bida_registered": True,
                "remittance_amount_usd": 50000,
            },
            RuleState.NOT_APPLICABLE,
        ),
        (
            {
                "has_foreign_shareholder": True,
                "bida_registered": True,
                "remittance_amount_usd": 49999.99,
            },
            RuleState.UNKNOWN,
        ),
    )

    for facts, expected in cases:
        canonical = evaluate_rule(rule, facts, {})
        lifecycle = engine.evaluate_finding("INC-006", {}, facts=facts)
        assert canonical.state is expected
        assert lifecycle is expected
        assert lifecycle is canonical.state


def test_inc006_lifecycle_does_not_treat_applicability_facts_as_evidence():
    engine = CanonicalLifecycleEngine()
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }

    assert engine.evaluate_finding("INC-006", {}, facts=facts) is RuleState.UNKNOWN
    assert engine.evaluate_finding(
        "INC-006",
        {"has_foreign_shareholder": True},
        facts=facts,
    ) is RuleState.UNKNOWN


def test_inc006_submit_new_evidence_accepts_separate_applicability_facts():
    engine = CanonicalLifecycleEngine()
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }

    assert engine.submit_new_evidence(
        "INC-006",
        {},
        facts=facts,
        verification_recorded=True,
    ) is RuleState.UNKNOWN



def test_inc006_canonical_and_lifecycle_evidence_states_match():
    from canonical_architecture.evaluator import EvidenceStatus

    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    engine = CanonicalLifecycleEngine()
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }
    cases = (
        (EvidenceStatus.VERIFIED_PRESENT, EvidenceStatus.VERIFIED_PRESENT, RuleState.COMPLIANT),
        (True, EvidenceStatus.UNVERIFIED, RuleState.UNKNOWN),
        (False, EvidenceStatus.UNVERIFIED, RuleState.UNKNOWN),
        ("VERIFIED_PRESENT", EvidenceStatus.UNVERIFIED, RuleState.UNKNOWN),
        ("VERIFIED_ABSENT", EvidenceStatus.UNVERIFIED, RuleState.UNKNOWN),
        ("CONFLICTING", EvidenceStatus.UNVERIFIED, RuleState.UNKNOWN),
        (EvidenceStatus.VERIFIED_ABSENT, EvidenceStatus.VERIFIED_ABSENT, RuleState.NON_COMPLIANT),
        (EvidenceStatus.CONFLICTING, EvidenceStatus.CONFLICTING, RuleState.CONTRADICTORY),
    )

    for lifecycle_value, canonical_value, expected in cases:
        canonical = evaluate_rule(
            rule,
            facts,
            {"DOCUMENTARY_EVIDENCE": canonical_value},
        )
        lifecycle = engine.evaluate_finding(
            "INC-006",
            {"DOCUMENTARY_EVIDENCE": lifecycle_value},
            facts=facts,
        )
        assert canonical.state is expected
        assert lifecycle is expected
        assert lifecycle is canonical.state


def test_inc006_unrelated_fact_in_evidence_mapping_stays_unknown():
    engine = CanonicalLifecycleEngine()
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }

    assert engine.evaluate_finding(
        "INC-006",
        {"has_foreign_shareholder": True},
        facts=facts,
    ) is RuleState.UNKNOWN



def test_disputed_and_lawyer_judgment_are_distinct_non_scoring_outcomes():
    from canonical_architecture.evaluator import EvidenceStatus

    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }
    disputed = {
        key: EvidenceStatus.DISPUTED for key in rule.evidence_required
    }
    lawyer_review = {
        key: EvidenceStatus.REQUIRES_LAWYER_JUDGMENT
        for key in rule.evidence_required
    }

    assert evaluate_rule(rule, facts, disputed).state is RuleState.DISPUTED
    assert evaluate_rule(rule, facts, lawyer_review).state is RuleState.REQUIRES_LAWYER_JUDGMENT


def test_lifecycle_preserves_disputed_and_lawyer_judgment_without_coercion():
    from canonical_architecture.evaluator import EvidenceStatus

    engine = CanonicalLifecycleEngine()
    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }

    for status, expected in (
        (EvidenceStatus.DISPUTED, RuleState.DISPUTED),
        (
            EvidenceStatus.REQUIRES_LAWYER_JUDGMENT,
            RuleState.REQUIRES_LAWYER_JUDGMENT,
        ),
    ):
        evidence = {key: status for key in rule.evidence_required}
        assert engine.evaluate_finding("INC-006", evidence, facts=facts) is expected



def test_disputed_evidence_prevents_mixed_record_from_becoming_a_breach():
    from canonical_architecture.evaluator import EvidenceStatus

    rule = STATUTORY_RULE_REGISTRY["INC-006"]
    facts = {
        "has_foreign_shareholder": True,
        "bida_registered": True,
        "remittance_amount_usd": 49999,
    }
    evidence = {
        key: EvidenceStatus.VERIFIED_ABSENT for key in rule.evidence_required
    }
    first_key = rule.evidence_required[0]
    evidence[first_key] = EvidenceStatus.DISPUTED

    assert evaluate_rule(rule, facts, evidence).state is RuleState.DISPUTED
