from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.enums import CalendarEventType
from app.rule_engine.deadlines import DeadlineDefinition, use_deadline_registry
from app.rule_engine.engine import (
    CompanyProfile,
    DirectorChange,
    NLCRuleEngine,
    RuleState,
    Severity,
)
from app.services.company_service import _agm_profile_evidence


TODAY = date(2026, 7, 22)


def _flags(profile: CompanyProfile, today: date = TODAY):
    return NLCRuleEngine(today=today).evaluate(profile).flags


def _by_rule(flags, rule_id):
    return [flag for flag in flags if flag.rule_id == rule_id]


def _fact_context(reference: str) -> dict[str, str]:
    return {"document_id": reference, "source_reference": reference}


def _annual_return_test_registry() -> tuple[DeadlineDefinition, ...]:
    # Synthetic test-only definitions exercise Section 36 event separation.
    # They do not authenticate legal sources or authorize production release.
    common = {
        "source_url": "https://example.invalid/test-only",
        "scope": "RJSC_ONLY",
        "definition_version": "sample-fact-test-only",
        "enabled": True,
        "source_sha256": "a" * 64,
    }
    return (
        DeadlineDefinition(
            rule_id="AR-001",
            event_type=CalendarEventType.FIRST_ANNUAL_LIST.value,
            form="SCHEDULE_X",
            anchor_event="incorporation_date",
            deadline_days=None,
            deadline_unit="MONTH",
            deadline_value=18,
            statutory_section="Section 36(1), Companies Act 1994",
            **common,
        ),
        DeadlineDefinition(
            rule_id="AR-001",
            event_type=CalendarEventType.ANNUAL_RETURN.value,
            form="SCHEDULE_X",
            anchor_event="annual_list_anchor_date",
            deadline_days=21,
            deadline_unit="DAY",
            deadline_value=None,
            statutory_section="Section 36(3) and Schedule X, Companies Act 1994",
            **common,
        ),
    )



@pytest.mark.parametrize("member_count,expected_quorum", [(6, 2), (7, 3)])
def test_sample_a_private_company_default_quorum_uses_verified_articles_silence(
    member_count: int, expected_quorum: int
):
    reviewer = uuid4()
    meeting = SimpleNamespace(
        agm_held=True,
        agm_held_verified=True,
        agm_held_evidence_ref="fixture://agm-held",
        agm_held_verified_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
        agm_held_verified_by=reviewer,
        members_present=expected_quorum,
        members_present_verified=True,
        members_present_evidence_ref="fixture://attendance-register",
        members_present_verified_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
        members_present_verified_by=reviewer,
        quorum_required=None,
        quorum_required_verified=True,
        quorum_evidence_ref="fixture://certified-articles-silent-on-quorum",
        quorum_verified_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
        quorum_verified_by=reviewer,
        member_register_snapshot_verified=True,
        member_register_evidence_ref="fixture://member-register",
        member_register_verified_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
        member_register_verified_by=reviewer,
        entitled_members_count=member_count,
        notice_evidence=[],
        quorum_met=True,
    )
    evidence = _agm_profile_evidence(meeting, "PRIVATE_LIMITED")
    assert evidence["agm_quorum_required"] == expected_quorum
    assert evidence["agm_quorum_basis_verified"] is True

def test_sample_a_seven_member_private_company_without_verified_articles_is_unknown():
    profile = CompanyProfile(
        company_id="sample-a-7-members",
        company_name="Sample A Ltd",
        verified_fact_keys=frozenset({"agm_held_this_cycle", "members_present_at_agm"}),
        verified_fact_context={
            "agm_held_this_cycle": _fact_context("fixture://agm-attendance-record"),
            "members_present_at_agm": _fact_context("fixture://agm-attendance-record"),
        },
        company_type="PRIVATE_LIMITED",
        member_count=7,
        agm_held_this_cycle=True,
        members_present_at_agm=2,
        agm_attendance_verified=True,
        agm_attendance_evidence_ref="fixture://agm-attendance",
        agm_quorum_basis_verified=False,
    )
    finding = _by_rule(_flags(profile), "AGM-005")
    assert len(finding) == 1
    assert finding[0].state == RuleState.UNKNOWN
    assert finding[0].severity == Severity.NOT_EVALUATED
    assert finding[0].score_impact == 0


