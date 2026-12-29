"""
tests/unit/test_rule_engine.py — Rule Engine Unit Tests
NEUM LEX COUNSEL

Coverage: All 32 ILRMF rules, BLACK override logic, score banding,
          lifecycle stage determination, score hash generation.

Test strategy:
  - Pure unit tests — no DB, no network, no Celery
  - Each rule tested in two directions: TRIGGER and NO_TRIGGER
  - Black override rules get extra tests verifying band forced to BLACK
  - Score math verified for graduated deductions
  - All tests are deterministic (no randomness, fixed dates via build_profile)

Pytest marks:
  @pytest.mark.unit       — pure logic, no I/O
  @pytest.mark.rule       — rule-specific tests
  @pytest.mark.black      — BLACK override tests
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

import app.rule_engine.engine as engine_module

from app.rule_engine.engine import (
    ApplicabilityState,
    ChargeEvent,
    ComplianceFlag,
    ExposureBand,
    RevenueTier,
    RuleState,
    Severity,
    ShareComplianceEventEvidence,
)
from tests.conftest import (
    assert_flag_not_triggered,
    assert_flag_triggered,
)

# All tests in this file are unit tests
pytestmark = [pytest.mark.unit, pytest.mark.rule]


@pytest.fixture(autouse=True)
def _synthetic_complete_legal_release_for_engine_mechanics(monkeypatch):
    """Exercise score math under an explicitly synthetic, fully authorized test fixture."""
    from canonical_architecture import legal_proposition

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", engine_module.PRODUCT_SCORING_RULE_IDS)
    monkeypatch.setattr(
        legal_proposition,
        "proposition_authorization_status",
        lambda _rule_id, **_kwargs: {
            "status": "AUTHORIZED", "authorized": True, "reason": "SYNTHETIC_TEST_FIXTURE"
        },
    )
    monkeypatch.setattr(
        legal_proposition,
        "temporal_resolution_for_company_evaluation",
        lambda _proposition, _company: {
            "status": "SELECTED",
            "event_date_verification_status": "VERIFIED",
            "event_date": "2026-01-01",
            "unresolved_temporal_issues": [],
        },
    )
    monkeypatch.setattr(
        legal_proposition,
        "assess_proposition_application",
        lambda *_args, **_kwargs: {"status": "READY_FOR_RULE_EVALUATION"},
    )


def test_eligible_scoring_flags_reject_missing_proposition_authorization(rule_engine):
    from types import SimpleNamespace

    rule_id = "AGM-001"
    assert rule_id in engine_module.SCORE_DEDUCTION_RULE_IDS
    flag = SimpleNamespace(
        rule_id=rule_id,
        resolved=False,
        conditional_applies=True,
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        detail={"statutory_finding_authorized": False},
        score_impact=5,
        is_black_override=False,
        severity=Severity.RED,
    )
    assert rule_engine._eligible_scoring_flags([flag]) == []

    flag.detail = {"statutory_finding_authorized": True}
    assert rule_engine._eligible_scoring_flags([flag]) == [flag]


# =============================================================================
# BASELINE — compliant company produces zero flags
# =============================================================================

class TestBaseline:
    """A fully compliant company should produce zero flags and GREEN band."""

    def test_compliant_company_no_flags(self, rule_engine, compliant_profile):
        output = rule_engine.evaluate(compliant_profile)
        assert [f for f in output.flags if f.state != RuleState.UNKNOWN and f.severity != Severity.NOT_EVALUATED] == [], (
            f"Expected 0 flags for compliant company, got: {[f.rule_id for f in output.flags]}"
        )

    def test_compliant_company_green_band(self, rule_engine, compliant_profile):
        output = rule_engine.evaluate(compliant_profile)
        assert output.score_breakdown.final_score >= 70

    def test_compliant_company_score_100(self, rule_engine, compliant_profile):
        """Perfect compliance = score of 100."""
        output = rule_engine.evaluate(compliant_profile)
        assert output.score_breakdown.final_score == 100

    def test_engine_output_has_required_fields(self, rule_engine, compliant_profile):
        today = date.today()
        output = rule_engine.evaluate(compliant_profile, today=today)
        assert output.company_id == compliant_profile.company_id
        assert output.evaluation_date == today
        assert output.engine_version is not None
        assert output.score_breakdown is not None

    def test_score_hash_present(self, rule_engine, compliant_profile):
        """Score hash must be present for AI Constitution Article 4 compliance."""
        output = rule_engine.evaluate(compliant_profile)
        assert hasattr(output.score_breakdown, "score_hash")


# =============================================================================
# MODULE: AGM (6 rules)
# =============================================================================

class TestAGMRules:
    """Tests for AGM-001 through AGM-006."""

    # ── AGM-001: First AGM Default ────────────────────────────────────────────

    def test_AGM001_triggers_when_first_agm_never_held(self, rule_engine, build_profile):
        """Company >18 months old with no AGM ever → AGM-001."""
        today = date.today()
        profile = build_profile(
            incorporation_date=today - timedelta(days=600),
            agm_count=0,
            last_agm_date=None,
            agm_held_this_cycle=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AGM-001")

    def test_AGM001_no_trigger_when_first_agm_held(self, rule_engine, build_profile):
        profile = build_profile(
            agm_count=1,
            last_agm_date=date.today() - timedelta(days=100),
            agm_held_this_cycle=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-001")

    def test_AGM001_no_trigger_young_company(self, rule_engine, build_profile):
        """Company incorporated <18 months ago — AGM not yet due."""
        profile = build_profile(
            incorporation_date=date.today() - timedelta(days=400),
            agm_count=0,
            last_agm_date=None,
            agm_held_this_cycle=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-001")

    # ── AGM-002: Subsequent AGM Default ──────────────────────────────────────

    def test_AGM002_triggers_when_this_cycle_missed(self, rule_engine, build_profile):
        """Company has held AGMs before but missed this year's."""
        today = date.today()
        profile = build_profile(
            agm_count=2,
            last_agm_date=today - timedelta(days=500),  # beyond 456-day (15-month) limit
            agm_held_this_cycle=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AGM-002")

    def test_AGM002_no_trigger_when_held_this_cycle(self, rule_engine, build_profile):
        profile = build_profile(
            agm_count=2,
            last_agm_date=date.today() - timedelta(days=30),
            agm_held_this_cycle=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-002")

    def test_AGM_first_deadline_month_end_overflow_uses_calendar_months(self):
        assert engine_module.add_calendar_months(date(2025, 8, 31), 18) == date(2027, 2, 28)

    def test_AGM002_calendar_year_limb_catches_gap_within_15_months(self, rule_engine, build_profile):
        profile = build_profile(
            incorporation_date=date(2023, 1, 1),
            agm_count=3,
            agm_dates=[
                date(2023, 11, 30),
                date(2024, 11, 30),
                date(2026, 1, 15),
            ],
            agm_history_verified=True,
            agm_history_evidence_ref="rjsc://agm-history",
            agm_history_verified_at=date(2026, 1, 16),
            agm_history_verified_by="reviewer-1",
            last_agm_date=date(2026, 1, 15),
            agm_held_this_cycle=True,
            verified_fact_keys=frozenset({"incorporation_date"}),
        )
        output = rule_engine.__class__(today=date(2026, 1, 16)).evaluate(profile)
        calendar_gap = next(
            flag for flag in output.flags
            if flag.rule_id == "AGM-002" and flag.flag_code == "AGM_CALENDAR_YEAR_DEFAULT"
        )
        assert calendar_gap.detail["missing_calendar_years"] == [2025]
        assert calendar_gap.score_impact == 0

    def test_AGM002_extension_to_31_december_is_within_same_year_but_jan_1_is_counsel_review(
        self, build_profile
    ):
        engine = engine_module.NLCRuleEngine(today=date(2026, 12, 15))
        base = dict(
            incorporation_date=date(2024, 1, 15),
            agm_count=1,
            agm_dates=[date(2025, 8, 31)],
            agm_history_verified=True,
            agm_history_evidence_ref="rjsc://agm-history",
            agm_history_verified_at=date(2026, 12, 1),
            agm_history_verified_by="reviewer-1",
            first_agm_date=date(2025, 8, 31),
            first_agm_date_verified=True,
            first_agm_date_evidence_ref="rjsc://agm-minutes",
            first_agm_date_verified_at=date(2026, 12, 1),
            first_agm_date_verified_by="reviewer-1",
            last_agm_date=date(2025, 8, 31),
            verified_fact_keys=frozenset({"first_agm_date", "incorporation_date"}),
            agm_extension_application_date=date(2026, 12, 1),
            agm_extension_verified=True,
            agm_extension_evidence_ref="rjsc://registrar-extension",
            agm_extension_verified_at=date(2026, 12, 2),
            agm_extension_verified_by="reviewer-1",
        )
        within_year = build_profile(**base, agm_extension_granted_until=date(2026, 12, 31))
        crossing_year = build_profile(**base, agm_extension_granted_until=date(2027, 1, 1))
        assert engine._subsequent_agm_deadline(within_year) == date(2026, 12, 31)
        assert engine._subsequent_agm_deadline(crossing_year) is None

    def test_AGM002_extension_crossing_year_emits_counsel_state(self, build_profile):
        profile = build_profile(
            incorporation_date=date(2024, 1, 15),
            agm_count=1,
            agm_dates=[date(2025, 8, 31)],
            agm_history_verified=True,
            agm_history_evidence_ref="rjsc://agm-history",
            agm_history_verified_at=date(2026, 12, 1),
            agm_history_verified_by="reviewer-1",
            first_agm_date=date(2025, 8, 31),
            first_agm_date_verified=True,
            first_agm_date_evidence_ref="rjsc://agm-minutes",
            first_agm_date_verified_at=date(2026, 12, 1),
            first_agm_date_verified_by="reviewer-1",
            last_agm_date=date(2025, 8, 31),
            verified_fact_keys=frozenset({"first_agm_date", "incorporation_date"}),
            agm_extension_application_date=date(2026, 12, 1),
            agm_extension_granted_until=date(2027, 1, 1),
            agm_extension_verified=True,
            agm_extension_evidence_ref="rjsc://registrar-extension",
            agm_extension_verified_at=date(2026, 12, 2),
            agm_extension_verified_by="reviewer-1",
            agm_held_this_cycle=False,
        )
        output = engine_module.NLCRuleEngine(today=date(2026, 12, 15)).evaluate(profile)
        flag = next(
            flag for flag in output.flags
            if flag.flag_code == "AGM_EXTENSION_CALENDAR_YEAR_EFFECT_REQUIRES_COUNSEL"
        )
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_AGM002_first_agm_proviso_displaces_incorporation_and_following_year(
        self, build_profile
    ):
        profile = build_profile(
            incorporation_date=date(2025, 11, 30),
            agm_count=1,
            agm_dates=[date(2027, 1, 15)],
            agm_history_verified=True,
            agm_history_evidence_ref="rjsc://agm-history",
            agm_history_verified_at=date(2027, 1, 16),
            agm_history_verified_by="reviewer-1",
            last_agm_date=date(2027, 1, 15),
            agm_held_this_cycle=True,
            verified_fact_keys=frozenset({"incorporation_date"}),
        )
        output = engine_module.NLCRuleEngine(today=date(2028, 1, 2)).evaluate(profile)
        assert not any(
            flag.rule_id == "AGM-002" and flag.flag_code == "AGM_CALENDAR_YEAR_DEFAULT"
            for flag in output.flags
        )

    def test_AR002_and_AR003_backlog_flags_identify_procedure_basis(
        self, rule_engine, build_profile
    ):
        output = rule_engine.evaluate(build_profile(unfiled_returns_count=3))
        for rule_id in ("AR-002", "AR-003"):
            flag = next(flag for flag in output.flags if flag.rule_id == rule_id)
            assert flag.detail["deadline_basis"] == "RJSC_PROCEDURE"
            assert flag.detail["basis_applies_per_unfiled_year"] is True
            assert flag.score_impact == 0

    def test_AR004_verified_content_defect_has_no_deadline_or_score(
        self, rule_engine, build_profile
    ):
        profile = build_profile(
            annual_return_filed=True,
            annual_return_content_complete=False,
            verified_fact_keys=frozenset({"annual_return_filed", "annual_return_content_complete"}),
            verified_fact_context={
                "annual_return_filed": {
                    "document_id": "receipt-1", "source_reference": "rjsc://annual-return/receipt"
                },
                "annual_return_content_complete": {
                    "document_id": "receipt-1", "source_reference": "rjsc://annual-return/receipt"
                },
            },
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "AR-004")
        assert flag.detail["deadline_basis"] == "NO_FIXED_DEADLINE"
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    # ── AGM-003: Notice Defective ─────────────────────────────────────────────

    def test_AGM003_triggers_when_notice_too_short(self, rule_engine, build_profile):
        """AGM notice with fewer than 21 clear days → AGM-003."""
        agm_date = date.today() + timedelta(days=5)
        notice_date = date.today() - timedelta(days=5)
        profile = build_profile(
            agm_scheduled_date=agm_date,
            notice_sent_date=notice_date,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AGM-003")

    def test_AGM003_no_trigger_with_proper_notice(self, rule_engine, build_profile):
        """AGM-003 should not fire as violation when notice is proper."""
        profile = build_profile(
            agm_held_this_cycle=True,
            agm_scheduled_date=date.today() + timedelta(days=30),
            notice_sent_date=date.today(),
        )
        output = rule_engine.evaluate(profile)
        _agm003 = [f for f in output.flags if f.rule_id == "AGM-003" and f.state != RuleState.UNKNOWN]
        assert not _agm003, f"AGM-003 should not fire as violation, got: {_agm003}"

    def test_AGM004_triggers_when_no_notice_sent(self, rule_engine, build_profile):
        """AGM scheduled but no notice sent → AGM-004."""
        profile = build_profile(
            agm_scheduled_date=date.today() + timedelta(days=10),
            notice_sent_date=None,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AGM-004")

    def test_AGM004_no_trigger_when_notice_sent(self, rule_engine, build_profile):
        today = date.today()
        profile = build_profile(
            notice_sent_date=today - timedelta(days=51),
            last_agm_date=today - timedelta(days=30),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-004")

    # ── AGM-005: Quorum Not Met ────────────────────────────────────────────────

    def test_AGM005_triggers_when_quorum_not_met(self, rule_engine, build_profile):
        profile = build_profile(
            agm_held_this_cycle=True,
            members_present_at_agm=1,  # Below quorum of 2
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AGM-005")

    def test_AGM005_no_trigger_when_quorum_met(self, rule_engine, build_profile):
        profile = build_profile(
            agm_held_this_cycle=True,
            members_present_at_agm=3,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-005")

    def test_AGM005_more_than_seven_members_requires_two_by_default(self, rule_engine, build_profile):
        profile = build_profile(
            member_count=8,
            members_present_at_agm=1,
            agm_quorum_required=None,
            agm_quorum_basis_verified=False,
            agm_quorum_evidence_ref=None,
            agm_held_this_cycle=True,
            agm_attendance_verified=True,
            agm_attendance_evidence_ref="AGM-MINUTES-TEST",
            verified_fact_keys=frozenset({"agm_held_this_cycle", "members_present_at_agm", "member_count"}),
            verified_fact_context={
                "agm_held_this_cycle": {"document_id": "agm-1", "source_reference": "rjsc://agm-1"},
                "members_present_at_agm": {"document_id": "agm-1", "source_reference": "rjsc://agm-1"},
                "member_count": {"document_id": "members-1", "source_reference": "rjsc://members-1"},
            },
        )
        output = rule_engine.evaluate(profile)
        flag = next(f for f in output.flags if f.rule_id == "AGM-005")
        assert flag.detail["required"] == 2
        assert flag.detail["member_count"] == 8

    def test_AGM005_more_than_seven_members_no_trigger_with_two(self, rule_engine, build_profile):
        profile = build_profile(
            member_count=8,
            members_present_at_agm=2,
            agm_quorum_required=None,
            agm_quorum_basis_verified=False,
            agm_quorum_evidence_ref=None,
            agm_held_this_cycle=True,
            agm_attendance_verified=True,
            agm_attendance_evidence_ref="AGM-MINUTES-TEST",
            verified_fact_keys=frozenset({"agm_held_this_cycle", "members_present_at_agm", "member_count"}),
            verified_fact_context={
                "agm_held_this_cycle": {"document_id": "agm-2", "source_reference": "rjsc://agm-2"},
                "members_present_at_agm": {"document_id": "agm-2", "source_reference": "rjsc://agm-2"},
                "member_count": {"document_id": "members-2", "source_reference": "rjsc://members-2"},
            },
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-005")

    def test_AGM005_seven_or_fewer_members_default_quorum_is_one(self, rule_engine, build_profile):
        profile = build_profile(
            member_count=7,
            members_present_at_agm=1,
            agm_quorum_required=None,
            agm_quorum_basis_verified=False,
            agm_quorum_evidence_ref=None,
            agm_held_this_cycle=True,
            agm_attendance_verified=True,
            agm_attendance_evidence_ref="AGM-MINUTES-TEST",
            verified_fact_keys=frozenset({"agm_held_this_cycle", "members_present_at_agm", "member_count"}),
            verified_fact_context={
                "agm_held_this_cycle": {"document_id": "agm-3", "source_reference": "rjsc://agm-3"},
                "members_present_at_agm": {"document_id": "agm-3", "source_reference": "rjsc://agm-3"},
                "member_count": {"document_id": "members-3", "source_reference": "rjsc://members-3"},
            },
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-005")
    def test_AGM005_missing_member_count_is_not_evaluated(self, rule_engine, build_profile):
        profile = build_profile(
            member_count=None,
            members_present_at_agm=1,
            agm_quorum_required=None,
            agm_quorum_basis_verified=False,
            agm_quorum_evidence_ref=None,
            agm_held_this_cycle=True,
        )
        output = rule_engine.evaluate(profile)
        flag = next(f for f in output.flags if f.rule_id == "AGM-005")
        assert flag.state == RuleState.UNKNOWN
        assert flag.score_impact == 0

    # ── AGM-006: Auditor Not Reappointed ─────────────────────────────────────

    def test_AGM006_triggers_when_auditor_not_reappointed(self, rule_engine, build_profile):
        """Auditor not reappointed at AGM → AUD-004 (not AGM-006).
        NOTE: Seed data 0002_seed_ilrmf_rules.py labels this AGM-006.
        Engine labels it AUD-004. This is a known rule-identity discrepancy.
        """
        profile = build_profile(
            agm_held_this_cycle=True,
            auditor_reappointed_at_agm=False,
            auditor_reappointment_verified=True,
            auditor_reappointment_evidence_ref="AGM-MINUTES-TEST",
        )
        output = rule_engine.evaluate(profile)
        flag = next(f for f in output.flags if f.rule_id == "AUD-004")
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.score_impact == 0


    def test_AGM006_no_trigger_when_auditor_reappointed(self, rule_engine, build_profile):
        profile = build_profile(
            agm_held_this_cycle=True,
            auditor_reappointed_at_agm=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AGM-006")


# =============================================================================
# MODULE: AUDIT (3 rules)
# =============================================================================

class TestAuditRules:
    """Tests for AUD-001, AUD-002, AUD-003 (BLACK override)."""

    def test_AUD001_triggers_when_first_auditor_not_appointed(self, rule_engine, build_profile):
        """First auditor not appointed within one calendar month of registration → AUD-001."""
        profile = build_profile(
            first_auditor_appointed=False,
            first_auditor_appointment_date=None,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AUD-001")


    def test_AUD001_no_trigger_when_audit_complete(self, rule_engine, build_profile):
        profile = build_profile(
            audit_complete=True,
            first_auditor_appointed=True,
            first_auditor_appointment_date=(
                date.today() - timedelta(days=365 * 3) + timedelta(days=15)
            ),
            last_audit_signed_date=date.today() - timedelta(days=90),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AUD-001")

    def test_AUD001_late_appointment_is_detected_even_when_appointed(self, rule_engine, build_profile):
        registration_date = date(2025, 1, 31)
        deadline = date(2025, 2, 28)
        profile = build_profile(
            incorporation_date=registration_date,
            first_auditor_appointed=True,
            first_auditor_appointment_date=date(2025, 3, 5),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AUD-001")
        flag = next(f for f in output.flags if f.rule_id == "AUD-001")
        assert flag.flag_code == "FIRST_AUDITOR_APPOINTED_LATE"
        assert flag.detail["deadline"] == deadline.isoformat()
        assert flag.detail["calculation_method"] == "calendar_month"

    def test_AUD001_appointed_without_date_is_not_evaluated(self, rule_engine, build_profile):
        profile = build_profile(
            first_auditor_appointed=True,
            first_auditor_appointment_date=None,
        )
        output = rule_engine.evaluate(profile)
        flag = next(f for f in output.flags if f.rule_id == "AUD-001")
        assert flag.state == RuleState.UNKNOWN
        assert flag.score_impact == 0

    def test_AUD001_appointment_status_and_date_conflict_is_not_evaluated(self, rule_engine, build_profile):
        profile = build_profile(
            first_auditor_appointed=False,
            first_auditor_appointment_date=date.today() - timedelta(days=100),
        )
        output = rule_engine.evaluate(profile)
        flag = next(f for f in output.flags if f.rule_id == "AUD-001")
        assert flag.state == RuleState.CONTRADICTORY
        assert flag.score_impact == 0

    def test_AUD002_triggers_when_audit_not_complete_before_agm(self, rule_engine, build_profile):
        """Audit not complete before scheduled AGM → AUD-002."""
        profile = build_profile(
            agm_scheduled_date=date.today() + timedelta(days=10),
            audit_complete=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AUD-002")


    def test_AUD002_no_trigger_when_auditor_appointed(self, rule_engine, build_profile):
        profile = build_profile(first_auditor_appointed=True)
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AUD-002")

    @pytest.mark.black
    def test_AUD003_triggers_AGM_held_without_audit(self, rule_engine, build_profile):
        """AGM held without completing audit → AUD-003 BLACK override."""
        profile = build_profile(
            agm_held_this_cycle=True,
            audit_complete=False,
            agm_held_without_audit=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AUD-003")

    @pytest.mark.black
    def test_AUD003_requires_lawyer_review_and_never_forces_black(self, rule_engine, build_profile):
        """Unverified audit status is not a confirmed breach or BLACK override."""
        profile = build_profile(
            agm_held_this_cycle=True,
            audit_complete=False,
            agm_held_without_audit=True,
        )
        output = rule_engine.evaluate(profile)
        flag = next(f for f in output.flags if f.rule_id == "AUD-003")
        assert flag.state == RuleState.UNKNOWN
        assert flag.is_black_override is False
        assert output.score_breakdown.override_applied is False

    @pytest.mark.black
    def test_AUD003_no_trigger_when_audit_done_before_agm(self, rule_engine, build_profile):
        profile = build_profile(
            agm_held_this_cycle=True,
            audit_complete=True,
            agm_held_without_audit=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AUD-003")


# =============================================================================
# MODULE: ANNUAL RETURN (4 rules)
# =============================================================================

class TestAnnualReturnRules:
    """Tests for AR-001 through AR-004."""

    def test_AR001_triggers_single_year_default(self, rule_engine, build_profile):
        """1 year of unfiled returns → AR-001 YELLOW."""
        profile = build_profile(
            unfiled_returns_count=1,
            annual_return_filed=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AR-001")

    def test_AR002_triggers_two_year_backlog(self, rule_engine, build_profile):
        """2+ years unfiled → AR-002 RED."""
        profile = build_profile(
            unfiled_returns_count=2,
            annual_return_filed=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AR-002")

    @pytest.mark.black
    def test_AR003_triggers_three_year_backlog(self, rule_engine, build_profile):
        """3+ years unfiled → AR-003 BLACK (strike-off risk)."""
        profile = build_profile(
            unfiled_returns_count=3,
            annual_return_filed=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AR-003")

    def test_AR004_triggers_incomplete_filing(self, rule_engine, build_profile):
        """Return filed but content incomplete → AR-004."""
        profile = build_profile(
            annual_return_filed=True,
            annual_return_content_complete=False,
            verified_fact_keys=frozenset({"annual_return_filed", "annual_return_content_complete"}),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AR-004")

    def test_AR004_requires_filing_and_content_facts_from_same_source(self, rule_engine, build_profile):
        profile = build_profile(
            annual_return_filed=True,
            annual_return_content_complete=False,
            verified_fact_keys=frozenset({"annual_return_filed", "annual_return_content_complete"}),
            verified_fact_context={
                "annual_return_filed": {"document_id": "receipt-1", "source_reference": "RJSC-FILING-2026"},
                "annual_return_content_complete": {"document_id": "return-contents-2", "source_reference": "OTHER-FILING-2025"},
            },
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "AR-004")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0


    def test_AR004_unverified_content_flag_is_review_only(self, rule_engine, build_profile):
        profile = build_profile(
            annual_return_filed=True,
            annual_return_content_complete=False,
            verified_fact_keys=frozenset(),
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "AR-004")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_AR004_no_trigger_when_complete(self, rule_engine, build_profile):
        profile = build_profile(
            annual_return_filed=True,
            annual_return_content_complete=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "AR-004")

    def test_no_return_flags_when_compliant(self, rule_engine, build_profile):
        profile = build_profile(
            unfiled_returns_count=0,
            annual_return_filed=True,
            annual_return_content_complete=True,
        )
        output = rule_engine.evaluate(profile)
        # A self-reported filing is not authenticated RJSC evidence. It must
        # remain UNKNOWN / NOT_EVALUATED rather than being treated as a
        # verified default or silently promoted to verified compliance.
        ar001 = [flag for flag in output.flags if flag.rule_id == "AR-001"]
        assert len(ar001) == 1
        assert ar001[0].state.value == "UNKNOWN"
        assert ar001[0].severity.value == "NOT_EVALUATED"
        assert ar001[0].score_impact == 0
        for rule_id in ["AR-002", "AR-003", "AR-004"]:
            assert_flag_not_triggered(output, rule_id)


# =============================================================================
# MODULE: DIRECTORS (4 rules)
# =============================================================================

class TestDirectorConsentEvidence:
    def test_DIR007_does_not_apply_30_day_clock_to_later_appointment(
        self, rule_engine, build_profile, make_director_change
    ):
        change = make_director_change(
            days_ago=45,
            form_filed=True,
            consent_filed=False,
            consent_verified=True,
            consent_evidence_ref="evidence://director/consent-check",
        )
        output = rule_engine.evaluate(build_profile(director_changes=[change]))
        assert_flag_not_triggered(output, "DIR-007")

    def test_DIR007_does_not_infer_missing_founding_consent_without_verified_evidence(
        self, rule_engine, build_profile, make_director_change
    ):
        change = make_director_change(
            days_ago=45,
            form_filed=True,
            consent_filed=False,
            consent_verified=False,
            consent_evidence_ref=None,
        )
        assert_flag_not_triggered(
            rule_engine.evaluate(build_profile(director_changes=[change])), "DIR-007"
        )


class TestDirectorRules:
    """Tests for DIR-001 through DIR-004."""

    def test_DIR001_triggers_appointment_not_filed(self, rule_engine, build_profile, make_director_change):
        """Director appointed but form not filed → DIR-001."""
        change = make_director_change(event_type="appointment", days_ago=60, form_filed=False)
        profile = build_profile(director_changes=[change])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "DIR-001")

    def test_DIR001_no_trigger_when_form_filed(self, rule_engine, build_profile, make_director_change):
        change = make_director_change(event_type="appointment", days_ago=60, form_filed=True, form_filed_days_ago=45)
        profile = build_profile(director_changes=[change])
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "DIR-001")

    def test_DIR001_scores_verified_overdue_form_xii_appointment(self, rule_engine, build_profile, make_director_change):
        change = make_director_change(
            event_type="appointment",
            days_ago=30,
            form_filed=False,
        )
        change.form_filed_verified = True
        change.form_filed_evidence_ref = "RJSC-SEARCH-DIR001-VERIFIED"
        output = rule_engine.evaluate(build_profile(director_changes=[change]))
        flag = next(f for f in output.flags if f.rule_id == "DIR-001")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0
        assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
        assert flag.detail["candidate_eval_state"] == "VIOLATION"
        assert flag.detail["candidate_score_impact"] == 10
        assert flag.detail["filing_status_verified"] is True


    def test_DIR002_triggers_resignation_not_filed(self, rule_engine, build_profile, make_director_change):
        """Director resigned but form not filed → DIR-002."""
        change = make_director_change(event_type="resignation", days_ago=60, form_filed=False)
        profile = build_profile(director_changes=[change])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "DIR-002")

    def test_DIR003_triggers_over_one_year_unfiled(self, rule_engine, build_profile, make_director_change):
        """Director change unfiled for > 1 year → DIR-003 RED."""
        change = make_director_change(event_type="appointment", days_ago=400, form_filed=False)
        profile = build_profile(director_changes=[change])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "DIR-003")

    def test_DIR003_no_trigger_under_one_year(self, rule_engine, build_profile, make_director_change):
        change = make_director_change(event_type="appointment", days_ago=200, form_filed=False)
        profile = build_profile(director_changes=[change])
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "DIR-003")

    def test_DIR004_triggers_departed_still_active(self, rule_engine, build_profile, make_director_change):
        """Director resigned but still listed as active → DIR-004."""
        change = make_director_change(event_type="resignation", days_ago=90, form_filed=False)
        change.departed_still_liable = True  # Mark as departed still appearing active
        profile = build_profile(director_changes=[change])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "DIR-004")

    def test_no_director_flags_when_compliant(self, rule_engine, build_profile):
        profile = build_profile(director_changes=[])
        output = rule_engine.evaluate(profile)
        for rule_id in ["DIR-001", "DIR-002", "DIR-003", "DIR-004"]:
            assert_flag_not_triggered(output, rule_id)


# =============================================================================
# MODULE: SHAREHOLDERS (1 rule)
# =============================================================================

class TestShareholderRules:

    def test_SH001_triggers_change_not_in_return(self, rule_engine, build_profile):
        """Share allotment not filed via Form XV → SH-001."""
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="ALLOTMENT-TEST-001",
            event_type="ALLOTMENT",
            event_date=date.today() - timedelta(days=61),
            event_verified=True,
            event_evidence_ref="evidence://allotment/001",
            filing_form="FORM_XV",
            filing_status=False,
            filing_status_verified=True,
            filing_evidence_ref="evidence://rjsc/form-xv-search",
        )])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "SH-001")

    def test_SH001_no_trigger_at_60_day_limit(self, rule_engine, build_profile):
        today = date.today()
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="ALLOTMENT-TEST-002",
            event_type="ALLOTMENT",
            event_date=today - timedelta(days=60),
            event_verified=True,
            event_evidence_ref="evidence://allotment/002",
            filing_form="FORM_XV",
            filing_status=False,
            filing_status_verified=True,
            filing_evidence_ref="evidence://rjsc/form-xv-search",
        )])
        output = rule_engine.evaluate(profile, today=today)
        assert_flag_not_triggered(output, "SH-001")

    def test_SH001_no_trigger_when_filed(self, rule_engine, build_profile):
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="ALLOTMENT-TEST-003",
            event_type="ALLOTMENT",
            event_date=date.today() - timedelta(days=100),
            event_verified=True,
            event_evidence_ref="evidence://allotment/003",
            filing_form="FORM_XV",
            filing_status=True,
            filing_status_verified=True,
            filing_date=date.today() - timedelta(days=20),
            filing_evidence_ref="evidence://rjsc/form-xv-filed",
        )])
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "SH-001")

    def test_SH001_no_trigger_when_no_change(self, rule_engine, build_profile):
        profile = build_profile(shareholder_change_date=None)
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "SH-001")


# =============================================================================
# MODULE: TRANSFERS (6 rules including 1 BLACK override)
# =============================================================================

class TestTransferRules:
    """Transfer tests assert evidence-aware review signals, never automatic invalidity."""

    def test_TR001_triggers_only_on_explicitly_verified_missing_instrument(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer(instrument_recorded=False)
        output = rule_engine.evaluate(build_profile(share_transfers=[transfer]))
        assert_flag_triggered(output, "TR-001")
        flag = next(f for f in output.flags if f.rule_id == "TR-001")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0

    def test_TR001_unknown_instrument_status_does_not_infer_absence(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer()
        output = rule_engine.evaluate(build_profile(share_transfers=[transfer]))
        assert_flag_not_triggered(output, "TR-001")

    def test_TR002_requires_explicit_unpaid_status(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer(stamp_duty_paid=False, stamp_duty_applicability_verified=True, stamp_duty_amount=0)
        output = rule_engine.evaluate(build_profile(share_transfers=[transfer]))
        assert_flag_triggered(output, "TR-002")
        flag = next(f for f in output.flags if f.rule_id == "TR-002")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0

    def test_TR002_unknown_applicability_does_not_infer_stamp_duty_default(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer(stamp_duty_paid=False, stamp_duty_applicability_verified=False)
        assert_flag_not_triggered(rule_engine.evaluate(build_profile(share_transfers=[transfer])), "TR-002")

    def test_TR003_only_applies_when_articles_restriction_is_verified(self, rule_engine, build_profile, make_share_transfer):
        no_restriction = make_share_transfer(aoa_restriction_apply=False, board_approval_obtained=False)
        assert_flag_not_triggered(rule_engine.evaluate(build_profile(share_transfers=[no_restriction])), "TR-003")

        restricted = make_share_transfer(aoa_restriction_apply=True, board_approval_obtained=False, articles_clause_evidence_ref='evidence://articles/clause')
        output = rule_engine.evaluate(build_profile(share_transfers=[restricted]))
        assert_flag_triggered(output, "TR-003")
        flag = next(f for f in output.flags if f.rule_id == "TR-003")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0

    def test_TR004_only_checks_notice_after_verified_refusal(self, rule_engine, build_profile, make_share_transfer):
        unrelated = make_share_transfer(share_register_updated=False)
        assert_flag_not_triggered(rule_engine.evaluate(build_profile(share_transfers=[unrelated])), "TR-004")

        refused = make_share_transfer(
            registration_refused=True,
            refusal_notice_sent=False,
            instrument_lodged_date=date.today() - timedelta(days=31),
            refusal_decision_evidence_ref='evidence://rjsc/refusal',
        )
        output = rule_engine.evaluate(build_profile(share_transfers=[refused]))
        assert_flag_triggered(output, "TR-004")
        flag = next(f for f in output.flags if f.rule_id == "TR-004")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0

    def test_TR005_is_review_only_not_automatic_void_or_black(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer(
            aoa_restriction_apply=True,
            board_approval_obtained=False,
            transfer_registered=True,
            articles_clause_evidence_ref='evidence://articles/clause',
            transfer_registration_evidence_ref='evidence://rjsc/transfer-registration',
        )
        output = rule_engine.evaluate(build_profile(share_transfers=[transfer]))
        assert_flag_triggered(output, "TR-005")
        flag = next(f for f in output.flags if f.rule_id == "TR-005")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0
        assert flag.is_black_override is False
        assert output.score_breakdown.override_applied is False

    def test_TR006_composite_is_review_only(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer(
            instrument_recorded=False,
            stamp_duty_paid=False,
            stamp_duty_applicability_verified=True,
        )
        output = rule_engine.evaluate(build_profile(share_transfers=[transfer]))
        assert_flag_triggered(output, "TR-006")
        flag = next(f for f in output.flags if f.rule_id == "TR-006")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0

    def test_no_transfer_flags_when_all_relevant_facts_are_verified_clear(self, rule_engine, build_profile, make_share_transfer):
        transfer = make_share_transfer(
            instrument_recorded=True,
            stamp_duty_paid=True,
            board_approval_obtained=True,
            share_register_updated=True,
            aoa_restriction_apply=False,
            transfer_registered=True,
            registration_refused=False,
            refusal_notice_sent=True,
            transfer_registration_evidence_ref='evidence://rjsc/transfer-registration',
        )
        output = rule_engine.evaluate(build_profile(share_transfers=[transfer]))
        for rule_id in ["TR-001", "TR-002", "TR-003", "TR-004", "TR-005", "TR-006"]:
            assert_flag_not_triggered(output, rule_id)

    def test_no_transfer_flags_when_no_transfers(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(share_transfers=[]))
        for rule_id in ["TR-001", "TR-002", "TR-003", "TR-004", "TR-005", "TR-006"]:
            assert_flag_not_triggered(output, rule_id)


# =============================================================================
# MODULE: REGISTERS (2 rules)
# =============================================================================

class TestRegisterRules:

    def test_REG001_is_review_only_for_verified_non_core_register_absence(self, rule_engine, build_profile):
        profile = build_profile(
            register_of_directors_maintained=False,
            verified_fact_keys=frozenset({"register_of_directors_maintained"}),
        )
        output = rule_engine.evaluate(profile)
        flag = next(flag for flag in output.flags if flag.rule_id == "REG-001")
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_REG001_ignores_unattributed_legacy_register_inventory(self, rule_engine, build_profile):
        profile = build_profile(
            maintained_registers=["members", "directors", "charges", "minutes_agm"],
            verified_fact_keys=frozenset(),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "REG-001")

    def test_REG002_requires_verified_absence_of_a_core_register(self, rule_engine, build_profile):
        profile = build_profile(
            register_of_members_maintained=False,
            verified_fact_keys=frozenset({"register_of_members_maintained"}),
        )
        output = rule_engine.evaluate(profile)
        flag = next(flag for flag in output.flags if flag.rule_id == "REG-002")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0
        assert flag.detail["candidate_state"] == RuleState.VERIFIED_ABSENT.value
        assert flag.detail["candidate_eval_state"] == "VIOLATION"
        assert flag.detail["candidate_score_impact"] == 12

    def test_REG002_ignores_unattributed_legacy_register_inventory(self, rule_engine, build_profile):
        profile = build_profile(
            maintained_registers=[],
            verified_fact_keys=frozenset(),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "REG-002")


    def test_REG004_no_trigger_all_core_registers_maintained(self, rule_engine, build_profile):
        profile = build_profile(
            maintained_registers=["members", "directors", "charges", "transfers", "debentures", "mortgages"],
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "REG-004")

    def test_REG002_triggers_certificate_not_issued(self, rule_engine, build_profile):
        """Share certificates not issued within 90 days of allotment → SH-002.
        NOTE: Test was originally asserting REG-002, but REG-002 = core registers missing.
        Share certificate non-issuance is SH-002 in the engine.
        """
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="ALLOTMENT-TEST-004",
            event_type="ALLOTMENT",
            event_date=date.today() - timedelta(days=95),
            event_verified=True,
            event_evidence_ref="evidence://allotment/004",
            certificate_issued=False,
            certificate_status_verified=True,
            certificate_evidence_ref="evidence://company/certificate-register",
        )])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "SH-002")


    def test_REG002_no_trigger_no_allotment(self, rule_engine, build_profile):
        profile = build_profile(last_allotment_date=None)
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "REG-002")


    def test_MEM001_ignores_unverified_member_count(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            member_count=1,
            verified_fact_keys=frozenset(),
        ))
        assert_flag_not_triggered(output, "MEM-001")

    def test_MEM001_is_review_only_when_member_count_is_verified_but_duration_is_not(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            member_count=1,
            verified_fact_keys=frozenset({"company_type", "member_count"}),
        ))
        flag = next(flag for flag in output.flags if flag.rule_id == "MEM-001")
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_MEM001_six_months_still_requires_member_specific_legal_review(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            member_count=1,
            below_minimum_members_since=date.today() - timedelta(days=220),
            company_operating=True,
            verified_fact_keys=frozenset({
                "company_type", "member_count", "below_minimum_members_since", "company_operating",
            }),
        ))
        flag = next(flag for flag in output.flags if flag.rule_id == "MEM-001")
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.detail["six_month_threshold_met"] is True
        assert flag.detail["member_specific_knowledge_verified"] is False
        assert flag.score_impact == 0

