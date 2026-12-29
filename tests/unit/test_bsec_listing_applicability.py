from datetime import date

from app.rule_engine.engine import (
    CompanyProfile,
    NLCRuleEngine,
    RuleState,
    Severity,
)


def test_private_company_does_not_receive_bsec_code_findings_when_unlisted():
    profile = CompanyProfile(
        company_id="BSEC-PRIVATE-1",
        company_name="Private Test Ltd",
        company_type="PRIVATE_LIMITED",
        verified_fact_keys=frozenset({"company_type"}),
        bsec_listed=False,
    )
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    assert not any(flag.rule_id.startswith("BSEC-") for flag in output.flags)


def test_private_company_listing_assertion_never_enters_out_of_scope_bsec_rules():
    profile = CompanyProfile(
        company_id="BSEC-PRIVATE-2",
        company_name="Private Test Ltd",
        company_type="PRIVATE_LIMITED",
        verified_fact_keys=frozenset({"company_type"}),
        bsec_listed=True,
    )
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    assert not any(flag.rule_id.startswith("BSEC-") for flag in output.flags)


def test_public_company_is_rejected_from_private_limited_product_evaluation():
    profile = CompanyProfile(
        company_id="BSEC-PUBLIC-1",
        company_name="Public Test Ltd",
        company_type="PUBLIC_LIMITED",
        verified_fact_keys=frozenset({"company_type"}),
        bsec_listed=None,
    )
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    assert output.flags == []
    assert output.score_breakdown.final_score is None
