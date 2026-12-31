from __future__ import annotations

from datetime import date

import app.rule_engine.engine as engine_module
import canonical_architecture.legal_proposition as legal_proposition
from app.services.legal_proposition_runtime import _build_proposition
from app.rule_engine.engine import (
    CompanyProfile,
    ComplianceFlag,
    NLCRuleEngine,
    RevenueTier,
    RuleState,
    Severity,
)


TODAY = date(2026, 11, 13)


def _verified_agm_profile() -> CompanyProfile:
    return CompanyProfile(
        company_id="fixture-company-001",
        company_name="Controlled Evidence Fixture Ltd.",
        incorporation_date=date(2024, 1, 1),
        agm_count=0,
        agm_history_verified=True,
        agm_history_evidence_ref="fixture://authenticated-agm-history",
        agm_history_verified_at=date(2026, 11, 12),
        agm_history_verified_by="fixture-reviewer",
    )


def _finding(
    *,
    rule_id: str = "AGM-001",
    severity: Severity = Severity.RED,
    state: RuleState = RuleState.NON_COMPLIANT,
    eval_state: str = "VIOLATION",
    score_impact: int = 10,
    black_override: bool = False,
) -> ComplianceFlag:
    return ComplianceFlag(
        rule_id=rule_id,
        flag_code="CONTROLLED_FIXTURE",
        severity=severity,
        score_impact=score_impact,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Controlled evaluator test fixture",
        statutory_basis="Controlled fixture only; not a legal conclusion",
        state=state,
        eval_state=eval_state,
        is_black_override=black_override,
        detail={
            "evidence_ref": "fixture://verified-record",
            "statutory_finding_authorized": True,
        },
    )


def test_source_hash_and_verified_facts_without_persisted_approval_remain_unknown(monkeypatch):
    # Source integrity and fact evidence do not substitute for a current,
    # persisted legal approval. The in-process candidate registry is not authority.
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    result = NLCRuleEngine(today=TODAY).evaluate(_verified_agm_profile())
    finding = next(flag for flag in result.flags if flag.rule_id == "AGM-001")

    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert finding.detail["legal_finding_disposition"] == "UNVERIFIED_CANDIDATE_NOT_A_BREACH"


def test_missing_agm_history_is_unknown_not_a_violation():
    company = CompanyProfile(company_id="fixture-unknown", company_name="Unknown Ltd.")
    result = NLCRuleEngine(today=TODAY).evaluate(company)
    finding = next(flag for flag in result.flags if flag.rule_id == "AGM-001")

    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0


def test_unknown_never_enters_scoring_even_if_impact_was_supplied(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    unknown = _finding(
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
        score_impact=25,
    )

    assert unknown.score_impact == 0
    assert NLCRuleEngine(today=TODAY)._eligible_scoring_flags([unknown]) == []


def test_product_allowlist_without_persisted_approval_keeps_score_withheld(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001", "AUD-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001", "AUD-001"}))
    flag = _finding(rule_id="AUD-001")
    engine = NLCRuleEngine(today=TODAY)

    # Environment switches and source hashes do not replace persisted approvals.
    assert engine._eligible_scoring_flags([flag]) == [flag]
    score = engine._calculate_score([flag], CompanyProfile(
        company_id="fixture-score", company_name="Score Fixture Ltd."
    ))
    assert score.category_deductions["AUD"] == 0
    assert score.final_score is None
    assert score.risk_band == Severity.NOT_EVALUATED


def test_product_allowlisted_rule_can_score_in_controlled_release_fixture(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    flag = _finding()
    engine = NLCRuleEngine(today=TODAY)

    eligible = engine._eligible_scoring_flags([flag])
    assert eligible == [flag]
    score = engine._calculate_score(
        [flag], CompanyProfile(company_id="unapproved-agm", company_name="Unapproved Ltd.")
    )
    assert score.category_deductions["AGM"] == 0
    assert score.final_score is None
    assert score.risk_band == Severity.NOT_EVALUATED


def test_product_allowlisted_black_fact_can_activate_authorized_override(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001", "INC-003"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001", "INC-003"}))
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)
    black = _finding(
        rule_id="INC-003",
        severity=Severity.BLACK,
        black_override=True,
    )
    score = NLCRuleEngine(today=TODAY)._calculate_score(
        [black],
        CompanyProfile(company_id="fixture-black", company_name="Black Fixture Ltd."),
    )

    assert score.override_applied is False
    assert score.override_reason == "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"
    assert score.final_score is None
    assert score.risk_band == Severity.NOT_EVALUATED


