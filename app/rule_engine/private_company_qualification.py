"""Non-scoring private-company qualification checks.

These checks assess the constitutional conditions in Companies Act 1994
section 2(1)(q) separately from the minimum-member incorporation requirement
in section 5 and the later shortfall consequence in section 222. They are
candidate legal-review outputs, not statutory breach or scoring decisions.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class QualificationState(str, Enum):
    SATISFIED_CANDIDATE = "SATISFIED_CANDIDATE"
    NOT_SATISFIED_CANDIDATE = "NOT_SATISFIED_CANDIDATE"
    UNKNOWN = "UNKNOWN"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class IncorporationMembershipState(str, Enum):
    SATISFIED_CANDIDATE = "SATISFIED_CANDIDATE"
    NOT_SATISFIED_CANDIDATE = "NOT_SATISFIED_CANDIDATE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class PrivateCompanyEvidence:
    company_type: str | None
    company_type_verified: bool
    company_type_evidence_ref: str | None
    is_private_subsidiary_of_public_company: bool | None
    subsidiary_status_verified: bool
    subsidiary_status_evidence_ref: str | None
    articles_transfer_restriction: bool | None
    transfer_restriction_verified: bool
    transfer_restriction_evidence_ref: str | None
    articles_member_limit_50: bool | None
    member_limit_verified: bool
    member_limit_evidence_ref: str | None
    total_current_members: int | None
    total_members_verified: bool
    total_members_evidence_ref: str | None
    excluded_employee_members: int | None
    excluded_members_verified: bool
    excluded_members_evidence_ref: str | None
    articles_prohibit_public_invitation: bool | None
    public_invitation_clause_verified: bool
    public_invitation_clause_evidence_ref: str | None


@dataclass(frozen=True)
class PrivateCompanyQualification:
    state: QualificationState
    legal_basis: str
    review_required: bool
    reason: str
    counted_members: int | None = None
    evidence_references: tuple[str, ...] = ()


def assess_private_company_qualification(
    evidence: PrivateCompanyEvidence,
) -> PrivateCompanyQualification:
    """Assess only the three s.2(1)(q) constitutional limbs and 50-member cap."""
    # Dataclass annotations do not validate runtime/API payloads. Reject malformed
    # truthy strings, numbers and other values before they can influence a legal
    # qualification result. The Articles limbs and subsidiary status are tri-state.
    strict_boolean_fields = (
        evidence.company_type_verified,
        evidence.subsidiary_status_verified,
        evidence.transfer_restriction_verified,
        evidence.member_limit_verified,
        evidence.total_members_verified,
        evidence.excluded_members_verified,
        evidence.public_invitation_clause_verified,
    )
    tri_state_boolean_fields = (
        evidence.is_private_subsidiary_of_public_company,
        evidence.articles_transfer_restriction,
        evidence.articles_member_limit_50,
        evidence.articles_prohibit_public_invitation,
    )
    if (
        not isinstance(evidence.company_type, str)
        or any(type(value) is not bool for value in strict_boolean_fields)
        or any(value is not None and type(value) is not bool for value in tri_state_boolean_fields)
    ):
        return PrivateCompanyQualification(
            QualificationState.UNKNOWN,
            "Companies Act 1994, section 2(1)(q)",
            True,
            "Company classification, verification flags or Articles facts contain malformed types; legal qualification cannot be assessed.",
        )

    if (
        not evidence.company_type_verified
        or not evidence.company_type_evidence_ref
        or not evidence.company_type
    ):
        return PrivateCompanyQualification(
            QualificationState.UNKNOWN,
            "Companies Act 1994, section 2(1)(q)",
            True,
            "The registered company type has not been verified from an RJSC source.",
        )

    company_type = (evidence.company_type or "").strip().upper()
    if company_type not in {"PRIVATE_LIMITED", "PRIVATE_COMPANY"}:
        return PrivateCompanyQualification(
            QualificationState.OUT_OF_SCOPE,
            "Companies Act 1994, section 2(1)(q)",
            True,
            "The verified entity type is not a private company; apply the correct company-type rules.",
            evidence_references=(evidence.company_type_evidence_ref,),
        )

    if (
        evidence.is_private_subsidiary_of_public_company is None
        or not evidence.subsidiary_status_verified
        or not evidence.subsidiary_status_evidence_ref
    ):
        return PrivateCompanyQualification(
            QualificationState.UNKNOWN,
            "Companies Act 1994, sections 2(1)(p)-(q) and 90(1)",
            True,
            "Private-subsidiary status has not been verified; do not apply the ordinary private-company path.",
            evidence_references=(evidence.company_type_evidence_ref,),
        )

    required = (
        (evidence.articles_transfer_restriction, evidence.transfer_restriction_verified, evidence.transfer_restriction_evidence_ref),
        (evidence.articles_member_limit_50, evidence.member_limit_verified, evidence.member_limit_evidence_ref),
        (evidence.articles_prohibit_public_invitation, evidence.public_invitation_clause_verified, evidence.public_invitation_clause_evidence_ref),
        (evidence.total_current_members is not None, evidence.total_members_verified, evidence.total_members_evidence_ref),
        (evidence.excluded_employee_members is not None, evidence.excluded_members_verified, evidence.excluded_members_evidence_ref),
    )
    if any(value is None or not verified or not reference for value, verified, reference in required):
        return PrivateCompanyQualification(
            QualificationState.UNKNOWN,
            "Companies Act 1994, section 2(1)(q)",
            True,
            "One or more s.2(1)(q) Articles clauses or member-count facts lack verified source evidence.",
            evidence_references=tuple(
                ref for ref in (
                    evidence.company_type_evidence_ref,
                    evidence.subsidiary_status_evidence_ref,
                    evidence.transfer_restriction_evidence_ref,
                    evidence.member_limit_evidence_ref,
                    evidence.total_members_evidence_ref,
                    evidence.excluded_members_evidence_ref,
                    evidence.public_invitation_clause_evidence_ref,
                ) if ref
            ),
        )

    assert evidence.total_current_members is not None
    assert evidence.excluded_employee_members is not None
    # bool is a subclass of int in Python. Reject it explicitly: otherwise a
    # malformed API payload such as true/false could be counted as 1/0 members.
    if (
        isinstance(evidence.total_current_members, bool)
        or not isinstance(evidence.total_current_members, int)
        or isinstance(evidence.excluded_employee_members, bool)
        or not isinstance(evidence.excluded_employee_members, int)
        or evidence.total_current_members < 0
        or evidence.excluded_employee_members < 0
        or evidence.excluded_employee_members > evidence.total_current_members
    ):
        return PrivateCompanyQualification(
            QualificationState.UNKNOWN,
            "Companies Act 1994, section 2(1)(q)(ii)",
            True,
            "The member-count reconciliation is internally inconsistent; do not calculate the statutory cap.",
        )

    counted_members = evidence.total_current_members - evidence.excluded_employee_members
    failed_limb = (
        evidence.articles_transfer_restriction is False
        or evidence.articles_member_limit_50 is False
        or evidence.articles_prohibit_public_invitation is False
        or counted_members > 50
    )
    refs = tuple(
        ref for ref in (
            evidence.company_type_evidence_ref,
            evidence.subsidiary_status_evidence_ref,
            evidence.transfer_restriction_evidence_ref,
            evidence.member_limit_evidence_ref,
            evidence.total_members_evidence_ref,
            evidence.excluded_members_evidence_ref,
            evidence.public_invitation_clause_evidence_ref,
        ) if ref
    )
    if failed_limb:
        return PrivateCompanyQualification(
            QualificationState.NOT_SATISFIED_CANDIDATE,
            "Companies Act 1994, section 2(1)(q)(i)-(iii)",
            True,
            "At least one private-company constitutional limb or the adjusted 50-member ceiling is not satisfied. Counsel must assess the legal consequence and any cure; this is not an automatic reclassification or penalty.",
            counted_members=counted_members,
            evidence_references=refs,
        )

    return PrivateCompanyQualification(
        QualificationState.SATISFIED_CANDIDATE,
        "Companies Act 1994, section 2(1)(q)(i)-(iii)",
        True,
        (
            "The three Articles restrictions and adjusted member ceiling are supported by verified records. "
            "This remains a candidate status pending counsel review. "
            + (
                "The entity is also a private subsidiary of a public company, so the s.90(1) three-director threshold must be applied. "
                if evidence.is_private_subsidiary_of_public_company
                else ""
            )
        ),
        counted_members=counted_members,
        evidence_references=refs,
    )


def assess_initial_private_membership(
    member_count_at_incorporation: int | None,
    verified: bool,
    evidence_ref: str | None,
) -> IncorporationMembershipState:
    """Section 5 incorporation minimum; distinct from section 222 later shortfall."""
    if (
        not verified
        or not evidence_ref
        or member_count_at_incorporation is None
        or isinstance(member_count_at_incorporation, bool)
        or not isinstance(member_count_at_incorporation, int)
    ):
        return IncorporationMembershipState.UNKNOWN
    if member_count_at_incorporation < 0:
        return IncorporationMembershipState.UNKNOWN
    return (
        IncorporationMembershipState.SATISFIED_CANDIDATE
        if member_count_at_incorporation >= 2
        else IncorporationMembershipState.NOT_SATISFIED_CANDIDATE
    )