def test_sample_a_verified_three_member_quorum_is_not_flagged():
    profile = CompanyProfile(
        company_id="sample-a-verified-quorum",
        company_name="Sample A Verified Ltd",
        company_type="PRIVATE_LIMITED",
        verified_fact_keys=frozenset({
            "agm_held_this_cycle",
            "members_present_at_agm",
            "agm_quorum_required",
        }),
        verified_fact_context={
            "agm_held_this_cycle": _fact_context("fixture://agm-attendance-record"),
            "members_present_at_agm": _fact_context("fixture://agm-attendance-record"),
            "agm_quorum_required": _fact_context("fixture://certified-articles-review"),
        },
        member_count=7,
        agm_held_this_cycle=True,
        members_present_at_agm=3,
        agm_attendance_verified=True,
        agm_attendance_evidence_ref="fixture://agm-attendance",
        agm_quorum_required=3,
        agm_quorum_basis_verified=True,
        agm_quorum_evidence_ref="fixture://certified-articles-review",
    )
    assert _by_rule(_flags(profile), "AGM-005") == []


def test_sample_b_unanimous_verified_short_notice_consent_is_not_defective():
    profile = CompanyProfile(
        company_id="sample-b-short-notice",
        company_name="Sample B Ltd",
        verified_fact_keys=frozenset({
            "agm_scheduled_date",
            "notice_sent_date",
            "short_notice_consent_obtained",
        }),
        verified_fact_context={
            "agm_scheduled_date": _fact_context("fixture://agm-notice-record"),
            "notice_sent_date": _fact_context("fixture://agm-notice-record"),
            "short_notice_consent_obtained": _fact_context("fixture://all-member-consents"),
        },
        agm_scheduled_date=date(2026, 6, 30),
        notice_sent_date=date(2026, 6, 20),
        short_notice_consent_obtained=True,
        short_notice_consent_verified=True,
        short_notice_consent_evidence_ref="fixture://all-member-consents",
    )
    assert _by_rule(_flags(profile), "AGM-003") == []


def test_sample_c_verified_accidental_omission_does_not_create_notice_default():
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    reviewer = uuid4()
    served = SimpleNamespace(
        is_active=True,
        entitled_member_verified=True,
        entitlement_evidence_ref="fixture://member-register-1",
        entitlement_verified_at=now,
        entitlement_verified_by=reviewer,
        notice_delivery_status="SERVED",
        notice_sent_date=date(2026, 6, 1),
        notice_evidence_ref="fixture://notice-1",
        notice_verified=True,
        notice_verified_at=now,
        notice_verified_by=reviewer,
        consent_given=None,
        consent_evidence_ref=None,
        consent_verified=False,
        consent_verified_at=None,
        consent_verified_by=None,
        omission_accidental=None,
        omission_evidence_ref=None,
        omission_verified=False,
        omission_verified_at=None,
        omission_verified_by=None,
    )
    omitted = SimpleNamespace(
        **{
            **vars(served),
            "notice_delivery_status": "NOT_SERVED",
            "notice_sent_date": None,
            "notice_evidence_ref": "fixture://delivery-attempt",
            "omission_accidental": True,
            "omission_evidence_ref": "fixture://accidental-omission-record",
            "omission_verified": True,
            "omission_verified_at": now,
            "omission_verified_by": reviewer,
        }
    )
    meeting = SimpleNamespace(
        member_register_snapshot_verified=True,
        member_register_evidence_ref="fixture://member-register",
        member_register_verified_at=now,
        member_register_verified_by=reviewer,
        entitled_members_count=2,
        notice_evidence=[served, omitted],
    )
    evidence = _agm_profile_evidence(meeting)
    assert evidence["agm_notice_verified_absent"] is False
    assert evidence["notice_sent_date"] == date(2026, 6, 1)

    profile = CompanyProfile(
        company_id="sample-c-accidental-omission",
        company_name="Sample C Ltd",
        verified_fact_keys=frozenset({"agm_scheduled_date", "notice_sent_date"}),
        verified_fact_context={
            "agm_scheduled_date": _fact_context("fixture://agm-notice-record"),
            "notice_sent_date": _fact_context("fixture://agm-notice-record"),
        },
        agm_scheduled_date=date(2026, 6, 30),
        **{
            key: value for key, value in evidence.items()
            if key in CompanyProfile.__dataclass_fields__
        },
    )
    assert _by_rule(_flags(profile), "AGM-003") == []
    assert _by_rule(_flags(profile), "AGM-004") == []


