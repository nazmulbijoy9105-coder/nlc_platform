"""Regression tests for the Section 36 annual-list event anchor."""

from datetime import date
from pathlib import Path

from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity

ROOT = Path(__file__).resolve().parents[2]


def test_ar001_does_not_substitute_last_agm_for_first_or_only_ordinary_meeting():
    profile = CompanyProfile(
        company_id="section36-anchor-test",
        company_name="Section 36 Anchor Test Ltd",
        company_type="PRIVATE_LIMITED",
        has_share_capital=True,
        incorporation_date=date(2025, 1, 15),
        agm_count=2,
        agm_history_verified=True,
        agm_history_evidence_ref="agm-history://verified",
        agm_history_verified_at=date(2026, 12, 1),
        agm_history_verified_by="reviewer-1",
        last_agm_date=date(2025, 12, 15),
        annual_list_anchor_date=None,
        verified_fact_keys=frozenset({"has_share_capital", "incorporation_date"}),
        verified_fact_context={
            "has_share_capital": {
                "verification_status": "VERIFIED",
                "source_reference": "incorporation-document://company",
            },
            "incorporation_date": {
                "verification_status": "VERIFIED",
                "source_reference": "incorporation-document://company",
            },
        },
    )
    output = NLCRuleEngine(today=date(2026, 12, 15)).evaluate(profile)
    findings = [flag for flag in output.flags if flag.rule_id == "AR-001"]

    finding = next(
        flag for flag in findings if flag.flag_code == "ANNUAL_LIST_ANCHOR_UNRESOLVED"
    )
    assert finding.flag_code == "ANNUAL_LIST_ANCHOR_UNRESOLVED"
    assert finding.state.value == RuleState.UNKNOWN.value
    assert finding.severity is Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert finding.detail["last_agm_date_not_used_as_proxy"] == "2025-12-15"
    assert finding.detail["section36_first_list_18_month_deadline_candidate"] == (
        "2026-07-15"
    )
    assert finding.detail["section36_first_list_candidate_only"] is True


def test_ar001_requires_verified_first_or_only_ordinary_meeting_anchor():
    profile = CompanyProfile(
        company_id="section36-unverified-anchor-test",
        company_name="Section 36 Unverified Anchor Ltd",
        company_type="PRIVATE_LIMITED",
        has_share_capital=True,
        annual_list_anchor_date=date(2026, 4, 15),
        annual_list_anchor_verified=False,
        annual_list_anchor_evidence_ref=None,
        verified_fact_keys=frozenset({"has_share_capital"}),
        verified_fact_context={
            "has_share_capital": {
                "verification_status": "VERIFIED",
                "source_reference": "incorporation-document://share-capital",
            }
        },
    )
    output = NLCRuleEngine(today=date(2026, 12, 15)).evaluate(profile)
    finding = next(
        flag for flag in output.flags
        if flag.rule_id == "AR-001" and flag.flag_code == "ANNUAL_LIST_ANCHOR_UNRESOLVED"
    )

    assert finding.detail["annual_list_anchor_verified"] is False
    assert finding.detail["annual_list_anchor_evidence_ref"] is None
    assert finding.state.value == RuleState.UNKNOWN.value
    assert finding.score_impact == 0


def test_ar001_uses_the_return_for_the_selected_calendar_year_agm_not_latest_return():
    service = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")
    start = service.index("annual_list_return = next(")
    end = service.index("# ── Director Changes", start)
    selection = service[start:end]
    assert "row.financial_year == annual_list_anchor_row.financial_year" in selection
    # The selected row is mapped later into CompanyProfile; it must not be
    # replaced with the most recently filed annual return.
    mapping_start = service.index('"annual_list_filed": (')
    mapping_end = service.index("\n            ),", mapping_start) + len("\n            ),")
    annual_list_mapping = service[mapping_start:mapping_end]
    assert "annual_list_return.filed_date" in annual_list_mapping
    assert "latest_return.filed_date" not in annual_list_mapping