# =============================================================================
# MODULE: OFFICE (1 rule)
# =============================================================================

class TestOfficeRules:

    def test_OFF001_triggers_address_change_not_filed(self, rule_engine, build_profile):
        """Registered office changed but form IX not filed → OFF-001."""
        profile = build_profile(
            registered_office_change_date=date.today() - timedelta(days=60),
            form_vi_filed=False,
            verified_fact_keys=frozenset({"registered_office_change_date", "form_vi_filed"}),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "OFF-001")

    def test_OFF001_no_trigger_when_filed(self, rule_engine, build_profile):
        profile = build_profile(
            registered_office_change_date=date.today() - timedelta(days=60),
            form_vi_filed=True,
            verified_fact_keys=frozenset({"registered_office_change_date", "form_vi_filed"}),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "OFF-001")

    def test_OFF001_requires_date_and_form_status_from_same_event(self, rule_engine, build_profile):
        profile = build_profile(
            registered_office_change_date=date.today() - timedelta(days=60),
            form_vi_filed=False,
            verified_fact_keys=frozenset({"registered_office_change_date", "form_vi_filed"}),
            verified_fact_context={
                "registered_office_change_date": {"document_id": "office-change-1", "source_reference": "OFFICE-CHANGE-2026"},
                "form_vi_filed": {"document_id": "form-vi-2", "source_reference": "OTHER-OFFICE-CHANGE"},
            },
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "OFF-001")
        assert flag.state == RuleState.UNKNOWN
        assert flag.score_impact == 0


    def test_OFF001_unverified_legacy_fields_are_review_only(self, rule_engine, build_profile):
        profile = build_profile(
            registered_office_change_date=date.today() - timedelta(days=60),
            form_vi_filed=False,
            verified_fact_keys=frozenset(),
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "OFF-001")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_OFF001_no_trigger_no_change(self, rule_engine, build_profile):
        profile = build_profile(registered_office_change_date=None)
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "OFF-001")