def test_sample_d_missing_minutes_upload_is_not_evidence_of_absence():
    profile = CompanyProfile(
        company_id="sample-d-minutes-unverified",
        company_name="Sample D Ltd",
        agm_held_this_cycle=True,
        agm_minutes_prepared=False,
    )
    assert _by_rule(_flags(profile), "AGM-006") == []


def test_sample_d_verified_minute_book_inspection_routes_to_legal_review():
    profile = CompanyProfile(
        company_id="sample-d-minutes-inspected",
        company_name="Sample D Inspected Ltd",
        verified_fact_keys=frozenset({
            "agm_minutes_prepared",
            "minutes_book_agm_maintained",
        }),
        verified_fact_context={
            "agm_minutes_prepared": {
                "document_id": "fixture://agm-minutes-inspection",
                "source_reference": "fixture://agm-minutes-inspection",
            },
            "minutes_book_agm_maintained": {
                "document_id": "fixture://minute-book-inspection",
                "source_reference": "fixture://minute-book-inspection",
            },
        },
        agm_held_this_cycle=True,
        agm_minutes_prepared=False,
        minutes_book_agm_maintained=False,
    )
    finding = _by_rule(_flags(profile), "AGM-006")
    assert len(finding) == 1
    assert finding[0].state == RuleState.UNKNOWN
    assert finding[0].detail["scope_class"] == "PARTIAL"
    assert finding[0].severity == Severity.NOT_EVALUATED
    assert finding[0].score_impact == 0


def test_sample_e_unverified_share_capital_scope_keeps_annual_list_unknown():
    # A reported non-filing cannot be assessed until the company is proven
    # to fall within the share-capital annual-list obligation.
    profile = CompanyProfile(
        company_id="sample-e-unverified-return",
        company_name="Sample E Ltd",
    )
    finding = _by_rule(_flags(profile), "AR-001")
    assert len(finding) == 1
    assert finding[0].state == RuleState.UNKNOWN
    assert finding[0].severity == Severity.NOT_EVALUATED
    assert finding[0].score_impact == 0


def test_sample_e_verified_rjsc_filing_after_21_days_remains_candidate_without_legal_approval():
    profile = CompanyProfile(
        company_id="sample-e-late-filed-return",
        company_name="Sample E Late Filed Ltd",
        has_share_capital=True,
        incorporation_date=date(2020, 1, 1),
        verified_fact_keys=frozenset({
            "has_share_capital",
            "incorporation_date",
            "annual_list_anchor_date",
        }),
        verified_fact_context={
            "has_share_capital": _fact_context("fixture://company-register"),
            "incorporation_date": _fact_context("fixture://incorporation-certificate"),
            "annual_list_anchor_date": _fact_context("fixture://agm-minutes"),
        },
        first_annual_list_filed=True,
        first_annual_list_filed_date=date(2021, 6, 30),
        first_annual_list_status_verified=True,
        first_annual_list_status_evidence_ref="fixture://first-annual-list-receipt",
        first_annual_list_status_verified_at=date(2021, 6, 30),
        first_annual_list_status_verified_by="fixture-reviewer",
        annual_list_anchor_date=date(2026, 6, 1),
        annual_list_anchor_verified=True,
        annual_list_anchor_evidence_ref="fixture://agm-minutes",
        annual_list_filed=True,
        annual_list_filed_date=date(2026, 7, 1),
        annual_list_filing_status_verified=True,
        annual_list_filing_status_evidence_ref="fixture://rjsc-certified-filing-receipt",
        annual_list_filing_status_verified_at=date(2026, 7, 22),
        annual_list_filing_status_verified_by="fixture-reviewer",
    )
<<<<<<< HEAD
    finding = _by_rule(_flags(profile), "AR-001")
    assert len(finding) == 1
    assert finding[0].flag_code == "ANNUAL_RETURN_FILED_LATE"
    assert finding[0].state == RuleState.UNKNOWN
    assert finding[0].eval_state == "UNKNOWN"
    assert finding[0].severity == Severity.NOT_EVALUATED
    assert finding[0].detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert finding[0].detail["candidate_eval_state"] == "VIOLATION"
    assert finding[0].detail["legal_finding_disposition"] == "UNVERIFIED_CANDIDATE_NOT_A_BREACH"
    assert finding[0].score_impact == 0
    assert finding[0].detail["delay_days"] == 9
