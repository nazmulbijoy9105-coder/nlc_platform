"""API exposes product scores while keeping counsel-review status separate."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from uuid import uuid4

from app.api import companies as companies_api
from app.api.companies import _company_to_response, _flag_to_response
import app.rule_engine.engine as engine_module


def _valid_evaluation_run(company, *, score, risk_band, calculated_at):
    from app.compliance.evaluation_integrity import calculate_evaluation_score_hash
    from app.compliance.rule_outcome_ledger import hash_rule_outcomes_snapshot
    from app.rule_engine.engine import RULE_ENGINE_VERSION, SCORING_SPEC_VERSION

    outcomes = [{
        "rule_id": "AGM-001",
        "assessment_source": "NO_FINDING_EMITTED_NOT_PROOF_OF_COMPLIANCE",
        "findings": [],
    }]
    flags_snapshot = []
    fact_provenance_snapshot = []
    score_breakdown_snapshot = {
        "scoring_spec_version": SCORING_SPEC_VERSION,
        "score_reconciles": True,
        "final_score": score,
    }
    outcomes_hash = hash_rule_outcomes_snapshot(outcomes)
    score_hash = calculate_evaluation_score_hash(
        previous_hash=None,
        company_id=company.id,
        score=score,
        risk_band=risk_band,
        calculated_at=calculated_at,
        engine_version=RULE_ENGINE_VERSION,
        trigger_source="TEST",
        flags_snapshot=flags_snapshot,
        fact_provenance_snapshot=fact_provenance_snapshot,
        score_breakdown_snapshot=score_breakdown_snapshot,
        rule_outcomes_hash=outcomes_hash,
        rule_outcomes_snapshot=outcomes,
    )
    return SimpleNamespace(
        company_id=company.id,
        evaluation_status="COMPLETED",
        score=score,
        risk_band=risk_band,
        calculated_at=calculated_at,
        engine_version=RULE_ENGINE_VERSION,
        trigger_source="TEST",
        previous_hash=None,
        score_hash=score_hash,
        flags_snapshot=flags_snapshot,
        fact_provenance_snapshot=fact_provenance_snapshot,
        score_breakdown_snapshot=score_breakdown_snapshot,
        rule_outcomes_snapshot=outcomes,
        rule_outcomes_hash=outcomes_hash,
        rule_catalogue_count=1,
    )


def _company(score, band):
    return SimpleNamespace(
        id=uuid4(),
        company_name="Visibility Test Co",
        registration_number="VIS-001",
        company_type="PRIVATE_LIMITED",
        incorporation_date=date(2020, 1, 1),
        is_active=True,
        current_compliance_score=score,
        current_risk_band=band,
        last_evaluated_at=None,
        directors=[],
        compliance_flags=[],
        financial_year_end=None,
    )


def test_legacy_stored_company_score_stays_hidden_while_release_is_paused(monkeypatch):
    from datetime import datetime, timezone

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    company = _company(88, "GREEN")
    evaluated_at = datetime(2026, 11, 24, tzinfo=timezone.utc)
    company.last_evaluated_at = evaluated_at
    company.updated_at = evaluated_at
    completed_run = _valid_evaluation_run(
        company, score=88, risk_band="GREEN", calculated_at=evaluated_at
    )

    # The evaluation itself is valid and completed; only the release switch
    # should prevent the otherwise publishable score from being exposed.
    response = _company_to_response(company, evaluation_run=completed_run)

    assert response.band == "NOT_EVALUATED"
    assert response.compliance_score is None
    assert response.violation_count == 0
    assert response.active_flags == 0


def test_not_evaluated_company_does_not_expose_placeholder_score():
    response = _company_to_response(_company(100, "NOT_EVALUATED"))

    assert response.band == "NOT_EVALUATED"
    assert response.compliance_score is None


def test_release_switch_does_not_publish_unverified_product_rules(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001"})
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", set())

    from datetime import datetime, timezone

    company = _company(88, "GREEN")
    evaluated_at = datetime.now(timezone.utc)
    company.last_evaluated_at = evaluated_at
    company.updated_at = evaluated_at
    evaluation_run = _valid_evaluation_run(
        company, score=88, risk_band="GREEN", calculated_at=evaluated_at
    )
    response = _company_to_response(company, evaluation_run=evaluation_run)

    assert response.band == "NOT_EVALUATED"
    assert response.compliance_score is None
    assert response.evaluation_status == "NOT_EVALUATED"


def test_unverified_product_flag_withholds_severity_and_score_impact(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001"})
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", set())
    flag = SimpleNamespace(
        id=uuid4(),
        rule_id="AGM-001",
        description="Approved AGM finding",
        flag_code="AGM-001",
        severity="RED",
        score_impact=15,
        evaluation_state="VIOLATION",
        flag_status="ACTIVE",
        triggered_date=date(2026, 10, 1),
        resolved_date=None,
        is_black_override=False,
        resolution_notes=None,
    )

    response = _flag_to_response(flag)

    assert response.severity == "NOT_EVALUATED"
    assert response.score_impact == 0
    assert response.legal_review_status == "NOT_LEGALLY_VERIFIED"
    assert "Candidate product-risk signal" in response.rule_name
    assert "pending source verification and product-owner legal disposition" in response.rule_name


def test_unverified_unknown_product_flag_never_exposes_score_impact(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001"})
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", set())
    flag = SimpleNamespace(
        id=uuid4(),
        rule_id="AGM-001",
        description="Insufficient AGM evidence",
        flag_code="AGM-001",
        severity="RED",
        score_impact=15,
        evaluation_state="UNKNOWN",
        flag_status="ACTIVE",
        triggered_date=date(2026, 10, 1),
        resolved_date=None,
        is_black_override=False,
        resolution_notes=None,
    )
    response = _flag_to_response(flag)
    assert response.severity == "NOT_EVALUATED"
    assert response.score_impact == 0
    assert response.legal_review_status == "NOT_LEGALLY_VERIFIED"


def test_flag_summary_separates_pending_review_from_released_findings(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    import app.rule_engine.engine as engine_module
    from app.services.compliance_service import ComplianceService

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001"})
    summary_result = MagicMock()
    summary_result.mappings.return_value.one_or_none.return_value = {"total_active": 2}
    flags_result = MagicMock()
    flags_result.one.return_value = SimpleNamespace(
        total_active=0,
        black=0,
        red=0,
        yellow=0,
        pending_review=1,
        not_evaluated=1,
    )
    db = MagicMock()
    db.execute = AsyncMock(side_effect=[summary_result, flags_result])

    result = asyncio.run(ComplianceService(db).get_flag_summary(uuid4()))

    assert result["total_active"] == 0
    assert result["black"] == result["red"] == result["yellow"] == 0
    assert result["pending_review"] == 1
    assert result["pending_review_flags"] == 1
    assert result["not_evaluated"] == 1


def test_release_switch_without_product_scoring_rules_hides_company_score(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", set())
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", set())

    from datetime import datetime, timezone

    company = _company(88, "GREEN")
    evaluated_at = datetime.now(timezone.utc)
    company.last_evaluated_at = evaluated_at
    company.updated_at = evaluated_at
    run = _valid_evaluation_run(
        company, score=88, risk_band="GREEN", calculated_at=evaluated_at
    )
    response = _company_to_response(company, evaluation_run=run)

    assert response.band == "NOT_EVALUATED"
    assert response.compliance_score is None
    assert response.violation_count == 0


def test_product_switch_alone_cannot_publish_unverified_score(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001"})
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", set())

    from datetime import datetime, timezone

    company = _company(88, "GREEN")
    evaluated_at = datetime.now(timezone.utc)
    company.last_evaluated_at = evaluated_at
    company.updated_at = evaluated_at
    run = _valid_evaluation_run(
        company, score=88, risk_band="GREEN", calculated_at=evaluated_at
    )
    response = _company_to_response(company, evaluation_run=run)

    assert response.band == "NOT_EVALUATED"
    assert response.compliance_score is None
    assert response.evaluation_status == "NOT_EVALUATED"


def test_released_flag_reports_rule_specific_source_verification(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_RELEASE_AUTHORIZED", True)
    monkeypatch.setattr(engine_module, "SCORING_RELEASE_AUTHORIZED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001"})
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", {"AGM-001"})
    flag = SimpleNamespace(
        id=uuid4(),
        rule_id="AGM-001",
        description="Source-verified AGM finding",
        flag_code="AGM-001",
        severity="RED",
        score_impact=15,
        evaluation_state="VIOLATION",
        flag_status="ACTIVE",
        triggered_date=date(2026, 10, 1),
        resolved_date=None,
        is_black_override=False,
        resolution_notes=None,
    )

    response = _flag_to_response(flag)

    assert response.severity == "RED"
    assert response.score_impact == 15
    assert response.legal_review_status == "LEGALLY_VERIFIED"


def test_out_of_scope_unverified_product_rule_does_not_block_rjsc_score(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_RELEASE_AUTHORIZED", True)
    monkeypatch.setattr(engine_module, "SCORING_RELEASE_AUTHORIZED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", {"AGM-001", "TAX-001"}
    )
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", {"AGM-001"})

    assert companies_api._legal_score_is_released() is True
    from datetime import datetime, timezone

    company = _company(88, "GREEN")
    evaluated_at = datetime.now(timezone.utc)
    company.last_evaluated_at = evaluated_at
    company.updated_at = evaluated_at
    run = _valid_evaluation_run(
        company, score=88, risk_band="GREEN", calculated_at=evaluated_at
    )
    response = _company_to_response(company, evaluation_run=run)
    assert response.band == "GREEN"
    assert response.compliance_score == 88