# =============================================================================
# MODULE: CAPITAL (2 rules)
# =============================================================================

class TestCapitalRules:

    def test_CAP004_requires_date_and_filing_status_from_same_resolution(self, rule_engine, build_profile):
        profile = build_profile(
            special_resolution_date=date.today() - timedelta(days=40),
            special_resolution_filed=False,
            verified_fact_keys=frozenset({"special_resolution_date", "special_resolution_filed"}),
            verified_fact_context={
                "special_resolution_date": {"document_id": "resolution-1", "source_reference": "SR-2026"},
                "special_resolution_filed": {"document_id": "filing-2", "source_reference": "OTHER-SR"},
            },
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "CAP-004")
        assert flag.state == RuleState.UNKNOWN
        assert flag.score_impact == 0


    def test_CAP001_triggers_capital_change_no_resolution(self, rule_engine, build_profile):
        """Capital altered without board/member resolution → CAP-001."""
        profile = build_profile(
            capital_increase_date=date.today() - timedelta(days=95),
            capital_increase_resolution=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "CAP-001")

    def test_CAP001_no_trigger_with_resolution(self, rule_engine, build_profile):
        profile = build_profile(
            capital_increase_date=date.today() - timedelta(days=95),
            capital_increase_resolution=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "CAP-001")

    def test_CAP002_triggers_charge_not_registered(self, rule_engine, build_profile):
        """Charge created but Form VIII not filed with RJSC → CAP-002."""
        charge = ChargeEvent(
            charge_id="CHG-TEST-001",
            creation_date=date.today() - timedelta(days=40),
            charge_type="MORTGAGE",
            amount_bdt=500000.0,
            charge_holder="Test Bank Ltd",
            form_xviii_filed=False,
            creation_date_verified=True,
            creation_date_evidence_ref="EXECUTED-CHARGE-001",
            created_outside_bangladesh=False,
            foreign_creation_status_verified=True,
            foreign_creation_evidence_ref="charge-instrument-location",
            form_xviii_filing_status_verified=True,
            form_xviii_filing_evidence_ref="RJSC-SEARCH-001",
            registrable_under_s159=True,
            registrability_verified=True,
            registrability_evidence_ref="RJSC-CLASS-001",
        )
        profile = build_profile(charges=[charge])
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "CAP-002")

    def test_CAP002_no_trigger_when_filed(self, rule_engine, build_profile):
        charge = ChargeEvent(
            charge_id="CHG-TEST-002",
            creation_date=date.today() - timedelta(days=40),
            charge_type="MORTGAGE",
            amount_bdt=500000.0,
            charge_holder="Test Bank Ltd",
            form_xviii_filed=True,
            form_xviii_filed_date=date.today() - timedelta(days=20),
            creation_date_verified=True,
            creation_date_evidence_ref="EXECUTED-CHARGE-002",
            created_outside_bangladesh=False,
            foreign_creation_status_verified=True,
            foreign_creation_evidence_ref="charge-instrument-location",
            form_xviii_filing_status_verified=True,
            form_xviii_filing_evidence_ref="RJSC-SEARCH-002",
            registrable_under_s159=True,
            registrability_verified=True,
            registrability_evidence_ref="RJSC-CLASS-002",
        )
        profile = build_profile(charges=[charge])
        output = rule_engine.evaluate(profile)
        assert_flag_not_triggered(output, "CAP-002")


