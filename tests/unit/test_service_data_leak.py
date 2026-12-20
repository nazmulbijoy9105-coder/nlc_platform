from datetime import date

import pytest

from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState
from app.services.company_service import CompanyService


@pytest.mark.asyncio
async def test_unverified_zero_director_records_do_not_trigger_inc003_and_agm_unknown(
    db, db_user
):
    company_service = CompanyService(db)
    company = await company_service.create_company(
        registration_number="TEST-NO-AGM-01",
        company_name="No AGM Co",
        company_type="PRIVATE_LIMITED",
        incorporation_date=date(2020, 1, 1),
        financial_year_end=date(2020, 12, 31),
    )

    # The company_type intake value alone is insufficient for RJSC evaluation.
    # Establish the section 2(1)(t) classification through the production
    # service path, with a real persisted reviewer FK and explicit evidence refs.
    await company_service.record_private_company_classification(
        company.id,
        articles_share_transfer_restriction_verified=True,
        articles_public_invitation_prohibition_verified=True,
        member_limit_verified=True,
        employee_members_excluded=True,
        joint_holders_counted_once=True,
        one_person_company_excluded_verified=True,
        formation_by_two_or_more_persons_verified=True,
        member_count=2,
        articles_evidence_ref="test-evidence://articles/private-company-classification",
        member_register_evidence_ref="test-evidence://register-of-members/private-company-classification",
        company_registration_evidence_ref="test-evidence://rjsc/incorporation/private-company-classification",
        reviewed_by=db_user.id,
    )

    profile_dict = await company_service.build_company_profile(company.id)
    assert profile_dict is not None
    profile = CompanyProfile(**profile_dict)

    # Classification is verified, but an empty AGM collection and absent
    # history-verification record must remain UNKNOWN rather than imply zero AGMs.
    assert profile.private_company_classification_review_required is True
    assert profile.private_company_classification_verified is True
    assert profile.agm_history_verified is False
    assert profile.agm_count is None  # Unverified AGM history must remain UNKNOWN.

    output = NLCRuleEngine().evaluate(profile, today=date(2026, 10, 1))
    flag_ids = [flag.rule_id for flag in output.flags]

    # An empty NLC director-record collection is not RJSC-verified evidence
    # that the company legally has zero directors.
    assert profile.current_director_count == 0
    assert profile.directors_verified is False
    assert "INC-003" not in flag_ids
    assert "ESC-003" not in flag_ids

    agm_flags = [flag for flag in output.flags if flag.rule_id == "AGM-001"]
    assert len(agm_flags) == 1, "AGM-001 should be emitted exactly once"
    assert agm_flags[0].state == RuleState.UNKNOWN
    assert agm_flags[0].eval_state == "UNKNOWN"
    assert agm_flags[0].score_impact == 0