def test_identical_evidence_and_release_versions_produce_identical_score_hashes():
    company = _verified_agm_profile()
    first = NLCRuleEngine(today=TODAY).evaluate(company).score_breakdown
    second = NLCRuleEngine(today=TODAY).evaluate(company).score_breakdown

    assert first.score_hash
    assert first.score_hash == second.score_hash
    assert first.final_score == second.final_score
    assert first.category_deductions == second.category_deductions


def test_default_runtime_product_release_is_disabled_until_source_verification():
    assert engine_module.VERIFIED_RULE_IDS == frozenset()
    assert engine_module.LEGAL_SCORE_RELEASED is False
    assert engine_module.legal_score_is_released() is False



def test_explicit_product_release_pause_still_withholds_score(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    flag = _finding()
    engine = NLCRuleEngine(today=TODAY)
    assert engine._eligible_scoring_flags([flag]) == []
    result = engine._calculate_score(
        [flag],
        CompanyProfile(company_id="paused-score", company_name="Paused Score Ltd."),
    )
    assert result.category_deductions["AGM"] == 0
    assert result.final_score is None  # closed release gate publishes no arithmetic placeholder
    assert result.risk_band == Severity.NOT_EVALUATED
    assert engine_module.legal_score_is_released() is False


def test_product_release_requires_complete_rjsc_source_verification(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS",
        frozenset({"AGM-001", "AUD-001"}),
    )
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    assert engine_module.legal_score_is_released() is False

    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001", "AUD-001"})
    )
    assert engine_module.legal_score_is_released() is True

    # Empty product allowlist still fails closed even when the switch is on.
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    assert engine_module.legal_score_is_released() is False


def _scoring_source_fixture(*, authenticated: bool):
    # Simulate only the runtime loader's source result. This is not an approval.
    return _build_proposition(
        {
            "rule_id": "AGM-001",
            "revision": 1,
            "authority": {
                "jurisdiction": "BD",
                "official_uri": "https://example.invalid/source",
                "source_sha256": "a" * 64,
                "source_record_ids": ["TEST-SOURCE"],
                "authentication_status": "VERIFIED_PRIMARY_SOURCE",
            },
            "temporal_versions": [{"source_record_id": "TEST-SOURCE"}],
        },
        reviewer_verified=True,
        source_verified=authenticated,
    )


def test_hash_and_approval_signal_cannot_replace_authenticated_rule_source(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    company = _verified_agm_profile()
    company.qualified_legal_reviewer_ids = frozenset({"test-reviewer"})
    source = _scoring_source_fixture(authenticated=False)
    company.legal_proposition_registry = {"AGM-001": source}
    monkeypatch.setattr(legal_proposition, "proposition_authorization_status", lambda *args, **kwargs: {"authorized": True})

    assert not legal_proposition.nlc_rule_has_source("AGM-001", source)
    score = NLCRuleEngine(today=TODAY)._calculate_score([_finding()], company)
    assert score.final_score is None
    assert score.category_deductions["AGM"] == 0
    assert score.risk_band == Severity.NOT_EVALUATED


def test_authenticated_rule_source_does_not_replace_persisted_approval(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    company = _verified_agm_profile()
    company.qualified_legal_reviewer_ids = frozenset({"test-reviewer"})
    source = _scoring_source_fixture(authenticated=True)
    company.legal_proposition_registry = {"AGM-001": source}

    assert legal_proposition.nlc_rule_has_source("AGM-001", source)
    assert not legal_proposition.nlc_rule_has_source("AGM-002", source)
    score = NLCRuleEngine(today=TODAY)._calculate_score([_finding()], company)
    assert score.final_score is None
    assert score.category_deductions["AGM"] == 0
    assert score.risk_band == Severity.NOT_EVALUATED