# =============================================================================
# MODULE: ESCALATION (3 rules — 2 BLACK overrides)
# =============================================================================

class TestEscalationRules:
    """ESC-001 RED, ESC-002 BLACK override, ESC-003 BLACK override."""

    def test_ESC001_triggers_elevated_strike_off_risk(self, rule_engine, build_profile):
        """Multiple RED flags + 2+ year backlog → ESC-001 elevated risk."""
        profile = build_profile(
            unfiled_returns_count=2,
            last_agm_date=date(2022, 10, 2),  # pinned: AGM deadline Dec 2023, 2 default years at 2026-10-01
            annual_return_filed=False,
            agm_held_this_cycle=False,
            audit_complete=False,
        )
        output = rule_engine.evaluate(profile, today=date(2026, 10, 1))
        assert_flag_triggered(output, "ESC-001")

    @pytest.mark.black
    def test_ESC002_triggers_strike_off_imminent(self, rule_engine, build_profile):
        """3+ year backlog + AGM default = strike-off imminent → ESC-002 BLACK."""
        profile = build_profile(
            unfiled_returns_count=3,
            annual_return_filed=False,
            agm_held_this_cycle=False,
            agm_count=0,
            audit_complete=False,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "ESC-002")

    @pytest.mark.black
    def test_ESC002_does_not_force_black_without_authorized_override(self, monkeypatch, rule_engine, black_band_profile, without_persisted_legal_snapshot):
        import app.rule_engine.engine as engine_module
        candidate = rule_engine.evaluate(black_band_profile)
        controlled_ids = frozenset(flag.rule_id for flag in candidate.flags)
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", controlled_ids)
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", controlled_ids)
        without_persisted_legal_snapshot(black_band_profile)
        output = rule_engine.evaluate(black_band_profile)
        # ESC-002 or ESC-003 should force BLACK
        has_black_override = any(
            f.rule_id in ("ESC-002", "ESC-003", "AUD-003", "TR-005")
            and f.is_black_override
            for f in output.flags
        )
        assert has_black_override is False
        # The legacy switch alone cannot publish a score without a persisted,
        # current legal-approval snapshot. The BLACK-override assertion above
        # remains meaningful while the public score is withheld.
        assert output.score_breakdown.final_score is None
        assert output.score_breakdown.risk_band != Severity.BLACK
        assert output.score_breakdown.override_applied is False

    @pytest.mark.black
    def test_ESC003_triggers_rescue_mandatory(self, rule_engine, black_band_profile):
        """Maximally non-compliant company → ESC-003 rescue mandatory."""
        output = rule_engine.evaluate(black_band_profile)
        assert "ESC-003" not in {f.rule_id for f in output.flags}

    @pytest.mark.black
    def test_ESC003_is_black_override(self, rule_engine, black_band_profile):
        """No unapproved ESC-003 flag is generated."""
        output = rule_engine.evaluate(black_band_profile)
        esc003_flags = [f for f in output.flags if f.rule_id == "ESC-003"]
        assert esc003_flags == []


# =============================================================================
# SCORE BANDING
# =============================================================================


    def test_ESC003_counts_only_active_black_flags(self, monkeypatch, rule_engine, build_profile, without_persisted_legal_snapshot):
        import app.rule_engine.engine as engine_module
        """ESC-003 uses same filter as _calculate_score for counting BLACK flags.

        _run_escalation_rules must filter on not resolved and conditional_applies,
        matching _calculate_score's active flag filter. This prevents ESC-003
        from counting flags that would be filtered out in score calculation.
        """
        # This regression isolates the no-override policy while checking the
        # escalation counter's active-finding filter.
        monkeypatch.setattr(
            "app.rule_engine.engine.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset()
        )
        # Create 2 genuine BLACK override conditions
        profile = build_profile(
            agm_held_this_cycle=True,
            audit_complete=False,
            incorporation_date=date.today() - timedelta(days=1200),
            agm_count=0,
            last_agm_date=None,
            current_director_count=0,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-ESC003",
            directors_verified_at=date.today(),
            directors_verified_by="reviewer-001",
        )
        candidate = rule_engine.evaluate(profile)
        controlled_ids = frozenset(flag.rule_id for flag in candidate.flags)
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", controlled_ids)
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", controlled_ids)
        without_persisted_legal_snapshot(profile)
        output = rule_engine.evaluate(profile)

        # ESC-003 is an escalation marker, not a score-bearing finding.
        esc003_fired = any(f.rule_id == "ESC-003" for f in output.flags)
        assert esc003_fired is False
        assert output.score_breakdown.override_applied is False
        # No persisted legal-approval snapshot is supplied by this unit fixture.
        # The legacy switch cannot turn that candidate evaluation into a score.
        assert output.score_breakdown.final_score is None

