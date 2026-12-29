"""Regression tests for the private-limited-only NLC product boundary."""

import asyncio
import inspect
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import CheckConstraint

from app.api.companies import (
    CompanyCreateRequest,
    PrivateCompanyClassificationReviewRequest,
    PrivateCompanyClassificationRevocationRequest,
)
from app.models.company import Company
from app.models.enums import CompanyType
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine
from app.services.company_service import CompanyService
from canonical_architecture.private_limited_applicability import (
    PRIVATE_LIMITED_RULE_APPLICABILITY,
    is_private_limited_rule_assessment_eligible,
    private_limited_rule_applicability,
)


def _request_payload(**overrides):
    payload = {
        "company_name": "Example Private Limited",
        "registration_number": "C-12345",
        "incorporation_date": date(2020, 1, 1),
        "registered_address": "Dhaka, Bangladesh",
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize(
    "company_type",
    ["PUBLIC_LIMITED", "ONE_PERSON", "FOREIGN_BRANCH", None],
)
def test_create_api_rejects_every_explicit_non_private_type(company_type):
    with pytest.raises(ValidationError):
        CompanyCreateRequest(**_request_payload(company_type=company_type))


def test_create_api_defaults_only_an_omitted_type_to_private_limited():
    request = CompanyCreateRequest(**_request_payload())
    assert request.company_type is CompanyType.PRIVATE_LIMITED


def test_create_api_accepts_explicit_private_limited_type():
    request = CompanyCreateRequest(**_request_payload(company_type="PRIVATE_LIMITED"))
    assert request.company_type is CompanyType.PRIVATE_LIMITED


@pytest.mark.parametrize(
    "company_type",
    [CompanyType.PUBLIC_LIMITED, CompanyType.ONE_PERSON, CompanyType.FOREIGN_BRANCH],
)
def test_service_rejects_non_private_company_creation(company_type):
    service = object.__new__(CompanyService)
    with pytest.raises(ValueError, match="only PRIVATE_LIMITED"):
        asyncio.run(
            service.create_company(
                registration_number="C-12345",
                company_name="Example Company",
                company_type=company_type,
                incorporation_date=date(2020, 1, 1),
                financial_year_end=date(2020, 12, 31),
            )
        )


@pytest.mark.parametrize("company_type", ["PUBLIC_LIMITED", "ONE_PERSON", "FOREIGN_BRANCH"])
def test_engine_rejects_non_private_profiles_before_rules_scores_and_rescue(company_type):
    output = NLCRuleEngine(today=date(2026, 12, 19)).evaluate(
        CompanyProfile(
            company_id="out-of-scope-company",
            company_name="Out of Scope Company",
            company_type=company_type,
        )
    )
    assert output.flags == []
    assert output.rescue_sequence == []
    assert output.score_breakdown.override_reason == "COMPANY_TYPE_OUT_OF_SCOPE"


def test_private_company_classification_request_requires_all_statutory_criteria():
    valid = {
        "articles_share_transfer_restriction_verified": True,
        "articles_public_invitation_prohibition_verified": True,
        "member_limit_verified": True,
        "employee_members_excluded": True,
        "joint_holders_counted_once": True,
        "one_person_company_excluded_verified": True,
        "formation_by_two_or_more_persons_verified": True,
        "member_count": 12,
        "articles_evidence_ref": "rjsc-articles-version-2026",
        "member_register_evidence_ref": "verified-register-of-members-2026",
        "company_registration_evidence_ref": "rjsc-incorporation-certificate-2026",
    }
    request = PrivateCompanyClassificationReviewRequest(**valid)
    assert request.member_count == 12

    for field in (
        "articles_share_transfer_restriction_verified",
        "articles_public_invitation_prohibition_verified",
        "member_limit_verified",
        "employee_members_excluded",
        "joint_holders_counted_once",
        "one_person_company_excluded_verified",
        "formation_by_two_or_more_persons_verified",
    ):
        invalid = {**valid, field: False}
        with pytest.raises(ValidationError):
            PrivateCompanyClassificationReviewRequest(**invalid)

    with pytest.raises(ValidationError):
        PrivateCompanyClassificationReviewRequest(**{**valid, "member_count": 51})


def test_engine_withholds_assessment_until_statutory_private_company_classification_is_verified():
    output = NLCRuleEngine(today=date(2026, 12, 19)).evaluate(
        CompanyProfile(
            company_id="unverified-private-company",
            company_name="Example Private Limited",
            company_type="PRIVATE_LIMITED",
            private_company_classification_review_required=True,
            private_company_classification_verified=False,
        )
    )
    assert output.flags == []
    assert output.rescue_sequence == []
    assert output.score_breakdown.override_reason == "PRIVATE_COMPANY_CLASSIFICATION_UNVERIFIED"


def test_engine_allows_verified_classification_to_reach_separate_rule_and_release_gates():
    output = NLCRuleEngine(today=date(2026, 12, 19)).evaluate(
        CompanyProfile(
            company_id="verified-private-company",
            company_name="Example Private Limited",
            company_type="PRIVATE_LIMITED",
            private_company_classification_review_required=True,
            private_company_classification_verified=True,
        )
    )
    assert output.score_breakdown.override_reason != "PRIVATE_COMPANY_CLASSIFICATION_UNVERIFIED"


def test_unreviewed_private_company_rule_cannot_generate_rescue_steps():
    from app.rule_engine.engine import ComplianceFlag, RevenueTier, RuleState, Severity

    engine = NLCRuleEngine(today=date(2026, 12, 19))
    company = CompanyProfile(
        company_id="private-company",
        company_name="Example Private Limited",
        private_company_classification_review_required=True,
        private_company_classification_verified=True,
    )
    flag = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="UNREVIEWED_APPLICABILITY",
        severity=Severity.RED,
        score_impact=20,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="Candidate only",
        statutory_basis="Companies Act 1994",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        detail={"private_limited_applicability": {"assessment_eligible": False}},
    )
    score = engine._calculate_score([], company)
    assert engine._generate_rescue_sequence(company, [flag], score) == []


