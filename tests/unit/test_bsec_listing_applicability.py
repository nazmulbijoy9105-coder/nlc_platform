from datetime import date

from app.rule_engine.engine import NLCRuleEngine


def test_private_company_does_not_receive_bsec_code_findings_when_unlisted():
    profile = {
        "company_id": "BSEC-PRIVATE-1",
        "company_name": "Private Test Ltd",
        "company_type": "PRIVATE_LIMITED",
        "verified_fact_keys": frozenset({"company_type"}),
        "bsec_listed": False,
    }
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(
        __import__("app.rule_engine.engine", fromlist=["CompanyProfile"]).CompanyProfile(
            **profile
        )
    )
    assert not any(flag.rule_id.startswith("BSEC-") for flag in output.flags)


def test_private_company_positive_listing_fact_remains_out_of_rjsc_scope():
    from app.rule_engine.engine import CompanyProfile

    profile = CompanyProfile(
        company_id="BSEC-PRIVATE-2",
        company_name="Private Test Ltd",
        company_type="PRIVATE_LIMITED",
        verified_fact_keys=frozenset({"company_type"}),
        bsec_listed=True,
    )
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    assert not any(flag.rule_id.startswith("BSEC-") for flag in output.flags)


def test_public_company_listing_status_does_not_expand_rjsc_only_scope():
    from app.rule_engine.engine import CompanyProfile

    profile = CompanyProfile(
        company_id="BSEC-PUBLIC-1",
        company_name="Public Test Ltd",
        company_type="PUBLIC_LIMITED",
        verified_fact_keys=frozenset({"company_type"}),
        bsec_listed=None,
    )
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    assert not any(flag.rule_id.startswith("BSEC-") for flag in output.flags)