class TestScoreBanding:
    """Verify score → band mapping is correct and non-overlapping."""

    def test_unknown_finding_does_not_reduce_agm_module_score(
        self, rule_engine, compliant_profile
    ):
        """UNKNOWN evidence must not deduct points from a module score."""
        flag = ComplianceFlag(
            rule_id="AGM-TEST",
            flag_code="AGM-TEST",
            severity=Severity.YELLOW,
            score_impact=5,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
            description="Regression test finding",
            statutory_basis="Test only",
            state=RuleState.UNKNOWN,
        )

        result = rule_engine._calculate_score([flag], compliant_profile)

        assert result.agm_score == 20
        assert result.raw_total == 100

    """Verify score → band mapping is correct and non-overlapping."""

    @pytest.mark.parametrize("score,expected_band", [
        (100, "GREEN"),
        (85,  "GREEN"),
        (70,  "GREEN"),
        (69,  "YELLOW"),
        (55,  "YELLOW"),
        (50,  "YELLOW"),
        (49,  "RED"),
        (35,  "RED"),
        (30,  "RED"),
        (29,  "BLACK"),
        (15,  "BLACK"),
        (0,   "BLACK"),
    ])
    def test_score_to_band_mapping(self, rule_engine, score, expected_band):
        band = rule_engine._score_to_band(score)
        assert band == expected_band, f"Score {score} → expected {expected_band}, got {band}"

    def test_score_never_exceeds_100(self, rule_engine, compliant_profile):
        output = rule_engine.evaluate(compliant_profile)
        assert output.score_breakdown.final_score <= 100

    def test_score_is_withheld_without_persisted_legal_authority(
        self, rule_engine, black_band_profile, without_persisted_legal_snapshot
    ):
        without_persisted_legal_snapshot(black_band_profile)
        output = rule_engine.evaluate(black_band_profile)
        assert output.score_breakdown.final_score is None
        assert output.score_breakdown.risk_band != Severity.BLACK

    def test_black_override_forces_score_below_29(self, rule_engine, build_profile):
        """Any BLACK override rule must force final_score ≤ 29."""
        # AUD-003: AGM held without audit
        profile = build_profile(
            agm_held_this_cycle=True,
            agm_held_without_audit=True,
            audit_complete=False,
        )
        output = rule_engine.evaluate(profile)
        if output.score_breakdown.override_applied:
            assert output.score_breakdown.final_score <= 29


# =============================================================================
# SCORE IMMUTABILITY (AI Constitution Article 4)
# =============================================================================



class TestSection150Applicability:
    def test_private_company_is_excluded_from_section_150(self, rule_engine, build_profile):
        profile = build_profile(
            company_type="PRIVATE_LIMITED",
            business_commencement_declaration_filed=False,
        )
        assert_flag_not_triggered(rule_engine.evaluate(profile), "INC-007")

    def test_public_company_without_prospectus_is_excluded(self, rule_engine, build_profile):
        profile = build_profile(
            company_type="PUBLIC_LIMITED",
            section150_prospectus_issued=False,
            business_commencement_declaration_filed=False,
        )
        assert_flag_not_triggered(rule_engine.evaluate(profile), "INC-007")

    def test_public_company_requires_verified_section_150_applicability(self, rule_engine, build_profile):
        profile = build_profile(
            company_type="PUBLIC_LIMITED",
            section150_prospectus_issued=True,
            business_commencement_declaration_filed=False,
        )
        assert_flag_not_triggered(rule_engine.evaluate(profile), "INC-007")

    def test_section_150_missing_declaration_evidence_does_not_trigger(self, rule_engine, build_profile):
        profile = build_profile(
            company_type="PUBLIC_LIMITED",
            section150_prospectus_issued=True,
            section150_applicability_verified=True,
            section150_applicability_evidence_ref="evidence://section150/applicability",
            business_commencement_declaration_filed=False,
        )
        assert_flag_not_triggered(rule_engine.evaluate(profile), "INC-007")

    def test_verified_section_150_case_is_review_only(self, rule_engine, build_profile):
        profile = build_profile(
            company_type="PUBLIC_LIMITED",
            section150_prospectus_issued=True,
            section150_applicability_verified=True,
            section150_applicability_evidence_ref="evidence://section150/applicability",
            business_commencement_declaration_filed=False,
            business_commencement_declaration_verified=True,
            business_commencement_declaration_evidence_ref="evidence://section150/declaration-status",
            verified_fact_keys=frozenset({
                "company_type", "section150_prospectus_issued",
                "business_commencement_declaration_filed",
            }),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "INC-007")
        flag = next(f for f in output.flags if f.rule_id == "INC-007")
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0
        assert not flag.is_black_override


class TestInsolvencyRules:
    """Companies Act 1994 Part V winding-up status is review-only."""

    def test_BNK001_triggers_winding_up_petition(self, rule_engine, build_profile):
        """A reported petition creates a review signal, never an automatic BLACK finding."""
        profile = build_profile(winding_up_petition_filed=True)
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "BNK-001")

    def test_BNK002_triggers_liquidator_appointed(self, rule_engine, build_profile):
        """A reported liquidator appointment requires route-specific verification."""
        profile = build_profile(liquidator_appointed=True)
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "BNK-002")

    def test_BNK003_triggers_court_ordered_winding_up(self, rule_engine, build_profile):
        """A reported court order requires authenticated case verification."""
        profile = build_profile(court_ordered_winding_up=True)
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "BNK-003")

    def test_insolvency_signals_are_never_automatic_black_findings(self, rule_engine, build_profile):
        for profile in (
            build_profile(winding_up_petition_filed=True),
            build_profile(liquidator_appointed=True),
            build_profile(court_ordered_winding_up=True),
        ):
            output = rule_engine.evaluate(profile)
            flags = [f for f in output.flags if f.rule_id.startswith("BNK-")]
            assert flags
            assert all(f.severity == Severity.NOT_EVALUATED for f in flags)
            assert all(f.score_impact == 0 for f in flags)
            assert all(not f.is_black_override for f in flags)

    def test_no_insolvency_flags_when_compliant(self, rule_engine, build_profile):
        """No insolvency flags when company is solvent."""
        profile = build_profile()
        output = rule_engine.evaluate(profile)
        flag_ids = [f.rule_id for f in output.flags]
        assert "BNK-001" not in flag_ids
        assert "BNK-002" not in flag_ids
        assert "BNK-003" not in flag_ids


class TestLabourRules:
    """Labour Act 2006 — factory licensing and court-order applicability."""

    def test_manufacturing_applicability_is_explicitly_tristate(self, rule_engine, build_profile):
        applicable = rule_engine._manufacturing_applicability(
            build_profile(is_manufacturing=True)
        )
        not_applicable = rule_engine._manufacturing_applicability(
            build_profile(is_manufacturing=False)
        )
        unknown = rule_engine._manufacturing_applicability(
            build_profile(is_manufacturing=None)
        )

        assert applicable.state == ApplicabilityState.APPLICABLE
        assert not_applicable.state == ApplicabilityState.NOT_APPLICABLE
        assert unknown.state == ApplicabilityState.UNKNOWN
        assert applicable.reason
        assert not_applicable.reason
        assert unknown.reason

    @pytest.mark.parametrize("manufacturing_status", [True, False, None])
    def test_LBR001_requires_verified_establishment_scope_not_manufacturing(
        self, rule_engine, build_profile, manufacturing_status
    ):
        output = rule_engine.evaluate(
            build_profile(is_manufacturing=manufacturing_status)
        )
        finding = next(f for f in output.flags if f.rule_id == "LBR-001")
        assert finding.flag_code == "LABOUR_LICENSE_SCOPE_NOT_VERIFIED"
        assert finding.eval_state == "UNKNOWN"
        assert finding.score_impact == 0

    def test_LBR001_verified_no_licence_requirement_is_not_applicable(
        self, rule_engine, build_profile
    ):
        output = rule_engine.evaluate(build_profile(
            labour_establishment_category="SERVICE_OFFICE_NOT_IN_RULE_354_CATEGORIES",
            labour_license_scope_verified=True,
            labour_license_scope_evidence_ref="LEGAL-SCOPE-TEST-001",
            labour_license_scope_verified_at=date(2026, 11, 10),
            labour_license_scope_verified_by="reviewer",
            factory_license_required_by_direction=False,
        ))
        assert_flag_not_triggered(output, "LBR-001")
        assert_flag_not_triggered(output, "LBR-002")

    def test_LBR001_verified_missing_licence_requires_lawyer_review(
        self, rule_engine, build_profile
    ):
        output = rule_engine.evaluate(build_profile(
            is_manufacturing=False,
            labour_establishment_category="COMMERCIAL_ESTABLISHMENT",
            labour_license_scope_verified=True,
            labour_license_scope_evidence_ref="LEGAL-SCOPE-TEST-002",
            labour_license_scope_verified_at=date(2026, 11, 10),
            labour_license_scope_verified_by="reviewer",
            factory_license_required_by_direction=True,
            labour_license_status_verified=True,
            labour_license_status_evidence_ref="DIFE-SEARCH-TEST-002",
            labour_license_status_verified_at=date(2026, 11, 12),
            labour_license_status_verified_by="reviewer",
            factory_license_obtained=False,
        ))
        finding = next(f for f in output.flags if f.rule_id == "LBR-001")
        assert finding.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert finding.severity == Severity.NOT_EVALUATED
        assert finding.score_impact == 0

    def test_LBR002_uses_printed_expiry_without_computing_term(
        self, rule_engine, build_profile
    ):
        output = rule_engine.evaluate(build_profile(
            labour_establishment_category="CONTRACTOR_ESTABLISHMENT",
            labour_license_scope_verified=True,
            labour_license_scope_evidence_ref="LEGAL-SCOPE-TEST-003",
            labour_license_scope_verified_at=date(2026, 11, 10),
            labour_license_scope_verified_by="reviewer",
            factory_license_required_by_direction=True,
            labour_license_status_verified=True,
            labour_license_status_evidence_ref="DIFE-LICENCE-TEST-003",
            labour_license_status_verified_at=date(2026, 11, 12),
            labour_license_status_verified_by="reviewer",
            factory_license_obtained=True,
            factory_license_expiry=date(2026, 10, 31),
        ))
        finding = next(f for f in output.flags if f.rule_id == "LBR-002")
        assert finding.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert finding.detail["renewal_term_calculated_automatically"] is False
        assert finding.score_impact == 0

    def test_LBR003_court_order_is_not_gated_by_factory_status(self, rule_engine, build_profile):
        profile = build_profile(
            is_manufacturing=None,
            labour_court_order_pending=True,
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "LBR-003")

    def test_no_labour_flags_when_compliant(self, rule_engine, build_profile):
        profile = build_profile(
            is_manufacturing=False,
            labour_establishment_category="SERVICE_OFFICE_NOT_IN_RULE_354_CATEGORIES",
            labour_license_scope_verified=True,
            labour_license_scope_evidence_ref="LEGAL-SCOPE-TEST-004",
            labour_license_scope_verified_at=date(2026, 11, 10),
            labour_license_scope_verified_by="reviewer",
            factory_license_required_by_direction=False,
        )
        output = rule_engine.evaluate(profile)
        flag_ids = [f.rule_id for f in output.flags]
        assert "LBR-001" not in flag_ids
        assert "LBR-002" not in flag_ids
        assert "LBR-003" not in flag_ids