def test_service_classification_review_rejects_incomplete_criteria_before_database_access():
    service = object.__new__(CompanyService)
    with pytest.raises(ValueError, match="all section 2\\(1\\)\\(t\\) criteria"):
        asyncio.run(
            service.record_private_company_classification(
                __import__("uuid").uuid4(),
                articles_share_transfer_restriction_verified=True,
                articles_public_invitation_prohibition_verified=True,
                member_limit_verified=True,
                employee_members_excluded=False,
                joint_holders_counted_once=True,
                one_person_company_excluded_verified=True,
                formation_by_two_or_more_persons_verified=True,
                member_count=10,
                articles_evidence_ref="articles-evidence",
                member_register_evidence_ref="members-evidence",
                company_registration_evidence_ref="rjsc-certificate",
                reviewed_by=__import__("uuid").uuid4(),
            )
        )


def test_classification_revocation_requires_a_reason():
    with pytest.raises(ValidationError):
        PrivateCompanyClassificationRevocationRequest(reason="too short")
    request = PrivateCompanyClassificationRevocationRequest(
        reason="Articles amended; re-review required before further assessment."
    )
    assert request.reason.startswith("Articles amended")


def test_shareholder_and_transfer_changes_invalidate_private_company_classification():
    from app.services.people_service import ShareholderService, ShareTransferService

    for method in (
        ShareholderService.add_shareholder,
        ShareholderService.update_holding,
        ShareTransferService.record_transfer,
    ):
        assert "_invalidate_private_company_classification" in inspect.getsource(method)


def test_classification_revocation_clears_every_verified_criterion():
    source = inspect.getsource(CompanyService.revoke_private_company_classification)
    for field in (
        "private_company_share_transfer_restriction_verified = False",
        "private_company_public_invitation_prohibition_verified = False",
        "private_company_member_limit_verified = False",
        "private_company_employee_exclusion_verified = False",
        "private_company_joint_holders_counted_once_verified = False",
        "private_company_opc_exclusion_verified = False",
        "private_company_formation_minimum_verified = False",
        "private_company_classification_verified_at = None",
        "private_company_classification_verified_by = None",
    ):
        assert field in source