=======
    with use_deadline_registry(_annual_return_test_registry()):
        finding = _by_rule(_flags(profile), "AR-001")
    target = [flag for flag in finding if flag.flag_code == "ANNUAL_RETURN_FILED_LATE"]
    assert len(target) == 1
    assert target[0].state == RuleState.UNKNOWN
    assert target[0].eval_state == "UNKNOWN"
    assert target[0].severity == Severity.NOT_EVALUATED
    assert target[0].detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert target[0].detail["candidate_eval_state"] == "VIOLATION"
    assert target[0].detail["candidate_score_impact"] > 0
    assert target[0].detail["statutory_finding_authorized"] is False
    assert target[0].detail["legal_validation_status"] == "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW"
    assert target[0].score_impact == 0
    assert target[0].detail["delay_days"] == 9
>>>>>>> origin/fix/rjsc-inc006-source-gate-20261231


def test_sample_e_verified_rjsc_non_filing_after_21_days_remains_candidate_without_legal_approval():
    profile = CompanyProfile(
        company_id="sample-e-verified-return",
        company_name="Sample E Verified Ltd",
        has_share_capital=True,
        incorporation_date=date(2020, 1, 1),
        verified_fact_keys=frozenset({
            "has_share_capital",
            "incorporation_date",
            "annual_list_anchor_date",
        }),
        verified_fact_context={
            "has_share_capital": _fact_context("fixture://company-register"),
            "incorporation_date": _fact_context("fixture://incorporation-certificate"),
            "annual_list_anchor_date": _fact_context("fixture://agm-minutes"),
        },
        first_annual_list_filed=True,
        first_annual_list_filed_date=date(2021, 6, 30),
        first_annual_list_status_verified=True,
        first_annual_list_status_evidence_ref="fixture://first-annual-list-receipt",
        first_annual_list_status_verified_at=date(2021, 6, 30),
        first_annual_list_status_verified_by="fixture-reviewer",
        annual_list_anchor_date=date(2026, 6, 30),
        annual_list_anchor_verified=True,
        annual_list_anchor_evidence_ref="fixture://agm-minutes",
        annual_list_filed=False,
        annual_list_filing_status_verified=True,
        annual_list_filing_status_evidence_ref="fixture://rjsc-certified-search",
        annual_list_filing_status_verified_at=date(2026, 7, 22),
        annual_list_filing_status_verified_by="fixture-reviewer",
    )
<<<<<<< HEAD
    finding = _by_rule(_flags(profile), "AR-001")
    assert len(finding) == 1
    assert finding[0].flag_code == "ANNUAL_RETURN_DEFAULT"
    assert finding[0].state == RuleState.UNKNOWN
    assert finding[0].eval_state == "UNKNOWN"
    assert finding[0].severity == Severity.NOT_EVALUATED
    assert finding[0].detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert finding[0].detail["candidate_eval_state"] == "VIOLATION"
    assert finding[0].detail["legal_finding_disposition"] == "UNVERIFIED_CANDIDATE_NOT_A_BREACH"
    assert finding[0].score_impact == 0
=======
    with use_deadline_registry(_annual_return_test_registry()):
        finding = _by_rule(_flags(profile), "AR-001")
    target = [flag for flag in finding if flag.flag_code == "ANNUAL_RETURN_DEFAULT"]
    assert len(target) == 1
    assert target[0].state == RuleState.UNKNOWN
    assert target[0].eval_state == "UNKNOWN"
    assert target[0].severity == Severity.NOT_EVALUATED
    assert target[0].detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert target[0].detail["candidate_eval_state"] == "VIOLATION"
    assert target[0].detail["candidate_score_impact"] > 0
    assert target[0].detail["statutory_finding_authorized"] is False
    assert target[0].detail["legal_validation_status"] == "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW"
    assert target[0].score_impact == 0
>>>>>>> origin/fix/rjsc-inc006-source-gate-20261231


def test_sample_f_verified_first_auditor_appointment_remains_candidate_without_legal_approval():
    profile = CompanyProfile(
        company_id="sample-f-first-auditor",
        company_name="Sample F Ltd",
        verified_fact_keys=frozenset({
            "incorporation_date",
            "first_auditor_appointed",
            "first_auditor_appointment_date",
        }),
        verified_fact_context={
            "incorporation_date": _fact_context("fixture://incorporation-certificate"),
            "first_auditor_appointment_date": _fact_context("fixture://board-appointment-resolution"),
        },
        incorporation_date=date(2026, 1, 31),
        first_auditor_appointed=True,
        first_auditor_appointment_date=date(2026, 3, 2),
        first_auditor_appointment_verified=True,
        first_auditor_appointment_evidence_ref="fixture://board-appointment-resolution",
        first_auditor_appointment_verified_at=date(2026, 3, 3),
        first_auditor_appointment_verified_by="fixture-reviewer",
    )
