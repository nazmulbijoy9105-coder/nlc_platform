from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity
from app.rule_engine.deadlines import DeadlineDefinition, use_deadline_registry
from app.services.company_service import _agm_history_summary


def _synthetic_deadline_registry():
    """Test-only definitions exercise arithmetic, not statutory approval."""
    common = {
        "deadline_days": None,
        "statutory_section": "TEST ONLY — unapproved candidate Section 81(1)",
        "source_url": "https://example.invalid/test-only",
        "scope": "RJSC_PRIVATE_LTD",
        "definition_version": "unit-test-only",
        "enabled": True,
        "source_sha256": "0" * 64,
        "deadline_unit": "MONTH",
        "deadline_direction": "AFTER_EVENT",
        "counting_convention": "CALENDAR_DAYS",
        "exclude_trigger_day": True,
    }
    return (
        DeadlineDefinition(
            rule_id="AGM-001",
            form="TEST",
            anchor_event="incorporation_date",
            deadline_value=18,
            event_type="FIRST_AGM",
            **common,
        ),
        DeadlineDefinition(
            rule_id="AGM-002",
            form="TEST",
            anchor_event="last_agm_date",
            deadline_value=15,
            event_type="SUBSEQUENT_AGM",
            **common,
        ),
    )


def _agm_row(
    agm_date: date,
    *,
    agm_type: str = "ANNUAL",
    held: bool = True,
    verified: bool = True,
    evidence_ref: str | None = "agm-minutes:verified",
):
    return SimpleNamespace(
        agm_date=agm_date,
        agm_type=agm_type,
        agm_held=held,
        agm_held_verified=verified,
        agm_held_evidence_ref=evidence_ref,
        agm_held_verified_at=datetime(2026, 11, 27, tzinfo=timezone.utc)
        if verified else None,
        agm_held_verified_by="reviewer-01" if verified else None,
        is_active=True,
    )


def test_first_agm_provenance_uses_earliest_verified_annual_agm():
    first = _agm_row(date(2024, 10, 1), agm_type="FIRST")
    later = _agm_row(date(2025, 9, 30))
    extraordinary = _agm_row(date(2024, 7, 1), agm_type="EXTRAORDINARY")

    result = _agm_history_summary([later, extraordinary, first], True)

    assert result["agm_history_verified"] is True
    assert result["agm_count"] == 2
    assert result["first_agm_date"] == date(2024, 10, 1)
    assert result["first_agm_date_verified"] is True
    assert result["first_agm_date_evidence_ref"] == "agm-minutes:verified"
    assert result["first_agm_date_verified_by"] == "reviewer-01"
    assert result["last_agm_date"] == date(2025, 9, 30)


def test_first_agm_provenance_fails_closed_when_any_annual_cycle_is_unverified():
    first = _agm_row(date(2024, 10, 1), agm_type="FIRST")
    incomplete = _agm_row(
        date(2025, 9, 30), verified=False, evidence_ref=None
    )

    result = _agm_history_summary([first, incomplete], True)

    assert result["agm_history_verified"] is False
    assert result["agm_count"] is None
    assert result["first_agm_date"] is None
    assert result["first_agm_date_verified"] is False
    assert result["first_agm_date_evidence_ref"] is None