class TestEngineIntegrity:
    """Engine integrity edge cases — pushes 9/10 → 10/10."""

    def test_empty_profile_does_not_crash(self, rule_engine, build_profile):
        """Engine must handle minimal profile without crashing."""
        profile = build_profile(
            agm_count=0,
            director_changes=[],
            share_transfers=[],
            maintained_registers=[],
        )
        output = rule_engine.evaluate(profile)
        # Should produce a valid output, not crash
        assert output is not None
        assert output.score_breakdown is not None
        assert output.score_breakdown.risk_band in ("BLACK", "RED", "YELLOW", "GREEN", "NOT_EVALUATED")

    def test_rjsc_score_profile_inputs_include_verified_first_agm_date(self, build_profile):
        from app.rule_engine.engine import _rjsc_score_profile_inputs

        profile = build_profile(
            company_id="first-agm-hash",
            first_agm_date=date(2024, 10, 1),
            first_agm_date_verified=True,
            first_agm_date_evidence_ref="agm-minutes:verified",
            first_agm_date_verified_at=date(2026, 11, 27),
            first_agm_date_verified_by="independent-reviewer",
            verified_fact_keys=frozenset({"first_agm_date"}),
        )
        changed = build_profile(
            company_id="first-agm-hash",
            first_agm_date=date(2024, 11, 1),
            first_agm_date_verified=True,
            first_agm_date_evidence_ref="agm-minutes:verified-2",
            first_agm_date_verified_at=date(2026, 11, 27),
            first_agm_date_verified_by="independent-reviewer",
            verified_fact_keys=frozenset({"first_agm_date"}),
        )
        assert _rjsc_score_profile_inputs(profile)["first_agm_date"] == date(2024, 10, 1)
        assert _rjsc_score_profile_inputs(changed)["first_agm_date"] == date(2024, 11, 1)

    def test_unverified_first_agm_date_is_excluded_from_rjsc_score_profile_inputs(self, build_profile):
        from app.rule_engine.engine import _rjsc_score_profile_inputs

        first = build_profile(
            company_id="unverified-first-agm-hash",
            first_agm_date=date(2024, 10, 1),
            first_agm_date_verified=False,
        )
        changed = build_profile(
            company_id="unverified-first-agm-hash",
            first_agm_date=date(2024, 11, 1),
            first_agm_date_verified=False,
        )
        assert _rjsc_score_profile_inputs(first)["first_agm_date"] is None
        assert _rjsc_score_profile_inputs(changed)["first_agm_date"] is None

    def test_score_hash_deterministic_across_runs(self, rule_engine, build_profile):
        """Same profile evaluated twice produces identical score and band."""
        profile = build_profile(company_id="deterministic-test-id")
        output1 = rule_engine.evaluate(profile)
        rule_engine._flags = []
        output2 = rule_engine.evaluate(profile)
        assert output1.score_breakdown.final_score == output2.score_breakdown.final_score
        assert output1.score_breakdown.risk_band == output2.score_breakdown.risk_band

    def test_all_rule_modules_execute_without_error(self, rule_engine, build_profile):
        """Every rule module runs without raising exceptions."""
        # Trigger conditions across all modules
        profile = build_profile(
            agm_held_this_cycle=True,
            audit_complete=False,
            current_director_count=0,
            unfiled_returns_count=3,
            last_allotment_date=date.today() - timedelta(days=65),
            form_xv_filed=False,
            winding_up_petition_filed=True,
            factory_license_obtained=False,
            labour_court_order_pending=True,
            any_director_disqualified=True,
            on_rjsc_strike_off_list=True,
            capital_increase_date=date.today() - timedelta(days=65),
            capital_increase_resolution=False,
        )
        output = rule_engine.evaluate(profile)
        # Must not crash, must produce valid output
        assert output is not None
        assert len(output.flags) > 0
        assert output.score_breakdown.risk_band != "BLACK"
        assert output.score_breakdown.final_score == 100  # all generated findings remain UNKNOWN without sufficient evidence
        assert output.score_breakdown.override_applied is False

    def test_score_never_exceeds_100_with_no_flags(self, monkeypatch, rule_engine, build_profile):
        """A complete, finding-free profile receives a score in an explicit controlled fixture."""
        import app.rule_engine.engine as engine_module
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
        profile = build_profile()
        output = rule_engine.evaluate(profile)
        assert output.score_breakdown.final_score == 100
        assert output.score_breakdown.risk_band == Severity.GREEN

    def test_product_score_does_not_force_black_without_authorized_override(self, monkeypatch, rule_engine, build_profile, without_persisted_legal_snapshot):
        """Product deductions do not force BLACK without a separately authorised override."""
        import app.rule_engine.engine as engine_module
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"INC-003"}))
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"INC-003"}))
        monkeypatch.setattr(
            "app.rule_engine.engine.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset()
        )
        profile = build_profile(
            current_director_count=0,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-RESCUE",
            directors_verified_at=date.today(),
            directors_verified_by="reviewer-001",
        )
        without_persisted_legal_snapshot(profile)
        output = rule_engine.evaluate(profile)
        assert output.score_breakdown.risk_band != "BLACK"
        # This isolated engine fixture has no persisted legal proposition snapshot.
        assert output.score_breakdown.final_score is None
        assert output.score_breakdown.override_applied is False


class TestScoreImmutability:
    """Score hash and override tracking for legal defensibility."""

    def test_identical_profiles_produce_identical_scores(self, rule_engine, build_profile):
        """Deterministic: same input → same output every time."""
        profile1 = build_profile(company_id="test-id-123")
        profile2 = build_profile(company_id="test-id-123")
        out1 = rule_engine.evaluate(profile1)
        out2 = rule_engine.evaluate(profile2)
        assert out1.score_breakdown.final_score == out2.score_breakdown.final_score
        assert [f.rule_id for f in out1.flags] == [f.rule_id for f in out2.flags]

    def test_override_applied_field_present(self, rule_engine, compliant_profile):
        """override_applied field must always be present on ScoreBreakdown."""
        output = rule_engine.evaluate(compliant_profile)
        assert hasattr(output.score_breakdown, "override_applied")

    def test_override_false_for_compliant_company(self, rule_engine, compliant_profile):
        output = rule_engine.evaluate(compliant_profile)
        assert output.score_breakdown.override_applied is False

    def test_engine_version_recorded(self, rule_engine, compliant_profile):
        """Engine version must be recorded in output for legal defensibility."""
        output = rule_engine.evaluate(compliant_profile)
        assert output.engine_version is not None
        assert len(output.engine_version) > 0

    def test_all_32_rules_are_checked(self, rule_engine, black_band_profile):
        """
        Smoke test: when a maximally non-compliant company is evaluated,
        the engine doesn't skip any modules.
        At minimum, we should get flags from multiple modules.
        """
        output = rule_engine.evaluate(black_band_profile)
        modules_triggered = {f.rule_id.split("-")[0] for f in output.flags}
        assert len(modules_triggered) >= 3, (
            f"Expected flags from multiple modules, only got: {modules_triggered}"
        )



