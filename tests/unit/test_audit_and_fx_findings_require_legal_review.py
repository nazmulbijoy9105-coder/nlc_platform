"""Audit-readiness prompts are informational; FX is outside RJSC scope."""
from datetime import date

from app.rule_engine.engine import CompanyProfile, NLCRuleEngine


def _evaluate(**overrides):
    profile = CompanyProfile(
        company_id="audit-fx-evidence-test",
        company_name="Audit FX Evidence Test Ltd",
        incorporation_date=date(2020, 1, 15),
        **overrides,
    )
    return NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)


def _partial_information_row(output, rule_id: str):
    matches = [
        row for row in output.informational_flags if row["rule_id"] == rule_id
    ]
    assert len(matches) == 1
    row = matches[0]
    assert row["scope"] == "PARTIAL"
    assert row["evaluation_state"] == "REQUIRES_LEGAL_REVIEW"
    assert row["reason"] == "PARTIAL_SCOPE_NON_SCORING"
    # Partial-scope serialization intentionally carries no legal finding,
    # severity, breach state or score impact.
    assert not {"severity", "state", "score_impact", "eval_state"} & set(row)
    return row


def test_aud002_pre_agm_readiness_is_an_information_only_prompt():
    output = _evaluate(
        agm_scheduled_date=date(2026, 11, 20),
        audit_complete=False,
        audit_completion_verified=True,
        audit_completion_evidence_ref="AUDIT-STATUS-001",
        audit_completion_verified_at=date(2026, 11, 14),
        audit_completion_verified_by="reviewer-1",
    )
    row = _partial_information_row(output, "AUD-002")
    assert "review prompt" in row["description"].lower()


def test_aud003_incomplete_audit_at_agm_is_an_information_only_prompt():
    output = _evaluate(
        agm_held_this_cycle=True,
        audit_complete=False,
        audit_completion_verified=True,
        audit_completion_evidence_ref="AUDIT-STATUS-002",
        audit_completion_verified_at=date(2026, 11, 14),
        audit_completion_verified_by="reviewer-1",
    )
    row = _partial_information_row(output, "AUD-003")
    assert "review prompt" in row["description"].lower()


def test_fx_profile_boolean_does_not_enter_rjsc_assessment():
    output = _evaluate(foreign_exchange_violation=True)
    assert not any(flag.rule_id == "FX-001" for flag in output.flags)
    assert not any(row["rule_id"] == "FX-001" for row in output.informational_flags)