<<<<<<< HEAD
    finding = _by_rule(_flags(profile, date(2026, 3, 10)), "AUD-001")
    assert len(finding) == 1
    assert finding[0].flag_code == "FIRST_AUDITOR_APPOINTED_LATE"
    assert finding[0].state == RuleState.UNKNOWN
    assert finding[0].eval_state == "UNKNOWN"
    assert finding[0].severity == Severity.NOT_EVALUATED
    assert finding[0].detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert finding[0].detail["candidate_eval_state"] == "VIOLATION"
    assert finding[0].detail["legal_finding_disposition"] == "UNVERIFIED_CANDIDATE_NOT_A_BREACH"
    assert finding[0].score_impact == 0
    assert finding[0].detail["deadline"] == "2026-02-28"
    assert finding[0].detail["calculation_method"] == "calendar_month"
=======
    definition = DeadlineDefinition(
        rule_id="AUD-001",
        event_type=CalendarEventType.AUDITOR_APPOINTMENT.value,
        form="AUDITOR_APPOINTMENT",
        anchor_event="incorporation_date",
        deadline_days=None,
        deadline_unit="MONTH",
        deadline_value=1,
        statutory_section="Section 210(2), Companies Act 1994",
        source_url="https://example.invalid/test-only",
        scope="RJSC_ONLY",
        definition_version="sample-fact-test-only",
        enabled=True,
        source_sha256="a" * 64,
    )
    with use_deadline_registry((definition,)):
        finding = _by_rule(_flags(profile, date(2026, 3, 10)), "AUD-001")
    target = [flag for flag in finding if flag.flag_code == "FIRST_AUDITOR_APPOINTED_LATE"]
    assert len(target) == 1
    assert target[0].state == RuleState.UNKNOWN
    assert target[0].eval_state == "UNKNOWN"
    assert target[0].severity == Severity.NOT_EVALUATED
    assert target[0].detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert target[0].detail["candidate_eval_state"] == "VIOLATION"
    assert target[0].detail["candidate_score_impact"] > 0
    assert target[0].detail["statutory_finding_authorized"] is False
    assert target[0].detail["legal_validation_status"] == "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW"
    assert target[0].score_impact == 0
    assert target[0].detail["deadline_date"] == "2026-02-28"
    assert target[0].detail["deadline_unit"] == "MONTH"
    assert target[0].detail["deadline_value"] == 1


def test_sample_g_director_consent_filed_after_section_93_2_thirty_days_is_review_only():
    profile = CompanyProfile(
        company_id="sample-g-director-consent-late",
        company_name="Sample G Ltd",
        director_changes=[
            DirectorChange(
                director_id="director-1",
                event_type="appointment",
                event_date=date(2026, 1, 1),
                event_date_verified=True,
                event_date_evidence_ref="fixture://director-appointment-resolution",
                consent_filed=True,
                consent_filed_date=date(2026, 2, 1),
                consent_verified=True,
                consent_evidence_ref="fixture://rjsc-form-ix-filing-receipt",
            )
        ],
    )
    definition = DeadlineDefinition(
        rule_id="DIR-007",
        event_type="appointment",
        form="FORM_IX",
        anchor_event="appointment_date",
        deadline_days=30,
        statutory_section="Section 93(2), Companies Act 1994",
        source_url="https://example.invalid/test-only",
        scope="RJSC_ONLY",
        definition_version="sample-fact-test-only",
        enabled=True,
        source_sha256="a" * 64,
    )
    with use_deadline_registry((definition,)):
        finding = _by_rule(_flags(profile), "DIR-007")
    target = [flag for flag in finding if flag.flag_code == "DIRECTOR_CONSENT_LEGAL_BASIS_UNRESOLVED"]
    assert len(target) == 1
    assert target[0].state == RuleState.UNKNOWN
    assert target[0].severity == Severity.NOT_EVALUATED
    assert target[0].score_impact == 0
    # The disputed s.92/s.93(2) anchor must not emit a calculated deadline.
    assert "statutory_deadline" not in target[0].detail
    assert "delay" not in target[0].detail
>>>>>>> origin/fix/rjsc-inc006-source-gate-20261231