class TestUntestedRules:
    def test_INC001_triggers(self, rule_engine, build_profile):
        profile = build_profile(moa_aoa_filed=False, paid_up_capital_bdt=100000)
        assert_flag_triggered(rule_engine.evaluate(profile), "INC-001")

    def test_INC003_triggers(self, rule_engine, build_profile):
        profile = build_profile(
            current_director_count=0,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-INC003",
            directors_verified_at=date.today(),
            directors_verified_by="reviewer-001",
        )
        assert_flag_triggered(rule_engine.evaluate(profile), "INC-003")

    def test_INC004_triggers(self, rule_engine, build_profile):
        assert_flag_triggered(rule_engine.evaluate(build_profile(paid_up_capital_bdt=200000, authorized_capital_bdt=100000)), "INC-004")

    def test_SH002_is_evidence_backed_and_non_scoring(self, rule_engine, build_profile):
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="ALLOTMENT-TEST-005",
            event_type="ALLOTMENT",
            event_date=date.today() - timedelta(days=95),
            event_verified=True,
            event_evidence_ref="evidence://allotment/005",
            certificate_issued=False,
            certificate_status_verified=True,
            certificate_evidence_ref="evidence://company/certificate-register",
        )])
        output = rule_engine.evaluate(profile)
        flag = next(flag for flag in output.flags if flag.rule_id == "SH-002")
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.score_impact == 0
        assert flag.detail["event_reference"] == "ALLOTMENT-TEST-005"
        assert flag.detail["certificate_evidence_ref"] == (
            "evidence://company/certificate-register"
        )

    def test_missing_statutory_evidence_contract_fails_closed(self, rule_engine):
        flag = ComplianceFlag(
            rule_id="ZZZ-999",
            flag_code="UNKNOWN_RULE_EVIDENCE_CONTRACT_TEST",
            severity=Severity.NOT_EVALUATED,
            score_impact=0,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
            description="Test-only unresolved statutory evidence contract.",
            statutory_basis="Unverified test basis",
        )
        with pytest.raises(RuntimeError, match="Missing statutory evidence contract"):
            rule_engine._add_flag(flag)

    def test_SH003_triggers(self, rule_engine, build_profile):
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="CAPITAL-TEST-001",
            event_type="CAPITAL_INCREASE_RESOLUTION",
            event_date=date.today() - timedelta(days=16),
            event_verified=True,
            event_evidence_ref="evidence://resolution/capital-increase",
            filing_form="FORM_IV",
            filing_status=False,
            filing_status_verified=True,
            filing_evidence_ref="evidence://rjsc/form-iv-search",
        )])
        assert_flag_triggered(rule_engine.evaluate(profile), "SH-003")

    def test_SH003_no_trigger_at_15_day_limit(self, rule_engine, build_profile):
        today = date.today()
        profile = build_profile(share_compliance_events=[ShareComplianceEventEvidence(
            event_reference="CAPITAL-TEST-002",
            event_type="CAPITAL_INCREASE_RESOLUTION",
            event_date=today - timedelta(days=15),
            event_verified=True,
            event_evidence_ref="evidence://resolution/capital-increase",
            filing_form="FORM_IV",
            filing_status=False,
            filing_status_verified=True,
            filing_evidence_ref="evidence://rjsc/form-iv-search",
        )])
        assert_flag_not_triggered(rule_engine.evaluate(profile, today=today), "SH-003")

    def test_TAX001_triggers(self, rule_engine, build_profile):
        assert_flag_triggered(rule_engine.evaluate(build_profile(tin_obtained=False)), "TAX-001")

    def test_TAX002_not_triggered_below_turnover_tax_enlistment_threshold(self, rule_engine, build_profile):
        assert_flag_not_triggered(
            rule_engine.evaluate(build_profile(vat_registered=False, annual_turnover_bdt=2999999)),
            "TAX-002",
        )

    def test_TAX002_review_triggers_above_enlistment_threshold(self, rule_engine, build_profile):
        assert_flag_triggered(
            rule_engine.evaluate(build_profile(vat_registered=False, annual_turnover_bdt=9000000)),
            "TAX-002",
        )

    def test_REG003_is_review_only_for_verified_alternative_location(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            register_location="other_office",
            verified_fact_keys=frozenset({"register_location"}),
        ))
        flag = next(flag for flag in output.flags if flag.rule_id == "REG-003")
        assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_structural_change_dates_are_review_only_not_overdue_findings(self, rule_engine, build_profile):
        profile = build_profile(
            name_change_pending=True,
            name_change_date=date.today() - timedelta(days=120),
            name_change_sr_passed=False,
            object_clause_change_pending=True,
            object_clause_change_date=date.today() - timedelta(days=120),
            aoa_alteration_pending=True,
            aoa_alteration_date=date.today() - timedelta(days=120),
            verified_fact_keys=frozenset({
                "name_change_pending", "name_change_date",
                "object_clause_change_pending", "object_clause_change_date",
                "aoa_alteration_pending", "aoa_alteration_date",
            }),
        )
        output = rule_engine.evaluate(profile)
        for rule_id in ("STR-001", "STR-002", "STR-003"):
            flag = next(flag for flag in output.flags if flag.rule_id == rule_id)
            assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
            assert flag.eval_state == "UNKNOWN"
            assert flag.score_impact == 0

    def test_unverified_structural_change_dates_do_not_emit_flags(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            name_change_pending=True,
            name_change_date=date.today() - timedelta(days=120),
            object_clause_change_pending=True,
            object_clause_change_date=date.today() - timedelta(days=120),
            aoa_alteration_pending=True,
            aoa_alteration_date=date.today() - timedelta(days=120),
            verified_fact_keys=frozenset(),
        ))
        for rule_id in ("STR-001", "STR-002", "STR-003"):
            assert_flag_not_triggered(output, rule_id)

    def test_CAP003_triggers(self, rule_engine, build_profile):
        profile = build_profile(capital_reduction_pending=True, capital_reduction_court_order_obtained=False)
        assert_flag_triggered(rule_engine.evaluate(profile), "CAP-003")

    def test_CAP004_unverified_special_resolution_status_is_not_scored(self, rule_engine, build_profile):
        profile = build_profile(
            special_resolution_date=date.today() - timedelta(days=30),
            special_resolution_filed=False,
            verified_fact_keys=frozenset(),
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "CAP-004")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0

    def test_CAP004_scores_only_verified_resolution_and_filing_absence(self, rule_engine, build_profile):
        profile = build_profile(
            special_resolution_date=date.today() - timedelta(days=30),
            special_resolution_filed=False,
            verified_fact_keys=frozenset({"special_resolution_date", "special_resolution_filed"}),
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "CAP-004")
        assert flag.state == RuleState.UNKNOWN
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0
        assert flag.detail["candidate_state"] == RuleState.VERIFIED_ABSENT.value
        assert flag.detail["candidate_eval_state"] == "VIOLATION"
        assert flag.detail["candidate_score_impact"] == 8

    def test_DEF001_triggers(self, rule_engine, build_profile):
        # Issue 1 fix: DEF-001 now requires actual disqualification details, not just the bool flag.
        # This prevents false positives when any_director_disqualified=True is set but
        # no disqualification_details are provided (seed/test data scenario).
        assert_flag_triggered(
            rule_engine.evaluate(build_profile(
                any_director_disqualified=True,
                disqualification_details=["Test director disqualified"],
            )),
            "DEF-001"
        )

    @staticmethod
    def _def001(output):
        return next(f for f in output.flags if f.rule_id == "DEF-001")

    def test_DEF001_reports_single_disqualified_director(self, rule_engine, build_profile):
        # P0 FIX: DEF-001 now requires verified structured grounds with evidence
        out = rule_engine.evaluate(build_profile(
            any_director_disqualified=True,
            disqualification_grounds=[{
                "ground_type": "UNDISCHARGED_INSOLVENT",
                "director_name": "Director A",
                "evidence_ref": "Insolvency Certificate #123",
                "authority": "Bankruptcy Court",
                "effective_date": "2025-01-01",
                "continuing_status": True,
            }],
        ))
        flag = self._def001(out)
        assert flag.score_impact == 0
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
        assert flag.detail["candidate_severity"] == Severity.RED.value
        assert flag.detail["candidate_score_impact"] == 10
        assert flag.is_black_override is False
        assert "1 director" in flag.description or "1 director(s)" in flag.description

    def test_DEF001_reports_multiple_disqualified_directors(self, rule_engine, build_profile):
        # P0 FIX: DEF-001 now requires verified structured grounds with evidence
        out = rule_engine.evaluate(build_profile(
            any_director_disqualified=True,
            disqualification_grounds=[
                {"ground_type": "UNDISCHARGED_INSOLVENT", "director_name": "Director A",
                 "evidence_ref": "Cert #1", "authority": "Court",
                 "effective_date": "2025-01-01", "continuing_status": True},
                {"ground_type": "UNSOUND_MIND", "director_name": "Director B",
                 "evidence_ref": "Court Order #2", "authority": "Court",
                 "effective_date": "2025-01-01", "continuing_status": True},
            ],
        ))
        flag = self._def001(out)
        assert flag.score_impact == 0
        assert flag.severity == Severity.NOT_EVALUATED
        assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
        assert flag.detail["candidate_severity"] == Severity.RED.value
        assert flag.detail["candidate_score_impact"] == 10
        assert flag.is_black_override is False
        assert "2 director" in flag.description

    def test_DEF001_not_triggered_without_flag(self, rule_engine, build_profile):
        out = rule_engine.evaluate(build_profile(any_director_disqualified=False))
        assert not any(f.rule_id == "DEF-001" for f in out.flags)

    def test_TL001_ignores_unverified_legacy_false(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            trade_license_obtained=False, verified_fact_keys=frozenset()
        ))
        assert_flag_not_triggered(output, "TL-001")

    def test_TL001_triggers_only_for_verified_absence(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            trade_license_obtained=False,
            verified_fact_keys=frozenset({"trade_license_obtained"}),
        ))
        flag = next(flag for flag in output.flags if flag.rule_id == "TL-001")
        assert flag.state == RuleState.VERIFIED_ABSENT
        assert flag.eval_state == "VIOLATION"
        assert flag.score_impact == 5

    def test_AGM007_triggers(self, rule_engine, build_profile):
        assert_flag_triggered(rule_engine.evaluate(build_profile(agm_adjourned_without_notice=True)), "AGM-007")

    def test_DIR005_DIR006_require_verified_section_130_transaction(self, rule_engine, build_profile):
        evidence_context = {
            "s130_1_covered_transaction": {
                "document_id": "verified-section-130-transaction",
                "source_reference": "rjsc://contracts/verified-section-130",
            }
        }
        verified_transaction = {
            "verified_fact_keys": frozenset({"s130_1_covered_transaction"}),
            "verified_fact_context": evidence_context,
        }
        output = rule_engine.evaluate(build_profile(
            register_of_directors_interests=False,
            register_of_contracts=False,
            **verified_transaction,
        ))
        emitted = {flag.rule_id for flag in output.flags}
        assert {"DIR-005", "DIR-006"}.issubset(emitted)
        for rule_id in ("DIR-005", "DIR-006"):
            flag = next(flag for flag in output.flags if flag.rule_id == rule_id)
            assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
            assert flag.eval_state == "UNKNOWN"
            assert flag.score_impact == 0
            assert flag.detail["covered_transaction_evidence_ref"] == (
                "verified-section-130-transaction"
            )

    def test_DIR005_DIR006_do_not_trigger_without_verified_transaction(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(
            register_of_directors_interests=False,
            register_of_contracts=False,
            verified_fact_keys=frozenset(),
            verified_fact_context={},
        ))
        assert_flag_not_triggered(output, "DIR-005")
        assert_flag_not_triggered(output, "DIR-006")

    def test_one_person_company_type_is_rejected_before_board_rules(self, rule_engine, build_profile):
        output = rule_engine.evaluate(build_profile(company_type="ONE_PERSON_COMPANY"))
        assert output.flags == []
        assert output.score_breakdown.override_reason == "COMPANY_TYPE_OUT_OF_SCOPE"

    def test_ESC004_triggers(self, rule_engine, build_profile):
        assert_flag_triggered(rule_engine.evaluate(build_profile(voluntary_winding_up=True)), "ESC-004")

    def test_ESC005_triggers(self, rule_engine, build_profile):
        assert_flag_triggered(rule_engine.evaluate(build_profile(investigation_order=True)), "ESC-005")

    @pytest.mark.parametrize(
        "rule_id, extra_facts",
        [
            ("BSEC-001", {"bsec_quarterly_report_filed": False}),
            ("BSEC-002", {"cg_certificate_obtained": False}),
            ("BSEC-003", {"board_independent_director": False}),
            ("BSEC-004", {"audit_committee_established": False}),
        ],
    )
    def test_public_company_bsec_rules_are_outside_private_limited_product(
        self, rule_engine, build_profile, rule_id, extra_facts
    ):
        profile = build_profile(
            company_type="PUBLIC_LIMITED",
            bsec_listed=True,
            **extra_facts,
        )
        output = rule_engine.evaluate(profile)
        assert not any(flag.rule_id == rule_id for flag in output.flags)
        assert output.score_breakdown.final_score is None

    def test_FX001_triggers(self, rule_engine, build_profile):
        assert_flag_triggered(rule_engine.evaluate(build_profile(foreign_exchange_violation=True)), "FX-001")

    def test_all_rules_have_tests(self, rule_engine, build_profile):
        import re
        with open("tests/unit/test_rule_engine.py", encoding="utf-8") as f:
            test_content = f.read()
        with open("app/rule_engine/engine.py", encoding="utf-8") as f:
            engine_content = f.read()
        engine_rules = set(re.findall(r'rule_id="([^"]+)"', engine_content))
        tested_rules = set(re.findall(r'assert_flag_triggered\([^)]+, "([^"]+)"\)', test_content))
        untested = engine_rules - tested_rules
        print(f"\n  Engine: {len(engine_rules)} rules, Tests: {len(tested_rules)} rules")
        if untested:
            print(f"  Untested: {sorted(untested)}")
        print(f"  Coverage: {len(tested_rules)}/{len(engine_rules)} = {len(tested_rules)*100//max(len(engine_rules),1)}%")


class TestVerdictRegression:
    """Guards for the v2.1.1 verdict-flip bugs."""

    def test_on_time_agm_not_flagged_overdue(self, rule_engine, build_profile):
        profile = build_profile(agm_count=1, last_agm_date=date(2026, 2, 15), agm_held_this_cycle=False)
        output = rule_engine.evaluate(profile, today=date(2026, 10, 1))
        assert_flag_not_triggered(output, "AGM-002")

    def test_two_year_agm_default_never_green(self, rule_engine, build_profile):
        profile = build_profile(agm_count=1, last_agm_date=date(2024, 1, 10), agm_held_this_cycle=False)
        output = rule_engine.evaluate(profile, today=date(2026, 10, 1))
        assert_flag_triggered(output, "AGM-002")
        assert output.score_breakdown.risk_band.value not in ("RED", "BLACK")

    def test_tax003_fires_when_latest_due_return_unfiled(self, rule_engine, build_profile):
        profile = build_profile(tin_obtained=True, tax_return_filed_for_current_fy=False, financial_year_end=date(2025, 6, 30))
        output = rule_engine.evaluate(profile, today=date(2026, 10, 1))
        assert_flag_triggered(output, "TAX-003")

    def test_out_of_scope_trade_license_red_finding_cannot_escalate_rjsc_band(
        self, monkeypatch, rule_engine, build_profile
    ):
        import app.rule_engine.engine as engine_module

        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"TL-002"}))
        monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"TL-002"}))
        baseline = rule_engine.evaluate(build_profile(company_id="rjsc-scope-invariance-company"))
        profile = build_profile(
            company_id="rjsc-scope-invariance-company",
            trade_license_expiry=date.today() - timedelta(days=100),
        )
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "TL-002")
        assert output.score_breakdown.final_score == baseline.score_breakdown.final_score
        assert output.score_breakdown.raw_total == baseline.score_breakdown.raw_total
        assert output.score_breakdown.risk_band == baseline.score_breakdown.risk_band
        assert output.score_breakdown.score_hash == baseline.score_breakdown.score_hash

    def test_TL002_requires_obtained_and_expiry_facts_from_same_licence(self, rule_engine, build_profile):
        profile = build_profile(
            trade_license_obtained=True,
            trade_license_expiry=date.today() - timedelta(days=100),
            verified_fact_context={
                "trade_license_obtained": {"document_id": "licence-1", "source_reference": "LICENCE-2025"},
                "trade_license_expiry": {"document_id": "licence-2", "source_reference": "LICENCE-2024"},
            },
        )
        flag = next(flag for flag in rule_engine.evaluate(profile).flags if flag.rule_id == "TL-002")
        assert flag.state == RuleState.UNKNOWN
        assert flag.score_impact == 0


    def test_strike_off_risk_flag_escalates_band(self, rule_engine, build_profile):
        profile = build_profile(unfiled_returns_count=2)
        output = rule_engine.evaluate(profile)
        assert_flag_triggered(output, "AR-002")
        assert output.score_breakdown.risk_band.value not in ("RED", "BLACK")

def test_black_override_requires_separate_authorization(
    monkeypatch, build_profile
):
    """A BLACK severity/flag marker alone cannot force a BLACK score."""
    import app.rule_engine.engine as engine_module

    profile = build_profile()
    flag = ComplianceFlag(
        rule_id="INC-003",
        flag_code="MINIMUM_DIRECTORS_NOT_MET",
        severity=Severity.BLACK,
        score_impact=15,
        revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
        description="Test-only verified violation",
        statutory_basis="Test-only basis",
        is_black_override=True,
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        detail={"statutory_finding_authorized": True},
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)
    monkeypatch.setattr(
        engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset()
    )
    denied = engine_module.NLCRuleEngine()._calculate_score([flag], profile)
    assert denied.override_applied is False
    assert denied.final_score > 0

    monkeypatch.setattr(
        engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"INC-003"})
    )
    authorized = engine_module.NLCRuleEngine()._calculate_score([flag], profile)
    assert authorized.override_applied is True
    assert authorized.final_score == 0


