from app.rule_engine.private_company_qualification import (
    IncorporationMembershipState,
    PrivateCompanyEvidence,
    QualificationState,
    assess_initial_private_membership,
    assess_private_company_qualification,
)


def _evidence(**overrides):
    values = {
        "company_type": "PRIVATE_LIMITED",
        "company_type_verified": True,
        "company_type_evidence_ref": "rjsc://company-type",
        "is_private_subsidiary_of_public_company": False,
        "subsidiary_status_verified": True,
        "subsidiary_status_evidence_ref": "rjsc://subsidiary-status",
        "articles_transfer_restriction": True,
        "transfer_restriction_verified": True,
        "transfer_restriction_evidence_ref": "articles://transfer-restriction",
        "articles_member_limit_50": True,
        "member_limit_verified": True,
        "member_limit_evidence_ref": "articles://member-cap",
        "total_current_members": 51,
        "total_members_verified": True,
        "total_members_evidence_ref": "register://members",
        "excluded_employee_members": 1,
        "excluded_members_verified": True,
        "excluded_members_evidence_ref": "hr-register://member-employees",
        "articles_prohibit_public_invitation": True,
        "public_invitation_clause_verified": True,
        "public_invitation_clause_evidence_ref": "articles://no-public-invitation",
    }
    values.update(overrides)
    return PrivateCompanyEvidence(**values)


def test_private_company_member_cap_excludes_verified_employee_members():
    result = assess_private_company_qualification(_evidence())
    assert result.state is QualificationState.SATISFIED_CANDIDATE
    assert result.counted_members == 50
    assert result.review_required is True


def test_private_subsidiary_of_public_company_keeps_private_limb_check_and_s90_director_rule():
    result = assess_private_company_qualification(_evidence(
        is_private_subsidiary_of_public_company=True,
    ))
    assert result.state is QualificationState.SATISFIED_CANDIDATE
    assert "s.90(1)" in result.reason


def test_unknown_private_subsidiary_status_does_not_assume_ordinary_private_company():
    result = assess_private_company_qualification(_evidence(
        subsidiary_status_verified=False,
        subsidiary_status_evidence_ref=None,
    ))
    assert result.state is QualificationState.UNKNOWN


def test_private_company_more_than_fifty_counted_members_is_review_candidate():
    result = assess_private_company_qualification(_evidence(excluded_employee_members=0))
    assert result.state is QualificationState.NOT_SATISFIED_CANDIDATE
    assert result.counted_members == 51
    assert result.review_required is True


def test_missing_articles_restriction_is_not_inferred_from_private_label():
    result = assess_private_company_qualification(_evidence(articles_transfer_restriction=False))
    assert result.state is QualificationState.NOT_SATISFIED_CANDIDATE


def test_unverified_articles_or_member_evidence_remains_unknown():
    result = assess_private_company_qualification(_evidence(
        member_limit_verified=False,
    ))
    assert result.state is QualificationState.UNKNOWN
    assert result.counted_members is None


def test_inconsistent_member_exclusion_count_remains_unknown():
    result = assess_private_company_qualification(_evidence(
        total_current_members=3,
        excluded_employee_members=4,
    ))
    assert result.state is QualificationState.UNKNOWN


def test_missing_company_type_value_is_unknown_even_if_verification_flag_is_true():
    result = assess_private_company_qualification(_evidence(company_type=None))
    assert result.state is QualificationState.UNKNOWN


def test_non_private_company_is_out_of_scope():
    result = assess_private_company_qualification(_evidence(company_type="PUBLIC_LIMITED"))
    assert result.state is QualificationState.OUT_OF_SCOPE


def test_initial_private_membership_is_separate_from_later_section_222_shortfall():
    assert assess_initial_private_membership(2, True, "rjsc://incorporation-members") is IncorporationMembershipState.SATISFIED_CANDIDATE
    assert assess_initial_private_membership(1, True, "rjsc://incorporation-members") is IncorporationMembershipState.NOT_SATISFIED_CANDIDATE
    assert assess_initial_private_membership(None, False, None) is IncorporationMembershipState.UNKNOWN



def test_boolean_member_counts_are_rejected_instead_of_counted_as_integers():
    assert assess_private_company_qualification(_evidence(
        total_current_members=True,
    )).state is QualificationState.UNKNOWN
    assert assess_private_company_qualification(_evidence(
        excluded_employee_members=False,
    )).state is QualificationState.UNKNOWN


def test_boolean_initial_member_count_is_unknown_not_a_statutory_shortfall():
    assert assess_initial_private_membership(
        True, True, "rjsc://incorporation-members"
    ) is IncorporationMembershipState.UNKNOWN



def test_malformed_articles_boolean_is_unknown_not_satisfied():
    result = assess_private_company_qualification(_evidence(
        articles_transfer_restriction="false",
    ))
    assert result.state is QualificationState.UNKNOWN
    assert result.counted_members is None


def test_malformed_verification_flag_is_unknown_not_trusted():
    result = assess_private_company_qualification(_evidence(
        total_members_verified="true",
    ))
    assert result.state is QualificationState.UNKNOWN
    assert result.counted_members is None


def test_malformed_subsidiary_status_type_is_unknown():
    result = assess_private_company_qualification(_evidence(
        is_private_subsidiary_of_public_company="false",
    ))
    assert result.state is QualificationState.UNKNOWN


def test_non_string_company_type_is_unknown_instead_of_raising():
    result = assess_private_company_qualification(_evidence(company_type=123))
    assert result.state is QualificationState.UNKNOWN