def test_first_agm_date_requires_source_reviewer_and_verification_time():
    profile = CompanyProfile(
        company_id="test-company",
        company_name="Test Company Ltd",
        incorporation_date=date(2023, 1, 1),
        agm_count=2,
        agm_history_verified=True,
        agm_history_evidence_ref="agm-history:verified",
        agm_history_verified_at=date(2026, 11, 27),
        agm_history_verified_by="history-reviewer",
        last_agm_date=date(2025, 10, 1),
        first_agm_date=date(2024, 10, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="agm-minutes:verified",
        first_agm_date_verified_at=date(2026, 11, 27),
        first_agm_date_verified_by="reviewer-01",
        verified_fact_keys=frozenset({"first_agm_date"}),
    )
    engine = NLCRuleEngine()

    assert engine._first_agm_date_is_verified(profile) is True
    with use_deadline_registry(_synthetic_deadline_registry()):
        assert engine._subsequent_agm_deadline_components(profile) is not None

        for field in (
            "first_agm_date_evidence_ref",
            "first_agm_date_verified_by",
            "first_agm_date_verified_at",
        ):
            original = getattr(profile, field)
            setattr(profile, field, None)
            assert engine._first_agm_date_is_verified(profile) is False
            # The separately verified complete history/last event remains
            # sufficient for selecting the latest event anchor.
            assert engine._subsequent_agm_deadline_components(profile) is not None
            setattr(profile, field, original)


def test_verified_later_last_agm_date_takes_precedence_over_first_event():
    profile = CompanyProfile(
        company_id="precedence-company",
        company_name="Precedence Company Ltd",
        agm_count=2,
        agm_history_verified=True,
        agm_history_evidence_ref="agm-history:verified",
        agm_history_verified_at=date(2026, 11, 27),
        agm_history_verified_by="history-reviewer",
        first_agm_date=date(2024, 1, 15),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="first-agm:verified",
        first_agm_date_verified_at=date(2026, 11, 27),
        first_agm_date_verified_by="first-reviewer",
        last_agm_date=date(2025, 6, 30),
    )
    with use_deadline_registry(_synthetic_deadline_registry()):
        components = NLCRuleEngine()._subsequent_agm_deadline_components(profile)

    assert components is not None
    assert components[0] == date(2026, 9, 30)


def test_unverified_first_agm_date_is_not_used_as_statutory_event():
    profile = CompanyProfile(
        company_id="unverified-first-company",
        company_name="Unverified First Company Ltd",
        agm_count=1,
        first_agm_date=date(2024, 10, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="first-agm:source-only",
        # Missing reviewer and verification timestamp.
    )

    assert NLCRuleEngine()._subsequent_agm_deadline_components(profile) is None


def test_first_agm_event_does_not_reopen_agm001_after_verified_holding():
    profile = CompanyProfile(
        company_id="test-company",
        company_name="Test Company Ltd",
        incorporation_date=date(2023, 1, 1),
        agm_count=1,
        agm_history_verified=True,
        agm_history_evidence_ref="agm-history:verified",
        agm_history_verified_at=date(2026, 11, 27),
        agm_history_verified_by="reviewer-01",
        last_agm_date=date(2024, 10, 1),
        first_agm_date=date(2024, 10, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="agm-minutes:verified",
        first_agm_date_verified_at=date(2026, 11, 27),
        first_agm_date_verified_by="reviewer-01",
    )
    engine = NLCRuleEngine()
    engine.evaluate(profile, today=date(2026, 11, 27))

    assert not any(flag.rule_id == "AGM-001" for flag in engine._flags)

def test_verified_history_last_event_remains_valid_without_first_event_fields():
    profile = CompanyProfile(
        company_id="legacy-history-company",
        company_name="Legacy History Ltd",
        incorporation_date=date(2023, 1, 1),
        agm_count=1,
        agm_history_verified=True,
        agm_history_evidence_ref="agm-history:complete",
        agm_history_verified_at=date(2026, 11, 27),
        agm_history_verified_by="reviewer-01",
        last_agm_date=date(2024, 10, 1),
    )
    engine = NLCRuleEngine()

    assert engine._first_agm_date_is_verified(profile) is False
    with use_deadline_registry(_synthetic_deadline_registry()):
        components = engine._subsequent_agm_deadline_components(profile)
    assert components is not None
    assert components[0] == date(2026, 1, 1)


def test_asserted_first_agm_date_without_trust_key_is_not_verified():
    profile = CompanyProfile(
        company_id="asserted-first-date",
        company_name="Asserted Date Ltd",
        agm_count=1,
        first_agm_date=date(2024, 10, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="asserted:untrusted",
        first_agm_date_verified_at=date(2026, 11, 27),
        first_agm_date_verified_by="asserted-reviewer",
        verified_fact_keys=frozenset(),
    )
    assert NLCRuleEngine()._first_agm_date_is_verified(profile) is False


def test_first_agm_is_not_latest_deadline_anchor_when_multiple_meetings_are_known():
    profile = CompanyProfile(
        company_id="multiple-agms-incomplete-history",
        company_name="Multiple AGMs Ltd",
        agm_count=2,
        agm_history_verified=False,
        first_agm_date=date(2024, 1, 15),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="first-agm:verified",
        first_agm_date_verified_at=date(2026, 11, 27),
        first_agm_date_verified_by="reviewer-01",
        verified_fact_keys=frozenset({"first_agm_date"}),
    )

    assert NLCRuleEngine()._subsequent_agm_deadline_components(profile) is None
