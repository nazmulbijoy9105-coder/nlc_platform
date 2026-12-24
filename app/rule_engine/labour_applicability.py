"""Non-scoring Labour Act worker-scope classifier.

The classifier is deliberately separate from compliance scoring. The Bangladesh
Labour (Amendment) Act 2026 (Act No. 43 of 2026) changed sections 2(49)(b) and
2(65). A full-time/employee label is not itself the statutory test. Establishment
coverage and written responsibility under section 2(49)(b) must be verified.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class LabourEstablishmentScope(str, Enum):
    COVERED = "COVERED"
    SECTION_1_4_EXCLUDED = "SECTION_1_4_EXCLUDED"
    EPZ = "EPZ"
    UNKNOWN = "UNKNOWN"


class LabourEmploymentClass(str, Enum):
    APPRENTICE = "APPRENTICE"
    SUBSTITUTE = "SUBSTITUTE"
    CASUAL = "CASUAL"
    TEMPORARY = "TEMPORARY"
    PROBATIONER = "PROBATIONER"
    PERMANENT = "PERMANENT"
    SEASONAL = "SEASONAL"
    UNKNOWN = "UNKNOWN"


class ServiceBookApplicability(str, Enum):
    APPLIES = "APPLIES"
    EXEMPT_UNDER_SECTION_6_9 = "EXEMPT_UNDER_SECTION_6_9"
    UNKNOWN = "UNKNOWN"


_SERVICE_BOOK_EXEMPT_CLASSES = frozenset({
    LabourEmploymentClass.APPRENTICE,
    LabourEmploymentClass.SUBSTITUTE,
    LabourEmploymentClass.CASUAL,
})


def service_book_applicability(
    employment_class: LabourEmploymentClass,
) -> ServiceBookApplicability:
    """Apply the express section 6(9) exclusions; never guess an unknown class."""
    if employment_class is LabourEmploymentClass.UNKNOWN:
        return ServiceBookApplicability.UNKNOWN
    if employment_class in _SERVICE_BOOK_EXEMPT_CLASSES:
        return ServiceBookApplicability.EXEMPT_UNDER_SECTION_6_9
    return ServiceBookApplicability.APPLIES


class LabourWorkerStatus(str, Enum):
    WORKER = "WORKER"
    EXCLUDED_UNDER_SECTION_2_49_B = "EXCLUDED_UNDER_SECTION_2_49_B"
    NOT_WITHIN_SECTION_2_65_WORK_DESCRIPTION = "NOT_WITHIN_SECTION_2_65_WORK_DESCRIPTION"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    EPZ_SEPARATE_REGIME = "EPZ_SEPARATE_REGIME"
    UNKNOWN = "UNKNOWN"


SECTION_2_49_B_RESPONSIBILITIES = frozenset({
    "MANAGER",
    "CHIEF_EXECUTIVE",
    "MANAGEMENT",
    "ADMINISTRATIVE",
    "SUPERVISORY",
})

SECTION_2_65_WORK_CATEGORIES = frozenset({
    "SKILLED",
    "UNSKILLED",
    "MANUAL",
    "TECHNICAL",
    "BUSINESS_DEVELOPMENT",
    "CLERICAL",
})


@dataclass(frozen=True)
class LabourWorkerClassification:
    status: LabourWorkerStatus
    legal_basis: str
    review_required: bool
    reason: str
    evidence_references: tuple[str, ...] = ()


@dataclass(frozen=True)
class LabourWorkerEvidence:
    establishment_scope: LabourEstablishmentScope
    establishment_scope_verified: bool
    establishment_scope_evidence_ref: str | None
    work_for_wages_verified: bool | None
    work_category: str | None
    work_category_verified: bool
    employment_evidence_ref: str | None
    written_section_2_49_b_responsibility_verified: bool | None
    written_responsibility_type: str | None
    written_responsibility_evidence_ref: str | None


def classify_labour_worker(evidence: LabourWorkerEvidence) -> LabourWorkerClassification:
    """Classify only when the establishment and individual evidence are verified.

    This function does not decide whether the establishment is covered, whether
    an appointment/delegation is legally sufficient, or whether a person has
    actually exercised the written responsibility. Those are evidence-review
    tasks. It never converts missing evidence into a non-worker conclusion.
    """
    if (
        evidence.establishment_scope is None
        or evidence.establishment_scope is LabourEstablishmentScope.UNKNOWN
        or not evidence.establishment_scope_verified
        or not evidence.establishment_scope_evidence_ref
    ):
        return LabourWorkerClassification(
            LabourWorkerStatus.UNKNOWN,
            "Labour Act 2006, sections 1(3)-(4), 2(65); Act No. 43 of 2026",
            True,
            "Establishment coverage/exclusion has not been verified from an authoritative establishment record.",
        )

    if evidence.establishment_scope is LabourEstablishmentScope.EPZ:
        return LabourWorkerClassification(
            LabourWorkerStatus.EPZ_SEPARATE_REGIME,
            "Bangladesh EPZ Labour Act 2019; Labour Act 2006 section 1(4)",
            True,
            "EPZ establishments require a separate EPZ Labour Act applicability analysis; do not apply the ordinary Labour Act worker rule by default.",
            (evidence.establishment_scope_evidence_ref,),
        )

    if evidence.establishment_scope is LabourEstablishmentScope.SECTION_1_4_EXCLUDED:
        return LabourWorkerClassification(
            LabourWorkerStatus.OUT_OF_SCOPE,
            "Labour Act 2006, section 1(4)",
            True,
            "The establishment is recorded as falling within a section 1(4) exclusion; the exact exclusion and any chapter-specific carve-outs require counsel review.",
            (evidence.establishment_scope_evidence_ref,),
        )

    if not evidence.employment_evidence_ref:
        return LabourWorkerClassification(
            LabourWorkerStatus.UNKNOWN,
            "Labour Act 2006, section 2(65), as substituted by Act No. 43 of 2026",
            True,
            "No authenticated individual employment record is linked to the asserted wage/work facts.",
            (evidence.establishment_scope_evidence_ref,),
        )

    if evidence.work_for_wages_verified is None or not evidence.work_category_verified:
        return LabourWorkerClassification(
            LabourWorkerStatus.UNKNOWN,
            "Labour Act 2006, section 2(65), as substituted by Act No. 43 of 2026",
            True,
            "Employment for wages and the actual work category are not both verified.",
            tuple(
                ref for ref in (
                    evidence.establishment_scope_evidence_ref,
                    evidence.employment_evidence_ref,
                ) if ref
            ),
        )

    if evidence.work_for_wages_verified is False:
        return LabourWorkerClassification(
            LabourWorkerStatus.NOT_WITHIN_SECTION_2_65_WORK_DESCRIPTION,
            "Labour Act 2006, section 2(65), as substituted by Act No. 43 of 2026",
            True,
            "The verified record does not establish work for wages or money; this is a classification result, not a determination that no other employment law applies.",
            tuple(
                ref for ref in (
                    evidence.establishment_scope_evidence_ref,
                    evidence.employment_evidence_ref,
                ) if ref
            ),
        )

    category = (evidence.work_category or "").strip().upper()
    if category not in SECTION_2_65_WORK_CATEGORIES:
        return LabourWorkerClassification(
            LabourWorkerStatus.UNKNOWN,
            "Labour Act 2006, section 2(65), as substituted by Act No. 43 of 2026",
            True,
            "The recorded work category is not one of the verified section 2(65) categories; do not infer status from job title alone.",
            tuple(
                ref for ref in (
                    evidence.establishment_scope_evidence_ref,
                    evidence.employment_evidence_ref,
                ) if ref
            ),
        )

    written_responsibility = evidence.written_section_2_49_b_responsibility_verified
    if (
        written_responsibility is None
        or not evidence.written_responsibility_evidence_ref
    ):
        return LabourWorkerClassification(
            LabourWorkerStatus.UNKNOWN,
            "Labour Act 2006, sections 2(49)(b) and 2(65), as substituted by Act No. 43 of 2026",
            True,
            "The existence or absence of a written section 2(49)(b) responsibility instrument has not been verified against an authenticated personnel/delegation record. A title such as 'manager' is not a substitute for that evidence.",
            tuple(
                ref for ref in (
                    evidence.establishment_scope_evidence_ref,
                    evidence.employment_evidence_ref,
                    evidence.written_responsibility_evidence_ref,
                ) if ref
            ),
        )

    if written_responsibility is True:
        responsibility_type = (evidence.written_responsibility_type or "").strip().upper()
        if responsibility_type not in SECTION_2_49_B_RESPONSIBILITIES:
            return LabourWorkerClassification(
                LabourWorkerStatus.UNKNOWN,
                "Labour Act 2006, sections 2(49)(b) and 2(65), as substituted by Act No. 43 of 2026",
                True,
                "A section 2(49)(b) exclusion is asserted but its written instrument and statutory responsibility category are not verified.",
                tuple(
                    ref for ref in (
                        evidence.establishment_scope_evidence_ref,
                        evidence.employment_evidence_ref,
                    ) if ref
                ),
            )
        return LabourWorkerClassification(
            LabourWorkerStatus.EXCLUDED_UNDER_SECTION_2_49_B,
            "Labour Act 2006, sections 2(49)(b) and 2(65), as substituted by Act No. 43 of 2026",
            True,
            "A written instrument assigning a listed section 2(49)(b) responsibility is recorded. Counsel must verify the instrument's authenticity, scope and legal sufficiency before excluding the individual from worker obligations.",
            tuple(
                ref for ref in (
                    evidence.establishment_scope_evidence_ref,
                    evidence.employment_evidence_ref,
                    evidence.written_responsibility_evidence_ref,
                ) if ref
            ),
        )

    return LabourWorkerClassification(
        LabourWorkerStatus.WORKER,
        "Labour Act 2006, section 2(65), as substituted by section 4 of Bangladesh Labour (Amendment) Act 2026 (Act No. 43 of 2026)",
        True,
        "The person performs verified section 2(65) work for wages in a covered establishment, and no written section 2(49)(b) responsibility exclusion is verified. This is a candidate classification pending independent counsel review.",
        tuple(
            ref for ref in (
                evidence.establishment_scope_evidence_ref,
                evidence.employment_evidence_ref,
            ) if ref
        ),
    )