def test_company_table_has_database_private_only_check_constraint():
    constraints = {
        constraint.name: constraint
        for constraint in Company.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert "ck_companies_private_limited_only" in constraints
    assert "PRIVATE_LIMITED" in str(constraints["ck_companies_private_limited_only"].sqltext)


def test_company_reads_and_dashboards_filter_to_private_limited():
    list_source = inspect.getsource(CompanyService.list_companies)
    relation_source = inspect.getsource(CompanyService.get_with_relations)
    registration_source = inspect.getsource(CompanyService.get_by_registration_number)
    for source in (list_source, relation_source, registration_source):
        assert "Company.company_type == CompanyType.PRIVATE_LIMITED" in source


def test_risk_and_deadline_dashboards_exclude_non_private_companies():
    for method_name in (
        "get_risk_distribution",
        "get_upcoming_deadlines",
        "get_upcoming_deadlines_for_system",
    ):
        source = inspect.getsource(getattr(CompanyService, method_name))
        assert "PRIVATE_LIMITED" in source


def test_rescue_service_keeps_an_independent_private_only_guard():
    from app.services.rescue_service import RescueService

    source = inspect.getsource(RescueService)
    assert "PRIVATE_LIMITED" in source


def test_0147_migration_preflights_existing_rows_without_mutating_them():
    migration = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/0147_private_limited_company_boundary.py"
    ).read_text(encoding="utf-8")
    assert "SELECT count(*) FROM public.companies" in migration
    assert "company_type::text <> 'PRIVATE_LIMITED'" in migration
    assert "op.create_check_constraint" in migration
    assert "private_company_share_transfer_restriction_verified" in migration
    assert "private_company_public_invitation_prohibition_verified" in migration
    assert "private_company_member_count BETWEEN 1 AND 50" in migration
    assert "private_company_employee_exclusion_verified" in migration
    assert "private_company_joint_holders_counted_once_verified" in migration
    assert "private_company_opc_exclusion_verified" in migration
    assert "private_company_formation_minimum_verified" in migration
    assert "private_company_classification_verified_by" in migration
    assert "Do not delete or relabel them" in migration
    assert "DELETE FROM" not in migration
    assert "UPDATE public.companies" not in migration


def test_all_85_rules_require_independent_private_company_applicability_review():
    assert len(PRIVATE_LIMITED_RULE_APPLICABILITY) == 85
    assert all(
        row["assessment_eligible"] is False
        for row in PRIVATE_LIMITED_RULE_APPLICABILITY.values()
    )
    assert all(
        row["private_limited_applicability_status"] in {
            "UNASSESSED",
            "OUT_OF_RJSC_SCOPE",
        }
        for row in PRIVATE_LIMITED_RULE_APPLICABILITY.values()
    )
    assert is_private_limited_rule_assessment_eligible("AGM-001") is False
    assert private_limited_rule_applicability("UNKNOWN-999")["assessment_eligible"] is False


def test_all_85_private_applicability_rows_link_candidate_facts_and_evidence_without_approval():
    import json

    root = Path(__file__).resolve().parents[2]
    applicability = json.loads(
        (root / "canonical_architecture/private_limited_applicability_v1.json")
        .read_text(encoding="utf-8")
    )
    workpack = json.loads(
        (root / "docs/legal/85_rule_source_and_evidence_workpack_v1.json")
        .read_text(encoding="utf-8")
    )
    workpack_by_id = {row["rule_id"]: row for row in workpack["rules"]}
    assert len(applicability["rules"]) == 85
    assert set(row["rule_id"] for row in applicability["rules"]) == set(workpack_by_id)

    for row in applicability["rules"]:
        source = workpack_by_id[row["rule_id"]]
        expected_facts = sorted({
            item["fact_key"]
            for item in source["applicability"]["required_facts"]
            if item.get("fact_key")
        })
        contract = source["evidence_contract"]
        expected_evidence = sorted(set(
            contract.get("positive_evidence_candidates", [])
            + contract.get("negative_evidence_candidates", [])
            + [
                item["evidence_type"]
                for item in contract.get("evidence_roles", [])
                if item.get("evidence_type")
            ]
        ))
        assert row["applicability_conditions"] == expected_facts, row["rule_id"]
        assert row["evidence_requirements"] == expected_evidence, row["rule_id"]
        assert row["candidate_mapping_status"] == "CANDIDATE_ONLY_NOT_VERIFIED"
        assert row["candidate_mapping_source"] == (
            "docs/legal/85_rule_source_and_evidence_workpack_v1.json"
        )
        assert row["assessment_eligible"] is False
        assert row["private_limited_applicability_status"] in {
            "UNASSESSED", "OUT_OF_RJSC_SCOPE"
        }


def test_private_company_classification_register_uses_statutory_criteria_not_label():
    from canonical_architecture.private_limited_applicability import _REGISTRY_PATH
    import json

    payload = json.loads(_REGISTRY_PATH.read_text(encoding="utf-8"))
    criteria = " ".join(payload["classification_authority"]["criteria"]).lower()
    assert "articles" in criteria
    assert "transfer" in criteria
    assert "prohibit" in criteria
    assert "50" in criteria
    assert "joint holders" in criteria
    assert "section 5" in criteria
    assert "user-selected" in payload["classification_authority"]["warning"]
    assert "one person company" in payload["classification_authority"]["warning"].lower()