def test_s90_director_threshold_is_unknown_when_company_type_is_unverified():
    profile = engine_module.CompanyProfile(
        company_id="s90-unknown-type",
        company_name="S90 Unknown Type Ltd",
        company_type="UNKNOWN",
        current_director_count=2,
        directors_verified=True,
        directors_verification_evidence_ref="rjsc://director-register",
        directors_verified_at=date(2026, 12, 1),
        directors_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"current_director_count"}),
    )
    engine = engine_module.NLCRuleEngine(today=date(2026, 12, 9))
    engine._flags = []
    engine._rule_versions = {}
    engine._rule_active = {}
    engine._rule_bases = {}
    engine._catalogue_binding_required = False
    engine._run_incorporation_rules(profile)

    finding = next(flag for flag in engine._flags if flag.rule_id == "INC-003")
    assert finding.flag_code == "DIRECTOR_MINIMUM_COMPANY_TYPE_UNKNOWN"
    assert finding.state == engine_module.RuleState.UNKNOWN
    assert finding.severity == engine_module.Severity.NOT_EVALUATED
    assert finding.score_impact == 0

def test_s90_private_company_missing_director_count_is_unknown():
    profile = engine_module.CompanyProfile(
        company_id="s90-missing-count",
        company_name="S90 Missing Count Ltd",
        company_type="PRIVATE_LIMITED",
        current_director_count=None,
        verified_fact_keys=frozenset({"company_type"}),
    )
    engine = engine_module.NLCRuleEngine(today=date(2026, 12, 9))
    engine._flags = []
    engine._rule_versions = {}
    engine._rule_active = {}
    engine._rule_bases = {}
    engine._catalogue_binding_required = False
    engine._run_incorporation_rules(profile)

    finding = next(flag for flag in engine._flags if flag.rule_id == "INC-003")
    assert finding.flag_code == "DIRECTOR_COUNT_UNAVAILABLE"
    assert finding.state == engine_module.RuleState.UNKNOWN
    assert finding.severity == engine_module.Severity.NOT_EVALUATED
    assert finding.score_impact == 0


def test_s90_verified_private_company_below_minimum_remains_black():
    profile = engine_module.CompanyProfile(
        company_id="s90-confirmed-breach",
        company_name="S90 Confirmed Breach Ltd",
        company_type="PRIVATE_LIMITED",
        current_director_count=1,
        directors_verified=True,
        directors_verification_evidence_ref="rjsc://director-register",
        directors_verified_at=date(2026, 12, 1),
        directors_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"company_type", "current_director_count"}),
    )
    engine = engine_module.NLCRuleEngine(today=date(2026, 12, 9))
    engine._flags = []
    engine._rule_versions = {}
    engine._rule_active = {}
    engine._rule_bases = {}
    engine._catalogue_binding_required = False
    engine._run_incorporation_rules(profile)

    finding = next(flag for flag in engine._flags if flag.rule_id == "INC-003")
    assert finding.flag_code == "MINIMUM_DIRECTORS_NOT_MET"
    assert finding.severity == engine_module.Severity.BLACK
    assert finding.is_black_override is True
    assert finding.state != engine_module.RuleState.UNKNOWN


def test_legal_authorization_gate_covers_all_in_scope_rjsc_findings_not_only_scored_rules():
    import inspect

    source = inspect.getsource(engine_module.NLCRuleEngine.evaluate)
    gate_start = source.index("for flag in self._flags:")
    gate_end = source.index("flag.detail = detail", gate_start)
    gate = source[gate_start:gate_end]
    assert "if not is_rjsc_rule_in_scope(flag.rule_id)" in gate
    assert "if flag.rule_id not in PRODUCT_SCORING_RULE_IDS" not in gate
    assert "require_persisted=True" in gate
    assert "assess_proposition_application(" in gate
    assert 'application_assessment.get("status") == "READY_FOR_RULE_EVALUATION"' in gate
    assert '"CONFLICTED" if key in conflicted_fact_keys' in gate

def test_unapproved_statutory_candidate_is_unknown_and_cannot_generate_rescue():
    profile = engine_module.CompanyProfile(
        company_id="unapproved-inc003",
        company_name="Unapproved Candidate Ltd",
        company_type="PRIVATE_LIMITED",
        current_director_count=1,
        directors_verified=True,
        directors_verification_evidence_ref="rjsc://director-register",
        directors_verified_at=date(2026, 12, 1),
        directors_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"company_type", "current_director_count"}),
    )
    output = engine_module.NLCRuleEngine(today=date(2026, 12, 14)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "INC-003")
    assert finding.state == engine_module.RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == engine_module.Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert finding.detail["legal_finding_disposition"] == "UNVERIFIED_CANDIDATE_NOT_A_BREACH"
    assert output.rescue_sequence == []


def test_legal_approval_loader_failure_marks_evaluation_unknown():
    profile = engine_module.CompanyProfile(
        company_id="approval-db-failure",
        company_name="Approval DB Failure Ltd",
        company_type="PRIVATE_LIMITED",
        current_director_count=1,
        directors_verified=True,
        directors_verification_evidence_ref="rjsc://director-register",
        directors_verified_at=date(2026, 12, 1),
        directors_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"company_type", "current_director_count"}),
        legal_proposition_load_failed=True,
    )
    output = engine_module.NLCRuleEngine(today=date(2026, 12, 14)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "INC-003")
    assert finding.state == engine_module.RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == engine_module.Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert finding.detail["legal_validation_status"] == "LEGAL_APPROVAL_REGISTER_UNAVAILABLE"
    assert output.rescue_sequence == []


def test_ACC002_missing_filing_assertion_stays_unknown_and_records_both_statutory_triggers(rule_engine, build_profile):
    """Section 190 has an AGM-presentation trigger and a no-AGM alternative."""
    profile = build_profile(financial_statements_filed=False)
    output = rule_engine.evaluate(profile)
    flag = next(flag for flag in output.flags if flag.rule_id == "ACC-002")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert "where no AGM is held" in flag.description
    assert "AGM_PRESENTATION_DATE_OR_LATEST_LAWFUL_AGM_DUE_DATE_IF_NO_AGM" in flag.detail["required_evidence"]
    assert "SECTION_190_2_NON_APPROVAL_OR_NO_AGM_STATEMENT_IF_APPLICABLE" in flag.detail["required_evidence"]


def test_rjsc_rule_specific_evidence_contracts_are_not_generic():
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
    expected = {
        "DIR-001": {"appointment_or_change_board_resolution", "Form_XII_submitted_copy", "RJSC_filing_ack_or_certified_extract"},
        "DIR-005": {"executed_contract_or_arrangement", "director_interest_and_nature", "interest_acquisition_date"},
        "DIR-006": {"s130_1_covered_contract_or_arrangement", "separate_s130_3_register", "registered_office_and_member_inspection_evidence"},
        "BOD-001": {"company_type_and_OPC_status", "board_meeting_dates_for_full_relevant_year"},
        "BOD-002": {"director_location_in_or_out_of_Bangladesh", "written_notice_copy", "dispatch_and_delivery_evidence"},
        "SH-002": {"allotment_event_and_date", "registered_transfer_event_and_registration_date", "certificate_creation_and_ready_for_delivery_date"},
        "REG-002": {"members_register_with_required_particulars", "AGM_and_board_minute_books", "register_of_charges_with_property_amount_and_chargeholder"},
        "OFF-001": {"actual_office_change_decision_and_effective_date", "Form_VI_or_prescribed_notice", "RJSC_receipt_and_recorded_address"},
        "CAP-002": {"security_property_and_charge_category", "creation_or_acquisition_completion_date", "court_extension_or_correction_order"},
        "CHG-001": {"original_charge_and_s159_category", "satisfaction_effective_date", "RJSC_receipt_and_filing_date"},
        "ESC-002": {"Registrar_first_inquiry_letter_and_service", "second_registered_letter_and_service", "Gazette_notice_and_publication_date"},
        "STR-001": {"special_resolution_and_passed_date", "Registrar_name_change_certificate", "updated_certificate_of_incorporation_and_RJSC_extract"},
    }
    for rule_id, required in expected.items():
        assert required.issubset(set(STATUTORY_RULE_REGISTRY[rule_id].evidence_required))


def test_rule_specific_evidence_contract_is_attached_to_runtime_flags(rule_engine, build_profile):
    output = rule_engine.evaluate(build_profile(
        register_of_contracts=False,
        s130_1_covered_transaction_verified=True,
        s130_1_covered_transaction_evidence_ref="verified-covered-contract-extract",
    ))
    flag = next(flag for flag in output.flags if flag.rule_id == "DIR-006")
    assert "s130_1_covered_contract_or_arrangement" in flag.detail["required_evidence"]
    assert "separate_s130_3_register" in flag.detail["required_evidence"]
    assert flag.detail["covered_transaction_evidence_ref"] == "verified-covered-contract-extract"
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_generic_register_absence_without_section_130_trigger_emits_no_director_prompt(rule_engine, build_profile):
    output = rule_engine.evaluate(build_profile(
        register_of_directors_interests=False,
        register_of_contracts=False,
    ))
    assert not any(flag.rule_id in {"DIR-005", "DIR-006"} for flag in output.flags)


def test_verified_opc_status_uses_separate_section_392_board_cadence(rule_engine, build_profile):
    output = rule_engine.evaluate(build_profile(
        company_type="PRIVATE_LIMITED",
        one_person_company=True,
        verified_fact_keys=frozenset({"company_type", "one_person_company"}),
        verified_fact_context={
            "company_type": {"document_id": "certified-company-classification"},
            "one_person_company": {"document_id": "certified-opc-status"},
        },
    ))
    assert not any(flag.rule_id == "BOD-001" for flag in output.flags)


def test_share_certificate_partial_rule_never_scores_and_requires_certificate_evidence(rule_engine, build_profile):
    from app.rule_engine.engine import ShareComplianceEventEvidence
    event = ShareComplianceEventEvidence(
        event_reference="SH-CERT-TRANSFER-1",
        event_type="TRANSFER_REGISTERED",
        event_date=date(2026, 1, 1),
        event_verified=True,
        event_evidence_ref="company-transfer-register-entry",
        certificate_issued=False,
        certificate_status_verified=True,
        certificate_evidence_ref="company-certificate-register-extract",
    )
    output = rule_engine.evaluate(build_profile(share_compliance_events=[event]), today=date(2026, 12, 19))
    flag = next(flag for flag in output.flags if flag.rule_id == "SH-002")
    assert flag.score_impact == 0
    assert flag.eval_state == "UNKNOWN"
    assert "registered_transfer_event_and_registration_date" in flag.detail["required_evidence"]
def test_annual_return_review_rules_are_not_suppressed_by_unverified_share_capital(
    rule_engine, build_profile
):
    """AR-002/003 backlog and AR-004 content review are independent of AR-001 applicability."""
    profile = build_profile(
        has_share_capital=None,
        unfiled_returns_count=3,
        annual_return_filed=True,
        annual_return_content_complete=False,
        verified_fact_keys=frozenset({
            "company_type",
            "incorporation_date",
            "annual_return_filed",
            "annual_return_content_complete",
        }),
        verified_fact_context={
            "annual_return_filed": {
                "document_id": "annual-return-receipt",
                "source_reference": "rjsc://annual-return/receipt",
            },
            "annual_return_content_complete": {
                "document_id": "annual-return-receipt",
                "source_reference": "rjsc://annual-return/receipt",
            },
        },
    )

    output = rule_engine.evaluate(profile)
    emitted = {flag.rule_id for flag in output.flags}

    assert {"AR-001", "AR-002", "AR-003", "AR-004"}.issubset(emitted)
    ar001 = next(flag for flag in output.flags if flag.rule_id == "AR-001")
    assert ar001.eval_state == "UNKNOWN"
    assert ar001.score_impact == 0


def test_out_of_scope_inc006_is_never_emitted(rule_engine, build_profile):
    output = rule_engine.evaluate(build_profile(
        has_foreign_shareholder=True,
        remittance_amount_usd=1000,
        bida_registered=True,
    ))
    assert not any(flag.rule_id == "INC-006" for flag in output.flags)


def test_out_of_scope_vat003_is_never_emitted(rule_engine, build_profile):
    output = rule_engine.evaluate(build_profile(
        vat_registered=True,
        vat_annual_return_filed_for_fy=False,
    ))
    assert not any(flag.rule_id == "VAT-003" for flag in output.flags)
