from __future__ import annotations

import pytest

from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.rule_engine.engine import ComplianceFlag, RevenueTier, RuleState, Severity, NLCRuleEngine
from app.services.company_service import _agm_profile_evidence


def _notice_row(**overrides):
    values = {
        "is_active": True,
        "entitled_member_verified": True,
        "entitlement_evidence_ref": "register://member",
        "entitlement_verified_at": datetime.now(timezone.utc),
        "entitlement_verified_by": uuid4(),
        "notice_delivery_status": "SERVED",
        "notice_sent_date": date(2026, 1, 1),
        "notice_evidence_ref": "dispatch://notice",
        "notice_verified": True,
        "notice_verified_at": datetime.now(timezone.utc),
        "notice_verified_by": uuid4(),
        "consent_given": True,
        "consent_received_date": date(2025, 12, 20),
        "consent_evidence_ref": "consent://written",
        "consent_verified": True,
        "consent_verified_at": datetime.now(timezone.utc),
        "consent_verified_by": uuid4(),
        "omission_accidental": None,
        "omission_evidence_ref": None,
        "omission_verified": False,
        "omission_verified_at": None,
        "omission_verified_by": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _agm(**overrides):
    values = {
        "agm_held": True,
        "agm_held_verified": False,
        "agm_held_evidence_ref": None,
        "agm_held_verified_at": None,
        "agm_held_verified_by": None,
        "members_present_verified": False,
        "members_present_evidence_ref": None,
        "members_present_verified_at": None,
        "members_present_verified_by": None,
        "quorum_required_verified": False,
        "quorum_evidence_ref": None,
        "quorum_verified_at": None,
        "quorum_verified_by": None,
        "quorum_required": None,
        "quorum_met": None,
        "auditor_reappointment_verified": False,
        "auditor_reappointment_evidence_ref": None,
        "auditor_reappointment_verified_at": None,
        "auditor_reappointment_verified_by": None,
        "member_register_snapshot_verified": False,
        "member_register_evidence_ref": None,
        "member_register_verified_at": None,
        "member_register_verified_by": None,
        "entitled_members_count": None,
        "notice_evidence": [],
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _verified_roster(rows, count):
    return _agm(
        member_register_snapshot_verified=True,
        member_register_evidence_ref="register://snapshot",
        member_register_verified_at=datetime.now(timezone.utc),
        member_register_verified_by=uuid4(),
        entitled_members_count=count,
        notice_evidence=rows,
    )


def test_calendar_month_arithmetic_clamps_month_end_and_leap_year():
    assert NLCRuleEngine._add_months(date(2024, 1, 31), 18) == date(2025, 7, 31)
    assert NLCRuleEngine._add_months(date(2023, 8, 31), 18) == date(2025, 2, 28)
    assert NLCRuleEngine._add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)


def test_short_notice_requires_written_consent_from_every_entitled_member():
    rows = [
        _notice_row(consent_evidence_ref="consent://member-1"),
        _notice_row(consent_evidence_ref="consent://member-2"),
    ]
    evidence = _agm_profile_evidence(_verified_roster(rows, 2))
    assert evidence["short_notice_consent_verified"] is True
    assert evidence["short_notice_consent_obtained"] is True

    rows[1] = _notice_row(consent_given=False, consent_evidence_ref="consent://member-2")
    evidence = _agm_profile_evidence(_verified_roster(rows, 2))
    assert evidence["short_notice_consent_verified"] is True
    assert evidence["short_notice_consent_obtained"] is False


def test_partial_roster_or_unverified_consent_remains_unknown_not_false():
    rows = [
        _notice_row(),
        _notice_row(consent_verified=False, consent_evidence_ref=None),
    ]
    evidence = _agm_profile_evidence(_verified_roster(rows, 3))
    assert evidence["short_notice_consent_verified"] is False
    assert evidence["short_notice_consent_obtained"] is None


def test_verified_accidental_omission_is_member_specific_exception():
    served = _notice_row(notice_sent_date=date(2026, 1, 2))
    omitted = _notice_row(
        notice_delivery_status="NOT_SERVED",
        notice_sent_date=None,
        omission_accidental=True,
        omission_evidence_ref="minutes://recorded-omission",
        omission_verified=True,
        omission_verified_at=datetime.now(timezone.utc),
        omission_verified_by=uuid4(),
    )
    evidence = _agm_profile_evidence(_verified_roster([served, omitted], 2))
    assert evidence["notice_sent_date"] == date(2026, 1, 2)
    assert evidence["agm_notice_verified_absent"] is False


def test_unverified_accidental_omission_does_not_create_exception():
    served = _notice_row(notice_sent_date=date(2026, 1, 2))
    omitted = _notice_row(
        notice_delivery_status="NOT_SERVED",
        notice_sent_date=None,
        omission_accidental=True,
        omission_evidence_ref="minutes://unverified",
        omission_verified=False,
        omission_verified_at=None,
        omission_verified_by=None,
    )
    evidence = _agm_profile_evidence(_verified_roster([served, omitted], 2))
    assert evidence["notice_sent_date"] is None
    assert evidence["agm_notice_verified_absent"] is True


def test_articles_quorum_requires_verified_clause_and_provenance():
    agm = _agm(
        quorum_required=3,
        quorum_required_verified=True,
        quorum_evidence_ref=None,
        quorum_verified_at=datetime.now(timezone.utc),
        quorum_verified_by=uuid4(),
    )
    evidence = _agm_profile_evidence(agm)
    assert evidence["agm_quorum_required"] is None
    assert evidence["agm_quorum_basis_verified"] is False

    agm.quorum_evidence_ref = "articles://certified-current-articles#quorum"
    evidence = _agm_profile_evidence(agm)
    assert evidence["agm_quorum_required"] == 3
    assert evidence["agm_quorum_basis_verified"] is True


def test_unknown_rule_state_cannot_create_score_impact():
    flag = ComplianceFlag(
        rule_id="AGM-005",
        flag_code="AGM_QUORUM_BASIS_UNKNOWN",
        severity=Severity.NOT_EVALUATED,
        score_impact=15,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Quorum basis is unknown",
        statutory_basis="Section 85(2)(b), Companies Act 1994",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    )
    assert flag.score_impact == 0


def test_missing_agm_minutes_upload_is_not_proof_of_section_89_breach():
    from app.rule_engine.engine import CompanyProfile

    profile = CompanyProfile(
        company_id="s89-no-upload",
        company_name="S89 No Upload Ltd",
        agm_held_this_cycle=True,
        agm_minutes_prepared=False,
        minutes_book_agm_maintained=False,
    )
    engine = NLCRuleEngine(today=date(2026, 12, 9))
    engine._flags = []
    engine._rule_versions = {}
    engine._rule_active = {}
    engine._rule_bases = {}
    engine._catalogue_binding_required = False
    engine._run_agm_rules(profile)

    assert not any(flag.rule_id == "AGM-006" for flag in engine._flags)


def test_verified_minute_book_inspection_routes_section_89_to_review():
    from app.rule_engine.engine import CompanyProfile

    profile = CompanyProfile(
        company_id="s89-inspected",
        company_name="S89 Inspected Ltd",
        agm_held_this_cycle=True,
        agm_minutes_prepared=False,
        minutes_book_agm_maintained=False,
        verified_fact_keys=frozenset({
            "agm_minutes_prepared",
            "minutes_book_agm_maintained",
        }),
        verified_fact_context={
            "agm_minutes_prepared": {
                "document_id": "inspection-report-001",
                "source_reference": "inspection://agm-minutes-001",
            },
            "minutes_book_agm_maintained": {
                "document_id": "inspection-report-001",
                "source_reference": "inspection://minute-book-001",
            },
        },
    )
    engine = NLCRuleEngine(today=date(2026, 12, 9))
    engine._flags = []
    engine._rule_versions = {}
    engine._rule_active = {}
    engine._rule_bases = {}
    engine._catalogue_binding_required = False
    engine._run_agm_rules(profile)

    finding = next(flag for flag in engine._flags if flag.rule_id == "AGM-006")
    assert finding.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert finding.detail["product_upload_absence_is_not_proof"] is True


@pytest.mark.parametrize(
    "company_type,member_count,expected",
    [
        ("PRIVATE_LIMITED", 6, 1),
        ("PRIVATE_LIMITED", 7, 1),
        ("PRIVATE_LIMITED", 8, 2),
        ("PUBLIC_LIMITED", None, 5),
    ],
)
def test_section85_default_quorum_applies_only_after_verified_articles_silence(
    company_type, member_count, expected
):
    agm = _agm(
        quorum_required=None,
        quorum_required_verified=True,
        quorum_evidence_ref="articles://certified-current-articles#reviewed-silent",
        quorum_verified_at=datetime.now(timezone.utc),
        quorum_verified_by=uuid4(),
    )
    if member_count is not None:
        agm = _verified_roster([], member_count)
        agm.quorum_required = None
        agm.quorum_required_verified = True
        agm.quorum_evidence_ref = "articles://certified-current-articles#reviewed-silent"
        agm.quorum_verified_at = datetime.now(timezone.utc)
        agm.quorum_verified_by = uuid4()

    evidence = _agm_profile_evidence(agm, company_type)
    assert evidence["agm_quorum_required"] == expected
    assert evidence["agm_quorum_basis_verified"] is True


def test_section85_default_quorum_is_not_inferred_from_missing_articles_evidence():
    agm = _verified_roster([], 6)
    evidence = _agm_profile_evidence(agm, "PRIVATE_LIMITED")
    assert evidence["agm_quorum_required"] is None
    assert evidence["agm_quorum_basis_verified"] is False


def test_section85_private_default_requires_verified_member_register():
    agm = _agm(
        quorum_required=None,
        quorum_required_verified=True,
        quorum_evidence_ref="articles://certified-current-articles#reviewed-silent",
        quorum_verified_at=datetime.now(timezone.utc),
        quorum_verified_by=uuid4(),
    )
    evidence = _agm_profile_evidence(agm, "PRIVATE_LIMITED")
    assert evidence["agm_quorum_required"] is None
    assert evidence["agm_quorum_basis_verified"] is False
