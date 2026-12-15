"""Accounting-rule assertions must not become statutory findings without evidence."""

from datetime import date

from app.rule_engine.engine import (
    CompanyProfile,
    NLCRuleEngine,
    RuleState,
    Severity,
)


def _evaluate(**overrides):
    profile = CompanyProfile(
        company_id="accounting-evidence-test",
        company_name="Accounting Evidence Test Ltd",
        incorporation_date=date(2020, 1, 15),
        **overrides,
    )
    return NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)


def _assert_review_only(output, rule_id: str, expected_flag_code: str) -> None:
    matches = [flag for flag in output.flags if flag.rule_id == rule_id]
    assert len(matches) == 1
    finding = matches[0]
    assert finding.flag_code == expected_flag_code
    assert finding.state is RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity is Severity.NOT_EVALUATED
    assert finding.score_impact == 0


def _financial_year_fact():
    return {
        "verified_fact_keys": frozenset({"financial_statements_financial_year"}),
        "verified_fact_context": {
            "financial_statements_financial_year": {
                "source_reference": "accounts://fy-2026",
            }
        },
    }


def test_acc001_profile_boolean_does_not_prove_financial_statements_omitted():
    output = _evaluate(
        accounts_agm_held=True,
        accounts_agm_held_verified=True,
        financial_statements_presented=False,
    )
    _assert_review_only(
        output,
        "ACC-001",
        "FINANCIAL_STATEMENTS_PRESENTATION_REQUIRES_VERIFICATION",
    )


def test_acc002_profile_boolean_does_not_prove_rjsc_non_filing():
    output = _evaluate(
        accounts_agm_held=True,
        accounts_agm_held_verified=True,
        accounts_financial_year=2026,
        financial_statements_financial_year=2026,
        **_financial_year_fact(),
        agm_history_verified=True,
        agm_history_evidence_ref="AGM-HISTORY-ASSERTED",
        agm_history_verified_at=date(2026, 11, 1),
        agm_history_verified_by="reviewer-1",
        last_agm_date=date(2026, 3, 31),
        financial_statements_filed=False,
    )
    _assert_review_only(
        output,
        "ACC-002",
        "FINANCIAL_STATEMENTS_FILING_REQUIRES_VERIFICATION",
    )


def test_acc003_profile_boolean_does_not_prove_books_not_kept():
    output = _evaluate(books_of_account_kept=False)
    _assert_review_only(
        output,
        "ACC-003",
        "BOOKS_OF_ACCOUNT_STATUS_REQUIRES_VERIFICATION",
    )


def test_acc001_review_contract_keeps_audit_and_board_reports_separate():
    output = _evaluate(
        accounts_agm_held=True,
        accounts_agm_held_verified=True,
        financial_statements_presented=False,
    )
    finding = next(flag for flag in output.flags if flag.rule_id == "ACC-001")
    assert "AUDITOR_REPORT_ATTACHED_OR_REFERENCED_AND_READ_AT_GENERAL_MEETING" in (
        finding.detail["required_evidence"]
    )
    assert (
        "BALANCE_SHEET_ACCOUNTS_AND_DIRECTORS_REPORT_KEPT_FOR_MEMBER_INSPECTION_AT_LEAST_14_DAYS_BEFORE_AGM"
        in finding.detail["required_evidence"]
    )
    assert "section_184_board_report" in finding.detail["related_but_distinct_obligations"]
    assert finding.state is RuleState.UNKNOWN
    assert finding.score_impact == 0


def test_acc002_no_agm_uses_separate_section190_alternative_trigger():
    output = _evaluate(
        accounts_agm_held=False,
        accounts_agm_held_verified=True,
        accounts_financial_year=2026,
        financial_statements_financial_year=2026,
        **_financial_year_fact(),
        agm_count=None,
        agm_history_verified=False,
        financial_statements_filed=False,
    )
    finding = next(flag for flag in output.flags if flag.rule_id == "ACC-002")
    assert finding.detail["section_190_trigger_kind"] == (
        "UNRESOLVED_AGM_OR_LAYING_EVENT"
    )
    assert finding.detail["section_190_trigger_date"] is None
    assert finding.detail["section_190_deadline_candidate"] is None
    assert finding.state is RuleState.UNKNOWN
    assert finding.score_impact == 0


def test_acc002_held_agm_does_not_substitute_meeting_date_for_accounts_laid_date():
    output = _evaluate(
        accounts_agm_held=True,
        accounts_agm_held_verified=True,
        accounts_financial_year=2026,
        financial_statements_financial_year=2026,
        **_financial_year_fact(),
        last_agm_date=date(2026, 3, 31),
        financial_statements_laid_date=None,
        financial_statements_filed=False,
    )
    finding = next(flag for flag in output.flags if flag.rule_id == "ACC-002")
    assert finding.detail["section_190_trigger_kind"] == "DATE_ACCOUNTS_LAID_BEFORE_AGM"
    assert finding.detail["section_190_trigger_date"] is None
    assert finding.detail["section_190_deadline_candidate"] is None
    assert finding.state is RuleState.UNKNOWN
    assert finding.score_impact == 0


def test_acc002_uses_verified_accounts_laid_date_and_marks_late_filing_as_candidate():
    evidence = {
        key: {
            "verification_status": "VERIFIED",
            "source_reference": f"document://{key}",
        }
        for key in (
            "financial_statements_filed",
            "financial_statements_laid_date",
            "financial_statements_filed_date",
            "financial_statements_financial_year",
        )
    }
    output = _evaluate(
        accounts_agm_held=True,
        accounts_agm_held_verified=True,
        accounts_financial_year=2026,
        financial_statements_financial_year=2026,
        financial_statements_filed=True,
        financial_statements_laid_date=date(2026, 3, 31),
        financial_statements_laid_date_verified=True,
        financial_statements_laid_date_evidence_ref="agm-minutes://2026",
        financial_statements_filed_date=date(2026, 5, 15),
        financial_statements_filed_date_verified=True,
        financial_statements_filed_date_evidence_ref="rjsc-receipt://2026",
        verified_fact_keys=frozenset(evidence),
        verified_fact_context=evidence,
    )
    finding = next(flag for flag in output.flags if flag.rule_id == "ACC-002")
    assert finding.detail["section_190_trigger_kind"] == "DATE_ACCOUNTS_LAID_BEFORE_AGM"
    assert finding.detail["section_190_trigger_date"] == "2026-03-31"
    assert finding.detail["section_190_deadline_candidate"] == "2026-04-30"
    assert finding.detail["potential_late_filing_candidate"] is True
    assert finding.state is RuleState.UNKNOWN
    assert finding.score_impact == 0
