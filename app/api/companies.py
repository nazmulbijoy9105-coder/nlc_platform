"""
app/api/companies.py - Companies Router
NEUM LEX COUNSEL
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import structlog
import app.rule_engine.engine as engine_module
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.entitlement import require_entitlement
from app.core.legal_gate_messages import COMPLIANCE_RISK_AGGREGATES_WITHHELD
from app.compliance.live_rule_coverage import load_live_rule_coverage
from canonical_architecture.coverage_report import CoverageInvariantError
from app.core.dependencies import (
    Pagination,
    get_current_user,
    get_db_for_user,
    require_company_access,
    require_roles,
)
from app.models.charges import CompanyCharge
from app.models.compliance import ComplianceEvaluationRun
from app.models.company import Company, CompanyUserAccess
from app.models.domain_event import DomainEventOutbox
from app.models.enums import CompanyStatus, CompanyType, RevenueTier, RiskBand, UserRole
from app.models.infrastructure import RegisteredOfficeHistory
from app.models.user import User
from app.rule_engine.engine import (
    AUTHORIZED_BLACK_OVERRIDE_RULE_IDS,
    SCORE_DEDUCTION_RULE_IDS,
    legal_score_is_released as engine_legal_score_is_released,
)
from app.services.company_service import CompanyService
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
from canonical_architecture.rjsc_scope import is_rjsc_rule_in_scope
from app.services.domain_events import DomainEventType, publish_domain_event
from app.services.compliance_service import ComplianceService
from app.services.notification_service import ActivityService
from app.services.pdf_report_service import PDFReportService


def _legal_score_is_released() -> bool:
    """Delegate to the canonical engine release predicate, including registry parity."""
    return engine_legal_score_is_released()

logger = structlog.get_logger(__name__)


def _require_legal_dashboard_release(*, deadlines: bool = False) -> None:
    """Gate risk aggregates; deadline dashboards read only persisted tenant events.

    An empty calendar must never be interpreted as evidence that no obligation
    exists. New deadline writes have their own source, owner-release and fact
    verification gates.
    """
    if not deadlines and not _legal_score_is_released():
        raise HTTPException(
            status_code=503,
            detail=(
                COMPLIANCE_RISK_AGGREGATES_WITHHELD
            ),
        )

router = APIRouter()


class CompanyCreateRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=255)
    registration_number: str = Field(min_length=3, max_length=50)
    incorporation_date: date
    registered_address: str = Field(min_length=5, max_length=500)
    company_type: CompanyType = Field(default=CompanyType.PRIVATE_LIMITED)

    @model_validator(mode="before")
    @classmethod
    def reject_non_private_company_types(cls, values):
        # Omission keeps the product's PRIVATE_LIMITED default. An explicit
        # value is an assertion, not proof, and every other type is rejected.
        if isinstance(values, dict) and "company_type" in values:
            supplied_type = values["company_type"]
            if supplied_type not in (CompanyType.PRIVATE_LIMITED, CompanyType.PRIVATE_LIMITED.value):
                raise ValueError("NLC accepts only PRIVATE_LIMITED companies; ONE_PERSON is a separate statutory category.")
        return values
    financial_year_end: date | None = None
    revenue_tier: RevenueTier | None = None
    assigned_staff_id: uuid.UUID | None = None
    trade_license_obtained: bool = False
    trade_license_expiry: date | None = None
    tax_return_filed_for_current_fy: bool = False
    advance_tax_q1_paid: bool = False
    advance_tax_q2_paid: bool = False
    advance_tax_q3_paid: bool = False
    advance_tax_q4_paid: bool = False
    tds_deposited_up_to_date: bool = True
    last_tds_deposit_date: date | None = None
    last_vat_return_filed: date | None = None
    vat_annual_return_filed_for_fy: bool = False
    minimum_tax_paid: bool = True
    tax_clearance_obtained: bool = False
    tax_return_deadline_extended: bool = False
    any_director_disqualified: bool = False
    penalty_notices_received: int = 0
    penalty_notices_resolved: int = 0
    # None means manufacturing applicability has not been established.
    is_manufacturing: bool | None = None


class PrivateCompanyClassificationReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    articles_share_transfer_restriction_verified: bool
    articles_public_invitation_prohibition_verified: bool
    member_limit_verified: bool
    employee_members_excluded: bool
    joint_holders_counted_once: bool
    one_person_company_excluded_verified: bool
    formation_by_two_or_more_persons_verified: bool
    member_count: int = Field(ge=1, le=50)
    articles_evidence_ref: str = Field(min_length=5, max_length=2000)
    member_register_evidence_ref: str = Field(min_length=5, max_length=2000)
    company_registration_evidence_ref: str = Field(min_length=5, max_length=2000)

    @model_validator(mode="after")
    def require_all_statutory_criteria(self):
        confirmations = (
            self.articles_share_transfer_restriction_verified,
            self.articles_public_invitation_prohibition_verified,
            self.member_limit_verified,
            self.employee_members_excluded,
            self.joint_holders_counted_once,
            self.one_person_company_excluded_verified,
            self.formation_by_two_or_more_persons_verified,
        )
        if any(value is not True for value in confirmations):
            raise ValueError(
                "All Companies Act section 2(1)(t) criteria must be independently verified."
            )
        return self


class PrivateCompanyClassificationResponse(BaseModel):
    company_id: str
    classification_status: str
    verified_at: str
    evidence_refs: dict[str, str]


class PrivateCompanyClassificationRevocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=20, max_length=4000)


class CompanyUpdateRequest(BaseModel):
    company_name: str | None = Field(None, min_length=2, max_length=255)
    registered_address: str | None = None
    financial_year_end: date | None = None
    revenue_tier: RevenueTier | None = None
    assigned_staff_id: uuid.UUID | None = None
    internal_notes: str | None = None
    trade_license_obtained: bool | None = None
    trade_license_expiry: date | None = None
    tax_return_filed_for_current_fy: bool | None = None
    last_tax_return_filed: date | None = None
    advance_tax_q1_paid: bool | None = None
    advance_tax_q2_paid: bool | None = None
    advance_tax_q3_paid: bool | None = None
    advance_tax_q4_paid: bool | None = None
    tds_deposited_up_to_date: bool | None = None
    last_tds_deposit_date: date | None = None
    last_vat_return_filed: date | None = None
    vat_annual_return_filed_for_fy: bool | None = None
    minimum_tax_paid: bool | None = None
    tax_clearance_obtained: bool | None = None
    tax_return_deadline_extended: bool | None = None
    any_director_disqualified: bool | None = None
    disqualification_details: list[str] | None = None
    penalty_notices_received: int | None = None
    penalty_notices_resolved: int | None = None
    # Explicit null resets the fact to UNKNOWN.
    is_manufacturing: bool | None = None




class CompanyChargeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    creation_date: date
    charge_type: str = Field(min_length=1, max_length=100)
    amount_bdt: Decimal = Field(ge=0, max_digits=20, decimal_places=2)
    charge_holder: str = Field(min_length=1, max_length=500)
    charge_reference: str | None = Field(default=None, max_length=255)
    # These are client-reported values only. They remain UNKNOWN to the engine
    # until a legal reviewer records evidence and verification provenance.
    form_xviii_filed: bool | None = None
    form_xviii_filed_date: date | None = None
    registrable_under_s159: bool | None = None
    satisfied: bool | None = None
    satisfaction_date: date | None = None
    satisfaction_filed: bool | None = None
    satisfaction_filed_date: date | None = None


class CompanyChargeVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def reject_null_verification_flags(cls, values):
        if isinstance(values, dict):
            verification_flags = (
                "creation_date_verified",
                "form_xviii_filing_status_verified",
                "registrability_verified",
                "satisfaction_verified",
                "satisfaction_filing_status_verified",
            )
            if any(field in values and values[field] is None for field in verification_flags):
                raise ValueError("Verification flags must be true or false, not null.")
        return values

    creation_date_verified: bool | None = None
    creation_date_evidence_ref: str | None = Field(default=None, max_length=2000)
    form_xviii_filed: bool | None = None
    form_xviii_filed_date: date | None = None
    form_xviii_filing_status_verified: bool | None = None
    form_xviii_filing_evidence_ref: str | None = Field(default=None, max_length=2000)
    registrable_under_s159: bool | None = None
    registrability_verified: bool | None = None
    registrability_evidence_ref: str | None = Field(default=None, max_length=2000)
    satisfied: bool | None = None
    satisfaction_date: date | None = None
    satisfaction_verified: bool | None = None
    satisfaction_evidence_ref: str | None = Field(default=None, max_length=2000)
    satisfaction_filed: bool | None = None
    satisfaction_filed_date: date | None = None
    satisfaction_filing_status_verified: bool | None = None
    satisfaction_filing_evidence_ref: str | None = Field(default=None, max_length=2000)


class CompanyChargeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID
    creation_date: date
    charge_type: str
    amount_bdt: Decimal
    charge_holder: str
    charge_reference: str | None
    form_xviii_filed: bool | None
    form_xviii_filed_date: date | None
    registrable_under_s159: bool | None
    satisfied: bool | None
    satisfaction_date: date | None
    satisfaction_filed: bool | None
    satisfaction_filed_date: date | None
    creation_date_verified: bool
    form_xviii_filing_status_verified: bool
    registrability_verified: bool
    satisfaction_verified: bool
    satisfaction_filing_status_verified: bool
    creation_date_evidence_ref: str | None
    creation_date_verified_at: datetime | None
    creation_date_verified_by: uuid.UUID | None
    form_xviii_filing_evidence_ref: str | None
    form_xviii_verified_at: datetime | None
    form_xviii_verified_by: uuid.UUID | None
    registrability_evidence_ref: str | None
    registrability_verified_at: datetime | None
    registrability_verified_by: uuid.UUID | None
    satisfaction_evidence_ref: str | None
    satisfaction_verified_at: datetime | None
    satisfaction_verified_by: uuid.UUID | None
    satisfaction_filing_evidence_ref: str | None
    satisfaction_filing_verified_at: datetime | None
    satisfaction_filing_verified_by: uuid.UUID | None


class FlagResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=5, max_length=1000)
    resolution_document_id: uuid.UUID | None = None


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    registration_number: str
    incorporation_date: str
    compliance_score: int | None
    band: str | None
    evaluation_status: str = "NOT_EVALUATED"
    legal_evaluation_status: str = "NOT_EVALUATED"
    score_label: str = "Screening score"
    screening_only: bool = True
    legal_advice: bool = False
    disclaimer: str = "Screening output only — not legal advice, a legal opinion or a compliance certificate."
    last_evaluated_at: str | None
    director_count: int = 0
    violation_count: int = 0
    company_type: str | None = None
    private_company_classification_verified: bool = False
    private_company_classification_verified_at: str | None = None
    company_status: str | None = None
    financial_year_end: date | None = None
    registered_address: str | None = None
    revenue_tier: str | None = None
    is_fdi_registered: bool | None = None
    is_dormant: bool | None = None
    created_at: str | None = None
    active_flags: int = 0
    black_flags: int = 0
    red_flags: int = 0
    yellow_flags: int = 0
    trade_license_obtained: bool | None = None
    trade_license_expiry: str | None = None
    tax_return_filed_for_current_fy: bool | None = None
    advance_tax_q1_paid: bool | None = None
    advance_tax_q2_paid: bool | None = None
    advance_tax_q3_paid: bool | None = None
    advance_tax_q4_paid: bool | None = None
    any_director_disqualified: bool | None = None
    penalty_notices_received: int | None = None
    penalty_notices_resolved: int | None = None
    is_manufacturing: bool | None = None


class ComplianceSummaryResponse(BaseModel):
    company_id: str
    company_name: str
    current_score: int | None
    pre_override_score: int | None = None  # Issue 4: underlying score before BLACK override
    risk_band: str | None
    active_flags: int
    pending_review_flags: int = 0
    informational_flags: list[dict] = Field(default_factory=list)
    black_flags: int
    red_flags: int
    yellow_flags: int
    last_evaluated_at: str | None
    evaluation_triggered: bool = False
    evaluation_run_id: str | None = None
    evaluation_hash: str | None = None
    evaluation_run_status: str | None = None
    evaluation_status: str = "NOT_EVALUATED"
    legal_evaluation_status: str = "NOT_EVALUATED"
    evaluation_calculated_at: str | None = None
    engine_version: str | None = None
    ilrmf_version: str | None = None
    scoring_spec_version: str | None = None
    score_label: str = "Screening score"
    screening_only: bool = True
    legal_advice: bool = False
    release_scope: str = "SCREENED_PRIVATE_BETA"
    disclaimer: str = "Screening output only — not legal advice, a legal opinion or a compliance certificate."


class FlagResponse(BaseModel):
    flag_id: str
    rule_id: str
    rule_name: str
    severity: str
    score_impact: int
    status: str
    legal_review_status: str
    is_black_override: bool
    triggered_at: str
    resolved_at: str | None
    resolution_note: str | None
    screening_only: bool = True
    legal_advice: bool = False
    disclaimer: str = "Finding is a screening prompt only — not legal advice or a legal conclusion."


class ScoreHistoryEntry(BaseModel):
    snapshot_month: str
    score: int | None
    risk_band: str
    active_flags: int
    black_flags: int
    red_flags: int
    yellow_flags: int
    snapshot_date: str
    evaluation_status: str = "NOT_EVALUATED"
    score_label: str = "Historical screening score"
    screening_only: bool = True
    legal_advice: bool = False
    disclaimer: str = "Historical screening output only — not legal advice or a compliance certificate."


class MessageResponse(BaseModel):
    message: str
    success: bool = True


def _filter_rjsc_active_flags(flags, conflicted_rule_ids):
    """Suppress out-of-scope, unclassified and identity-conflicted active rows."""
    from app.services.compliance_service import _has_unresolved_catalogue_binding

    conflicted = set(conflicted_rule_ids or ())
    return [
        flag for flag in flags
        if is_rjsc_rule_in_scope(str(getattr(flag, "rule_id", "")))
        and flag.rule_id not in conflicted
        and not _has_unresolved_catalogue_binding(flag)
    ]


def _flag_to_response(flag) -> FlagResponse:
    evaluation_state = getattr(flag, "evaluation_state", "UNKNOWN")
    evaluation_state = getattr(evaluation_state, "value", evaluation_state)
    flag_status = getattr(flag, "flag_status", None)
    flag_status = getattr(flag_status, "value", flag_status)
    detail = getattr(flag, "detail", None)
    identity_binding_conflict = (
        isinstance(detail, dict)
        and detail.get("rule_catalogue_binding") in {
            "CATALOGUE_ENTRY_MISSING",
            "RULE_INACTIVE",
            "STATUTORY_BASIS_MISMATCH",
        }
    )
    score_eligible = (
        not identity_binding_conflict
        and _legal_score_is_released()
        and is_rjsc_rule_in_scope(flag.rule_id)
        and flag.rule_id in SCORE_DEDUCTION_RULE_IDS
        and evaluation_state == "VIOLATION"
        and flag_status == "ACTIVE"
        and getattr(flag, "resolved_date", None) is None
    )
    legally_verified = (
        is_rjsc_rule_in_scope(str(flag.rule_id))
        and flag.rule_id in engine_module.VERIFIED_RULE_IDS
    )
    severity = getattr(flag.severity, "value", flag.severity)
    return FlagResponse(
        flag_id=str(flag.id),
        rule_id=flag.rule_id,
        rule_name=(
            (getattr(flag, "description", flag.flag_code) or flag.flag_code)
            if legally_verified
            else (
                "Candidate product-risk signal — pending source verification and product-owner legal disposition: "
                + (getattr(flag, "description", flag.flag_code) or flag.flag_code)
            )
        ),
        severity=str(severity) if score_eligible else "NOT_EVALUATED",
        score_impact=int(flag.score_impact or 0) if score_eligible else 0,
        status=flag.flag_status.value if hasattr(flag.flag_status, "value") else str(flag.flag_status),
        legal_review_status="LEGALLY_VERIFIED" if legally_verified else "NOT_LEGALLY_VERIFIED",
        is_black_override=(
            score_eligible
            and bool(getattr(flag, "is_black_override", False))
            and flag.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
        ),
        triggered_at=flag.triggered_date.isoformat() if flag.triggered_date else "",
        resolved_at=flag.resolved_date.isoformat() if getattr(flag, "resolved_date", None) else None,
        resolution_note=getattr(flag, "resolution_notes", None),
    )


def _score_history_to_response(item: dict) -> ScoreHistoryEntry:
    source_band = getattr(item["risk_band"], "value", item["risk_band"])
    run_status = str(item.get("evaluation_status") or "NOT_RELEASED")
    released = (
        _legal_score_is_released()
        and run_status == "COMPLETED"
        and source_band != "NOT_EVALUATED"
        and item.get("score") is not None
    )
    response_status = (
        "EVALUATED" if released
        else "PENDING" if run_status in {"PENDING", "IN_PROGRESS"}
        else "FAILED" if run_status == "FAILED"
        else "NOT_EVALUATED"
    )
    return ScoreHistoryEntry(
        snapshot_month=item["month"],
        score=item["score"] if released else None,
        risk_band=str(source_band) if released else "NOT_EVALUATED",
        active_flags=item["active_flags"] if released else 0,
        black_flags=item["black_flags"] if released else 0,
        red_flags=item.get("red_flags", 0) if released else 0,
        yellow_flags=item.get("yellow_flags", 0) if released else 0,
        snapshot_date=item["calculated_at"],
        evaluation_status=response_status,
    )


async def _financial_access_ids(
    db: AsyncSession,
    current_user: User,
    company_ids: list[uuid.UUID],
) -> set[uuid.UUID]:
    if current_user.role in (UserRole.SUPER_ADMIN, UserRole.ADMIN_STAFF):
        return set(company_ids)
    if not company_ids:
        return set()
    result = await db.execute(
        select(CompanyUserAccess.company_id).where(
            CompanyUserAccess.user_id == current_user.id,
            CompanyUserAccess.company_id.in_(company_ids),
            CompanyUserAccess.is_active.is_(True),
            CompanyUserAccess.can_view_financials.is_(True),
        )
    )
    return set(result.scalars().all())


def _evaluation_run_is_current(company, evaluation_run) -> bool:
    """A cached score is current only when it matches the latest completed run."""
    if not _legal_score_is_released() or evaluation_run is None:
        return False
    run_status = str(getattr(evaluation_run, "evaluation_status", "") or "")
    run_band = getattr(
        getattr(evaluation_run, "risk_band", None),
        "value",
        getattr(evaluation_run, "risk_band", None),
    )
    company_band = getattr(
        getattr(company, "current_risk_band", None),
        "value",
        getattr(company, "current_risk_band", None),
    )
    from app.compliance.evaluation_integrity import evaluation_run_integrity_problems
    from app.rule_engine.engine import RULE_ENGINE_VERSION, SCORING_SPEC_VERSION

    score_snapshot = getattr(evaluation_run, "score_breakdown_snapshot", None)
    return bool(
        not evaluation_run_integrity_problems(evaluation_run)
        and run_status == "COMPLETED"
        and evaluation_run.score is not None
        and run_band != "NOT_EVALUATED"
        and getattr(evaluation_run, "engine_version", None) == RULE_ENGINE_VERSION
        and isinstance(score_snapshot, dict)
        and score_snapshot.get("scoring_spec_version") == SCORING_SPEC_VERSION
        and score_snapshot.get("score_reconciles") is True
        and score_snapshot.get("final_score") == evaluation_run.score
        and company.last_evaluated_at is not None
        and company.last_evaluated_at == evaluation_run.calculated_at
        and getattr(company, "updated_at", None) is not None
        and company.updated_at <= company.last_evaluated_at
        and company.current_compliance_score == evaluation_run.score
        and company_band == run_band
    )


def _company_evaluation_status(company, evaluation_run) -> str:
    if evaluation_run is None:
        return "NOT_EVALUATED"
    run_status = str(getattr(evaluation_run, "evaluation_status", "") or "")
    if run_status in {"PENDING", "IN_PROGRESS"}:
        return "PENDING"
    if run_status == "FAILED":
        return "FAILED"
    if run_status == "COMPLETED":
        if not _legal_score_is_released():
            return "NOT_EVALUATED"
        return "EVALUATED" if _evaluation_run_is_current(company, evaluation_run) else "STALE"
    return "NOT_EVALUATED"


def _evaluation_run_response_status(company, evaluation_run) -> str | None:
    """Expose release/currentness state, never raw COMPLETED as a released score."""
    if evaluation_run is None:
        return None
    if not _legal_score_is_released():
        return "NOT_RELEASED"
    run_status = str(getattr(evaluation_run, "evaluation_status", "") or "")
    if run_status == "COMPLETED" and not _evaluation_run_is_current(company, evaluation_run):
        return "STALE"
    return run_status or "NOT_EVALUATED"


def _company_to_response(
    company,
    *,
    can_view_financials: bool = True,
    evaluation_run=None,
) -> CompanyResponse:
    director_count = 0
    if hasattr(company, "directors") and company.directors is not None:
        director_count = len(company.directors)
    score_is_current = _evaluation_run_is_current(company, evaluation_run)
    evaluation_status = _company_evaluation_status(company, evaluation_run)
    from app.services.compliance_service import _has_unresolved_catalogue_binding
    rjsc_flags = [
        flag for flag in (getattr(company, "compliance_flags", None) or [])
        if is_rjsc_rule_in_scope(str(getattr(flag, "rule_id", "")))
        and not _has_unresolved_catalogue_binding(flag)
    ]
    active_rjsc_flags = [
        flag for flag in rjsc_flags
        if str(getattr(flag, "flag_status", getattr(flag, "status", "")))
        in ("ACTIVE", "FlagStatus.ACTIVE")
    ]
    violation_count = len(active_rjsc_flags) if score_is_current else 0

    def _s(val):
        if val is None:
            return None
        return str(val.value if hasattr(val, "value") else val)

    risk_band = _s(company.current_risk_band) if score_is_current else "NOT_EVALUATED"
    compliance_score = company.current_compliance_score if score_is_current else None

    return CompanyResponse(
        id=str(company.id),
        name=company.company_name,
        registration_number=company.registration_number,
        incorporation_date=company.incorporation_date.isoformat() if company.incorporation_date else None,  # type: ignore
        compliance_score=compliance_score,
        band=risk_band,
        evaluation_status=evaluation_status,
        legal_evaluation_status=(
            (getattr(evaluation_run, "score_breakdown_snapshot", None) or {}).get(
                "legal_evaluation_status",
                "RELEASED" if score_is_current else "NOT_EVALUATED",
            )
            if isinstance(getattr(evaluation_run, "score_breakdown_snapshot", None), dict)
            else "RELEASED" if score_is_current else "NOT_EVALUATED"
        ),
        last_evaluated_at=(
            getattr(company, "last_evaluated_at", None).isoformat()
            if getattr(company, "last_evaluated_at", None) else None
        ),
        director_count=director_count,
        violation_count=violation_count,
        company_type=_s(getattr(company, "company_type", None)),
        private_company_classification_verified=bool(
            getattr(company, "private_company_share_transfer_restriction_verified", False) is True
            and getattr(company, "private_company_share_transfer_restriction_evidence_ref", None)
            and getattr(company, "private_company_public_invitation_prohibition_verified", False) is True
            and getattr(company, "private_company_public_invitation_prohibition_evidence_ref", None)
            and getattr(company, "private_company_member_limit_verified", False) is True
            and getattr(company, "private_company_employee_exclusion_verified", False) is True
            and getattr(company, "private_company_joint_holders_counted_once_verified", False) is True
            and getattr(company, "private_company_opc_exclusion_verified", False) is True
            and getattr(company, "private_company_formation_minimum_verified", False) is True
            and getattr(company, "private_company_opc_exclusion_evidence_ref", None)
            and getattr(company, "private_company_member_count", None) is not None
            and 1 <= getattr(company, "private_company_member_count", 0) <= 50
            and getattr(company, "private_company_member_limit_evidence_ref", None)
            and getattr(company, "private_company_classification_verified_at", None) is not None
            and getattr(company, "private_company_classification_verified_by", None) is not None
        ),
        private_company_classification_verified_at=(
            company.private_company_classification_verified_at.isoformat()
            if getattr(company, "private_company_classification_verified_at", None)
            else None
        ),
        company_status=_s(getattr(company, "company_status", None)),
        financial_year_end=company.financial_year_end.isoformat() if getattr(company, "financial_year_end", None) else None,
        registered_address=getattr(company, "registered_address", None),
        revenue_tier=_s(getattr(company, "revenue_tier", None)) if can_view_financials else None,
        is_fdi_registered=getattr(company, "is_fdi_registered", None),
        is_dormant=getattr(company, "is_dormant", None),
        created_at=company.created_at.isoformat() if getattr(company, "created_at", None) else None,
        active_flags=len(active_rjsc_flags) if score_is_current else 0,
        black_flags=sum(1 for flag in active_rjsc_flags if str(getattr(flag, "severity", "")) in ("BLACK", "Severity.BLACK")) if score_is_current else 0,
        red_flags=sum(1 for flag in active_rjsc_flags if str(getattr(flag, "severity", "")) in ("RED", "Severity.RED")) if score_is_current else 0,
        yellow_flags=sum(1 for flag in active_rjsc_flags if str(getattr(flag, "severity", "")) in ("YELLOW", "Severity.YELLOW")) if score_is_current else 0,
        is_manufacturing=getattr(company, "is_manufacturing", None),
        tax_return_filed_for_current_fy=(
            getattr(company, "tax_return_filed_for_current_fy", None)
            if can_view_financials else None
        ),
        advance_tax_q1_paid=getattr(company, "advance_tax_q1_paid", None) if can_view_financials else None,
        advance_tax_q2_paid=getattr(company, "advance_tax_q2_paid", None) if can_view_financials else None,
        advance_tax_q3_paid=getattr(company, "advance_tax_q3_paid", None) if can_view_financials else None,
        advance_tax_q4_paid=getattr(company, "advance_tax_q4_paid", None) if can_view_financials else None,
        any_director_disqualified=getattr(company, "any_director_disqualified", None),
        penalty_notices_received=getattr(company, "penalty_notices_received", None) if can_view_financials else None,
        penalty_notices_resolved=getattr(company, "penalty_notices_resolved", None) if can_view_financials else None,
    )


@router.get("", response_model=list[CompanyResponse], summary="List companies")
async def list_companies(search: str | None = Query(None), risk_band: RiskBand | None = Query(None), company_status: CompanyStatus | None = Query(None), revenue_tier: RevenueTier | None = Query(None), is_dormant: bool | None = Query(None), pagination: Pagination = Depends(), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    if revenue_tier is not None and current_user.role not in (
        UserRole.SUPER_ADMIN, UserRole.ADMIN_STAFF, UserRole.LEGAL_STAFF
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Revenue-tier filtering requires financial-data access.",
        )
    companies, _total = await svc.list_companies(
        search=search,
        risk_band=risk_band if _legal_score_is_released() else None,
        company_status=company_status,
        revenue_tier=revenue_tier,
        is_dormant=is_dormant,
        offset=pagination.offset,
        limit=pagination.page_size,
        user_id=(
            None
            if current_user.role in (
                UserRole.SUPER_ADMIN, UserRole.ADMIN_STAFF
            )
            else current_user.id
        ),
        include_assigned_staff=current_user.role == UserRole.LEGAL_STAFF,
    )
    financial_ids = await _financial_access_ids(
        db, current_user, [company.id for company in companies]
    )
    latest_runs = await ComplianceService(db).get_latest_evaluation_runs(
        [company.id for company in companies]
    )
    return [
        _company_to_response(
            c,
            can_view_financials=c.id in financial_ids,
            evaluation_run=latest_runs.get(c.id),
        )
        for c in companies
    ]


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN"))],
    summary="Create company",
)
async def create_company(
    body: CompanyCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Create a company through the staff-controlled onboarding workflow."""
    if body.assigned_staff_id is not None:
        assigned_staff = await db.get(User, body.assigned_staff_id)
        if assigned_staff is None or assigned_staff.role not in (
            UserRole.ADMIN_STAFF,
            UserRole.LEGAL_STAFF,
            UserRole.SUPER_ADMIN,
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="assigned_staff_id must identify an active staff account.",
            )
        if not assigned_staff.is_active:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="assigned_staff_id must identify an active staff account.",
            )

    service = CompanyService(db, actor_id=current_user.id)
    try:
        company = await service.create_company(
            registration_number=body.registration_number,
            company_name=body.company_name,
            company_type=body.company_type,
            incorporation_date=body.incorporation_date,
            financial_year_end=body.financial_year_end,
            registered_address=body.registered_address,
            assigned_staff_id=body.assigned_staff_id,
            created_by=current_user.id,
            is_manufacturing=body.is_manufacturing,
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company with this registration number already exists.",
        ) from exc

    await ActivityService(db).log(
        action="COMPANY_CREATED",
        resource_type="company",
        resource_id=str(company.id),
        description=f"Created company: {company.company_name}",
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )
    return _company_to_response(company)


@router.get("/{company_id}", response_model=CompanyResponse, dependencies=[Depends(require_company_access("company_id"))], summary="Get company")
async def get_company(company_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    company = await svc.get_with_relations(company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found.")
    financial_ids = await _financial_access_ids(db, current_user, [company.id])
    evaluation_run = await ComplianceService(db).get_latest_evaluation_run(company_id)
    return _company_to_response(
        company,
        can_view_financials=company.id in financial_ids,
        evaluation_run=evaluation_run,
    )


@router.get(
    "/{company_id}/compliance/coverage",
    dependencies=[
        Depends(require_company_access("company_id")),
        Depends(require_entitlement("compliance_package")),
    ],
    summary="Live six-state rule coverage",
)
async def get_company_rule_coverage(
    company_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_for_user),
):
    """Return registered/implemented/active plus explicit run-scoped applicability/evaluation."""
    try:
        return await load_live_rule_coverage(db, company_id)
    except CoverageInvariantError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "RULE_COVERAGE_INVARIANT_FAILURE",
                "message": str(exc),
            },
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live rule coverage could not be collected from the deployed rule engine.",
        ) from exc


@router.get(
    "/{company_id}/activity",
    dependencies=[Depends(require_company_access("company_id"))],
    summary="Company lifecycle activity for the client dashboard",
)
async def get_company_lifecycle_activity(
    company_id: uuid.UUID,
    limit: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Return a tenant-scoped, payload-free lifecycle timeline."""
    result = await db.execute(
        select(DomainEventOutbox)
        .where(DomainEventOutbox.company_id == company_id)
        .order_by(DomainEventOutbox.occurred_at.desc(), DomainEventOutbox.id.desc())
        .limit(limit)
    )
    labels = {
        "company.created": "Company record created",
        "company.director.changed": "Director record changed",
        "company.shareholder.changed": "Shareholder record changed",
        "company.share_transfer.changed": "Share transfer recorded",
        "company.registered_office.changed": "Registered office changed",
        "company.charge.recorded": "Company charge recorded",
        "company.charge.evidence_state_changed": "Company charge evidence reviewed",
        "filing.agm.recorded": "AGM record created",
        "filing.agm.held_recorded": "AGM recorded as held",
        "filing.annual_return.recorded": "Annual return record created",
        "filing.annual_return.filed": "Annual return filing receipt recorded",
        "filing.receipt.recorded": "Filing receipt recorded",
        "evidence.verification.completed": "Evidence verification completed",
        "evidence.document.generated": "Document draft generated",
        "evidence.document.approved": "Document draft approved",
        "evidence.document.released": "Document released",
        "company.fact.asserted": "Company fact recorded",
        "company.fact.verified": "Company fact reviewed",
        "deadline.calendar.generated": "Compliance deadline updated",
    }
    return [
        {
            "event_id": str(event.id),
            "event_type": event.event_type,
            "title": labels.get(event.event_type, "Company record updated"),
            "occurred_at": event.occurred_at.isoformat(),
            "status": (
                "attention_required"
                if event.dead_lettered_at is not None
                else "dispatched"
                if event.processed_at is not None
                else "pending"
            ),
        }
        for event in result.scalars().all()
    ]


@router.patch("/{company_id}", response_model=CompanyResponse, dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN")), Depends(require_company_access("company_id"))], summary="Update company")
async def update_company(company_id: uuid.UUID, body: CompanyUpdateRequest, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    activity = ActivityService(db)
    update_data = body.model_dump(exclude_none=True)
    has_manufacturing_update = "is_manufacturing" in body.model_fields_set
    if not update_data and not has_manufacturing_update:
        raise HTTPException(status_code=400, detail="No fields provided for update.")
    _field_map = {"assigned_officer_id": "assigned_staff_id", "notes": "internal_notes"}
    mapped_data = {}
    for k, v in update_data.items():
        mapped_data[_field_map.get(k, k)] = v
    # Preserve an explicit null: it resets this tri-state fact to UNKNOWN.
    if has_manufacturing_update:
        mapped_data["is_manufacturing"] = body.is_manufacturing
    for _non_model in ("is_fdi_registered", "is_dormant"):
        mapped_data.pop(_non_model, None)
    existing_company = await db.get(Company, company_id)
    previous_registered_address = existing_company.registered_address if existing_company else None
    company = await svc.update_by_id(company_id, **mapped_data)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found.")
    if (
        "registered_address" in mapped_data
        and mapped_data["registered_address"] != previous_registered_address
    ):
        changed_on = date.today()
        await db.execute(
            update(RegisteredOfficeHistory)
            .where(
                RegisteredOfficeHistory.company_id == company_id,
                RegisteredOfficeHistory.is_current.is_(True),
            )
            .values(is_current=False)
        )
        office = RegisteredOfficeHistory(
            company_id=company_id,
            address=mapped_data["registered_address"],
            effective_date=changed_on,
            change_date=changed_on,
            is_current=True,
        )
        db.add(office)
        await db.flush()
        await publish_domain_event(
            db, company_id=company_id,
            event_type=DomainEventType.REGISTERED_OFFICE_CHANGED,
            aggregate_type="registered_office_history", aggregate_id=office.id,
            actor_id=current_user.id,
            payload={"change": "address_updated", "effective_date": changed_on.isoformat(),
                     "rjsc_filing_status": "UNKNOWN"},
        )
    await activity.log(action="COMPANY_UPDATED", resource_type="company", resource_id=str(company_id), description=f"Updated fields: {list(mapped_data.keys())}", ip_address=request.client.host if request.client else None, actor_user_id=current_user.id)
    return _company_to_response(company)


@router.delete("/{company_id}", response_model=MessageResponse, dependencies=[Depends(require_roles("SUPER_ADMIN"))], summary="Soft-delete company")
async def delete_company(company_id: uuid.UUID, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    activity = ActivityService(db)
    company = await svc.get_by_id_or_404(company_id)
    await svc.soft_delete(company_id)
    await activity.log(action="COMPANY_DELETED", resource_type="company", resource_id=str(company_id), description=f"Company soft-deleted: {company.company_name}", ip_address=request.client.host if request.client else None, actor_user_id=current_user.id)
    return MessageResponse(message="Company deactivated.")


@router.post(
    "/{company_id}/private-company-classification",
    response_model=PrivateCompanyClassificationResponse,
    dependencies=[
        Depends(require_roles("LEGAL_STAFF", "SUPER_ADMIN")),
        Depends(require_company_access("company_id")),
    ],
    summary="Verify statutory private-company classification",
)
async def verify_private_company_classification(
    company_id: uuid.UUID,
    body: PrivateCompanyClassificationReviewRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Record reviewer-backed Companies Act section 2(1)(t) evidence."""
    service = CompanyService(db, actor_id=current_user.id)
    try:
        company = await service.record_private_company_classification(
            company_id,
            articles_share_transfer_restriction_verified=body.articles_share_transfer_restriction_verified,
            articles_public_invitation_prohibition_verified=body.articles_public_invitation_prohibition_verified,
            member_limit_verified=body.member_limit_verified,
            employee_members_excluded=body.employee_members_excluded,
            joint_holders_counted_once=body.joint_holders_counted_once,
            one_person_company_excluded_verified=body.one_person_company_excluded_verified,
            formation_by_two_or_more_persons_verified=body.formation_by_two_or_more_persons_verified,
            member_count=body.member_count,
            articles_evidence_ref=body.articles_evidence_ref,
            member_register_evidence_ref=body.member_register_evidence_ref,
            company_registration_evidence_ref=body.company_registration_evidence_ref,
            reviewed_by=current_user.id,
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    await ActivityService(db).log(
        action="PRIVATE_COMPANY_CLASSIFICATION_VERIFIED",
        resource_type="company",
        resource_id=str(company.id),
        description=(
            "Verified Companies Act 1994 section 2(1)(t) private-company criteria "
            "against Articles and the register of members."
        ),
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )
    return PrivateCompanyClassificationResponse(
        company_id=str(company.id),
        classification_status="VERIFIED",
        verified_at=company.private_company_classification_verified_at.isoformat(),
        evidence_refs={
            "articles_share_transfer_restriction": company.private_company_share_transfer_restriction_evidence_ref,
            "articles_public_invitation_prohibition": company.private_company_public_invitation_prohibition_evidence_ref,
            "register_of_members": company.private_company_member_limit_evidence_ref,
            "rjsc_incorporation_and_opc_exclusion": company.private_company_opc_exclusion_evidence_ref,
        },
    )


@router.post(
    "/{company_id}/private-company-classification/revoke",
    dependencies=[
        Depends(require_roles("LEGAL_STAFF", "SUPER_ADMIN")),
        Depends(require_company_access("company_id")),
    ],
    summary="Revoke stale statutory private-company classification",
)
async def revoke_private_company_classification(
    company_id: uuid.UUID,
    body: PrivateCompanyClassificationRevocationRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Revoke classification when Articles or membership evidence changes."""
    service = CompanyService(db, actor_id=current_user.id)
    try:
        company = await service.revoke_private_company_classification(company_id)
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    await ActivityService(db).log(
        action="PRIVATE_COMPANY_CLASSIFICATION_REVOKED",
        resource_type="company",
        resource_id=str(company.id),
        description=f"Revoked section 2(1)(t) classification: {body.reason.strip()}",
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )
    return {
        "company_id": str(company.id),
        "classification_status": "REVIEW_REQUIRED",
        "reason": body.reason.strip(),
    }


@router.get("/{company_id}", response_model=CompanyResponse, dependencies=[Depends(require_company_access("company_id"))], summary="Get company")
async def get_company(company_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    company = await svc.get_with_relations(company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found.")
    financial_ids = await _financial_access_ids(db, current_user, [company.id])
    evaluation_run = await ComplianceService(db).get_latest_evaluation_run(company_id)
    return _company_to_response(
        company,
        can_view_financials=company.id in financial_ids,
        evaluation_run=evaluation_run,
    )


@router.get(
    "/{company_id}/compliance/coverage",
    dependencies=[
        Depends(require_company_access("company_id")),
        Depends(require_entitlement("compliance_package")),
    ],
    summary="Live six-state rule coverage",
)
async def get_company_rule_coverage(
    company_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_for_user),
):
    """Return registered/implemented/active plus explicit run-scoped applicability/evaluation."""
    try:
        return await load_live_rule_coverage(db, company_id)
    except CoverageInvariantError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "RULE_COVERAGE_INVARIANT_FAILURE",
                "message": str(exc),
            },
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live rule coverage could not be collected from the deployed rule engine.",
        ) from exc


@router.get(
    "/{company_id}/activity",
    dependencies=[Depends(require_company_access("company_id"))],
    summary="Company lifecycle activity for the client dashboard",
)
async def get_company_lifecycle_activity(
    company_id: uuid.UUID,
    limit: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Return a tenant-scoped, payload-free lifecycle timeline."""
    result = await db.execute(
        select(DomainEventOutbox)
        .where(DomainEventOutbox.company_id == company_id)
        .order_by(DomainEventOutbox.occurred_at.desc(), DomainEventOutbox.id.desc())
        .limit(limit)
    )
    labels = {
        "company.created": "Company record created",
        "company.director.changed": "Director record changed",
        "company.shareholder.changed": "Shareholder record changed",
        "company.share_transfer.changed": "Share transfer recorded",
        "company.registered_office.changed": "Registered office changed",
        "company.charge.recorded": "Company charge recorded",
        "company.charge.evidence_state_changed": "Company charge evidence reviewed",
        "filing.agm.recorded": "AGM record created",
        "filing.agm.held_recorded": "AGM recorded as held",
        "filing.annual_return.recorded": "Annual return record created",
        "filing.annual_return.filed": "Annual return filing receipt recorded",
        "filing.receipt.recorded": "Filing receipt recorded",
        "evidence.verification.completed": "Evidence verification completed",
        "evidence.document.generated": "Document draft generated",
        "evidence.document.approved": "Document draft approved",
        "evidence.document.released": "Document released",
        "company.fact.asserted": "Company fact recorded",
        "company.fact.verified": "Company fact reviewed",
        "deadline.calendar.generated": "Compliance deadline updated",
    }
    return [
        {
            "event_id": str(event.id),
            "event_type": event.event_type,
            "title": labels.get(event.event_type, "Company record updated"),
            "occurred_at": event.occurred_at.isoformat(),
            "status": (
                "attention_required"
                if event.dead_lettered_at is not None
                else "dispatched"
                if event.processed_at is not None
                else "pending"
            ),
        }
        for event in result.scalars().all()
    ]


@router.patch("/{company_id}", response_model=CompanyResponse, dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN")), Depends(require_company_access("company_id"))], summary="Update company")
async def update_company(company_id: uuid.UUID, body: CompanyUpdateRequest, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    activity = ActivityService(db)
    update_data = body.model_dump(exclude_none=True)
    has_manufacturing_update = "is_manufacturing" in body.model_fields_set
    if not update_data and not has_manufacturing_update:
        raise HTTPException(status_code=400, detail="No fields provided for update.")
    _field_map = {"assigned_officer_id": "assigned_staff_id", "notes": "internal_notes"}
    mapped_data = {}
    for k, v in update_data.items():
        mapped_data[_field_map.get(k, k)] = v
    # Preserve an explicit null: it resets this tri-state fact to UNKNOWN.
    if has_manufacturing_update:
        mapped_data["is_manufacturing"] = body.is_manufacturing
    for _non_model in ("is_fdi_registered", "is_dormant"):
        mapped_data.pop(_non_model, None)
    existing_company = await db.get(Company, company_id)
    previous_registered_address = existing_company.registered_address if existing_company else None
    company = await svc.update_by_id(company_id, **mapped_data)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found.")
    if (
        "registered_address" in mapped_data
        and mapped_data["registered_address"] != previous_registered_address
    ):
        changed_on = date.today()
        await db.execute(
            update(RegisteredOfficeHistory)
            .where(
                RegisteredOfficeHistory.company_id == company_id,
                RegisteredOfficeHistory.is_current.is_(True),
            )
            .values(is_current=False)
        )
        office = RegisteredOfficeHistory(
            company_id=company_id,
            address=mapped_data["registered_address"],
            effective_date=changed_on,
            change_date=changed_on,
            is_current=True,
        )
        db.add(office)
        await db.flush()
        await publish_domain_event(
            db, company_id=company_id,
            event_type=DomainEventType.REGISTERED_OFFICE_CHANGED,
            aggregate_type="registered_office_history", aggregate_id=office.id,
            actor_id=current_user.id,
            payload={"change": "address_updated", "effective_date": changed_on.isoformat(),
                     "rjsc_filing_status": "UNKNOWN"},
        )
    await activity.log(action="COMPANY_UPDATED", resource_type="company", resource_id=str(company_id), description=f"Updated fields: {list(mapped_data.keys())}", ip_address=request.client.host if request.client else None, actor_user_id=current_user.id)
    return _company_to_response(company)


@router.delete("/{company_id}", response_model=MessageResponse, dependencies=[Depends(require_roles("SUPER_ADMIN"))], summary="Soft-delete company")
async def delete_company(company_id: uuid.UUID, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    activity = ActivityService(db)
    company = await svc.get_by_id_or_404(company_id)
    await svc.soft_delete(company_id)
    await activity.log(action="COMPANY_DELETED", resource_type="company", resource_id=str(company_id), description=f"Company soft-deleted: {company.company_name}", ip_address=request.client.host if request.client else None, actor_user_id=current_user.id)
    return MessageResponse(message="Company deactivated.")



@router.post("/{company_id}/evaluate", response_model=ComplianceSummaryResponse, dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF")), Depends(require_company_access("company_id"))], summary="Trigger compliance evaluation")
async def evaluate_company(company_id: uuid.UUID, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    company_svc = CompanyService(db)
    compliance_svc = ComplianceService(db)
    activity = ActivityService(db)
    company = await company_svc.get_by_id_or_404(company_id)
    result = await compliance_svc.evaluate_company(company_id=company_id, trigger_source="API_MANUAL")
    
    await db.refresh(company)
    evaluation_run = await compliance_svc.get_latest_evaluation_run(company_id)
    score_is_current = _evaluation_run_is_current(company, evaluation_run)
    evaluation_status = _company_evaluation_status(company, evaluation_run)
    await activity.log(action="COMPLIANCE_EVALUATED", resource_type="company", resource_id=str(company_id), description=f"Evaluation: Score={result['score']}, Band={result['risk_band']}", ip_address=request.client.host if request.client else None, actor_user_id=current_user.id)
    flag_summary = await compliance_svc.get_flag_summary(company_id)
    return ComplianceSummaryResponse(
        company_id=str(company_id),
        company_name=company.company_name,
        current_score=company.current_compliance_score if score_is_current else None,
        pre_override_score=result.get("raw_total") if score_is_current else None,
        risk_band=(getattr(company.current_risk_band, "value", company.current_risk_band) if score_is_current else "NOT_EVALUATED"),
        active_flags=flag_summary.get("total_active", 0),
        informational_flags=result.get("informational_flags", []),
        black_flags=flag_summary.get("black", 0) if score_is_current else 0,
        red_flags=flag_summary.get("red", 0) if score_is_current else 0,
        yellow_flags=flag_summary.get("yellow", 0) if score_is_current else 0,
        last_evaluated_at=company.last_evaluated_at.isoformat() if company.last_evaluated_at else None,
        evaluation_triggered=True,
        evaluation_run_id=str(evaluation_run.id) if evaluation_run else result.get("evaluation_run_id"),
        evaluation_hash=evaluation_run.score_hash if evaluation_run else result.get("evaluation_hash"),
        evaluation_run_status=_evaluation_run_response_status(company, evaluation_run) or result.get("evaluation_run_status"),
        evaluation_status=evaluation_status,
        legal_evaluation_status=result.get("legal_evaluation_status", "NOT_EVALUATED"),
        evaluation_calculated_at=evaluation_run.calculated_at.isoformat() if evaluation_run else result.get("evaluation_calculated_at"),
        engine_version=evaluation_run.engine_version if evaluation_run else result.get("engine_version"),
        ilrmf_version=(evaluation_run.score_breakdown_snapshot or {}).get("ilrmf_version") if evaluation_run and isinstance(evaluation_run.score_breakdown_snapshot, dict) else result.get("ilrmf_version"),
        scoring_spec_version=(evaluation_run.score_breakdown_snapshot or {}).get("scoring_spec_version") if evaluation_run and isinstance(evaluation_run.score_breakdown_snapshot, dict) else result.get("scoring_spec_version"),
        disclaimer="Product risk indicator only — not legal advice and not a certification.",
    )


@router.get("/{company_id}/compliance", response_model=ComplianceSummaryResponse, dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))], summary="Get compliance state")
async def get_compliance(company_id: uuid.UUID, db: AsyncSession = Depends(get_db_for_user)):
    company_svc = CompanyService(db)
    compliance_svc = ComplianceService(db)
    company = await company_svc.get_by_id_or_404(company_id)
    flag_summary = await compliance_svc.get_flag_summary(company_id)
    evaluation_run = await compliance_svc.get_latest_evaluation_run(company_id)
    score_snapshot = (
        evaluation_run.score_breakdown_snapshot
        if evaluation_run and isinstance(evaluation_run.score_breakdown_snapshot, dict)
        else {}
    )
    score_is_current = _evaluation_run_is_current(company, evaluation_run)
    evaluation_status = _company_evaluation_status(company, evaluation_run)
    risk_band = (
        getattr(company.current_risk_band, "value", company.current_risk_band)
        if score_is_current else "NOT_EVALUATED"
    )
    current_score = company.current_compliance_score if score_is_current else None
    return ComplianceSummaryResponse(
        company_id=str(company_id),
        company_name=company.company_name,
        current_score=current_score,
        pre_override_score=None,
        risk_band=risk_band,
        active_flags=flag_summary.get("total_active", 0),
        pending_review_flags=flag_summary.get("pending_review", 0),
        black_flags=flag_summary.get("black", 0) if score_is_current else 0,
        red_flags=flag_summary.get("red", 0) if score_is_current else 0,
        yellow_flags=flag_summary.get("yellow", 0) if score_is_current else 0,
        last_evaluated_at=company.last_evaluated_at.isoformat() if company.last_evaluated_at else None,
        evaluation_run_id=str(evaluation_run.id) if evaluation_run else None,
        evaluation_hash=evaluation_run.score_hash if evaluation_run else None,
        evaluation_run_status=_evaluation_run_response_status(company, evaluation_run),
        evaluation_status=evaluation_status,
        legal_evaluation_status=score_snapshot.get(
            "legal_evaluation_status",
            "RELEASED" if score_is_current else "NOT_EVALUATED",
        ),
        evaluation_calculated_at=evaluation_run.calculated_at.isoformat() if evaluation_run else None,
        engine_version=evaluation_run.engine_version if evaluation_run else None,
        ilrmf_version=score_snapshot.get("ilrmf_version"),
        scoring_spec_version=score_snapshot.get("scoring_spec_version"),
        disclaimer="Product risk indicator only — not legal advice and not a certification.",
    )


@router.get("/{company_id}/flags", response_model=list[FlagResponse], dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))], summary="Get active flags")
async def get_flags(company_id: uuid.UUID, db: AsyncSession = Depends(get_db_for_user)):
    svc = ComplianceService(db)
    flags = await svc.get_active_flags(company_id)
    # Hide stale active rows whenever their current catalogue identity cannot
    # be bound. They remain auditable in storage but cannot leak as violations.
    from app.services.compliance_service import (
        _catalogue_identity_conflicts,
        _catalogue_identity_query,
    )
    catalogue_rows = list((
        await db.execute(_catalogue_identity_query())
    ).all())
    conflicted_rule_ids = set(_catalogue_identity_conflicts(catalogue_rows))
    return [
        _flag_to_response(flag)
        for flag in _filter_rjsc_active_flags(flags, conflicted_rule_ids)
    ]


@router.post("/{company_id}/flags/{flag_id}/resolve", response_model=MessageResponse, dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF")), Depends(require_company_access("company_id"))], summary="Resolve flag")
async def resolve_flag(company_id: uuid.UUID, flag_id: uuid.UUID, body: FlagResolveRequest, request: Request, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = ComplianceService(db)
    activity = ActivityService(db)
    flag = await svc.resolve_flag(flag_id=flag_id, resolved_by=current_user.id, resolution_notes=body.resolution_note)
    if not flag:
        raise HTTPException(status_code=404, detail="Flag not found.")
    await activity.log(action="FLAG_RESOLVED", resource_type="compliance_flag", resource_id=str(flag_id), description=f"Flag {flag.rule_id} resolved", ip_address=request.client.host if request.client else None, actor_user_id=current_user.id)
    return MessageResponse(message="Flag resolved.")


@router.post("/{company_id}/flags/{flag_id}/acknowledge", response_model=MessageResponse, dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))], summary="Acknowledge flag")
async def acknowledge_flag(company_id: uuid.UUID, flag_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = ComplianceService(db)
    flag = await svc.acknowledge_flag(flag_id=flag_id, acknowledged_by=current_user.id)
    if not flag:
        raise HTTPException(status_code=404, detail="Flag not found.")
    return MessageResponse(message="Flag acknowledged.")


@router.get(
    "/{company_id}/compliance-pdf",
    dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))],
    summary="Download Branded PDF Compliance Report"
)
async def download_compliance_pdf(company_id: uuid.UUID, db: AsyncSession = Depends(get_db_for_user)):
    pdf_svc = PDFReportService(db)
    return await pdf_svc.generate_company_compliance_pdf(str(company_id))

@router.get("/{company_id}/score-history", response_model=list[ScoreHistoryEntry], dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))], summary="Score history")
async def get_score_history(company_id: uuid.UUID, months: int = Query(default=12, ge=1, le=60), db: AsyncSession = Depends(get_db_for_user)):
    svc = ComplianceService(db)
    history = await svc.get_score_history(company_id=company_id, months=months)
    return [_score_history_to_response(item) for item in history]


@router.get(
    "/{company_id}/evaluation-runs",
    dependencies=[
        Depends(require_company_access("company_id")),
        Depends(require_entitlement("compliance_package")),
    ],
    summary="List immutable per-evaluation records for an authorised company",
)
async def list_company_evaluation_runs(
    company_id: uuid.UUID,
    limit: int = Query(default=12, ge=1, le=60),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Return a bounded, tenant-scoped index of immutable evaluation runs.

    Monthly score history is a separate append-only snapshot. This endpoint
    exposes per-run chronology without rewriting a monthly NOT_RELEASED row
    when a later evaluation completes.
    """
    result = await db.execute(
        select(ComplianceEvaluationRun)
        .where(ComplianceEvaluationRun.company_id == company_id)
        .order_by(
            ComplianceEvaluationRun.calculated_at.desc(),
            ComplianceEvaluationRun.id.desc(),
        )
        .limit(limit)
    )
    runs = result.scalars().all()
    product_score_released = _legal_score_is_released()
    items = []
    for run in runs:
        stored_status = str(run.evaluation_status or "NOT_RELEASED").upper()
        outcomes = run.rule_outcomes_snapshot
        provenance = run.fact_provenance_snapshot
        canonical_rule_ids = set(STATUTORY_RULE_REGISTRY)
        outcome_rule_id_list = [
            str(item.get("rule_id")).strip()
            for item in outcomes
            if isinstance(item, dict) and item.get("rule_id")
        ] if isinstance(outcomes, list) else []
        outcome_rule_ids = set(outcome_rule_id_list)
        missing_canonical_rule_ids = sorted(canonical_rule_ids - outcome_rule_ids)
        unmapped_outcome_rule_ids = sorted(outcome_rule_ids - canonical_rule_ids)
        duplicate_outcome_rule_ids = sorted({
            rule_id for rule_id in outcome_rule_id_list
            if outcome_rule_id_list.count(rule_id) > 1
        })
        outcome_rule_id_parity = (
            isinstance(outcomes, list)
            and len(outcomes) == len(canonical_rule_ids)
            and outcome_rule_ids == canonical_rule_ids
            and not duplicate_outcome_rule_ids
        )
        catalogue_count_matches_canonical = (
            run.rule_catalogue_count == len(canonical_rule_ids)
        )

        def collect_evidence_references(value: object) -> set[str]:
            references: set[str] = set()
            if isinstance(value, dict):
                for key, child in value.items():
                    if key.endswith("_evidence_ref") or key in {"evidence_ref", "evidence_refs"}:
                        if isinstance(child, str) and child.strip():
                            references.add(child.strip())
                        elif isinstance(child, list):
                            references.update(
                                item.strip() for item in child
                                if isinstance(item, str) and item.strip()
                            )
                        elif isinstance(child, dict):
                            references.update(collect_evidence_references(child))
                    else:
                        references.update(collect_evidence_references(child))
            elif isinstance(value, list):
                for child in value:
                    references.update(collect_evidence_references(child))
            return references

        provenance_record_type_counts: dict[str, int] = {}
        if isinstance(provenance, list):
            for record in provenance:
                record_type = (
                    str(record.get("record_type") or "UNCLASSIFIED").strip().upper()
                    if isinstance(record, dict) else "UNCLASSIFIED"
                )
                provenance_record_type_counts[record_type] = (
                    provenance_record_type_counts.get(record_type, 0) + 1
                )
        evidence_reference_count = len(
            collect_evidence_references(provenance)
            | collect_evidence_references(outcomes)
            | collect_evidence_references(run.flags_snapshot)
        )
        unattributed_profile_record_count = provenance_record_type_counts.get(
            "UNATTRIBUTED_PROFILE_FIELDS", 0
        )
        score_withheld_reasons: list[str] = []
        if not product_score_released:
            score_withheld_reasons.append("Product score release is disabled.")
        if stored_status != "COMPLETED":
            score_withheld_reasons.append(f"Stored evaluation status is {stored_status}.")
        if run.score is None:
            score_withheld_reasons.append("No stored score is present.")
        if str(getattr(run.risk_band, "value", run.risk_band)) == "NOT_EVALUATED":
            score_withheld_reasons.append("Stored risk band is NOT_EVALUATED.")
        if not catalogue_count_matches_canonical:
            score_withheld_reasons.append(
                "Historical catalogue count does not match the 85-ID canonical registry."
            )
        if not outcome_rule_id_parity:
            score_withheld_reasons.append(
                "Historical outcomes do not exactly match the 85-ID canonical registry."
            )
        if unattributed_profile_record_count:
            score_withheld_reasons.append(
                "Historical profile facts include unattributed source data."
            )
        if evidence_reference_count == 0:
            score_withheld_reasons.append(
                "No evidence references are bound to this evaluation snapshot."
            )
        score_available = not score_withheld_reasons

        def count_snapshot_values(key: str, default: str) -> dict[str, int]:
            counts: dict[str, int] = {}
            if not isinstance(outcomes, list):
                return counts
            for item in outcomes:
                raw = item.get(key) if isinstance(item, dict) else None
                value = str(raw or default).strip().upper()
                counts[value] = counts.get(value, 0) + 1
            return dict(sorted(counts.items()))

        items.append({
            "evaluation_run_id": str(run.id),
            "calculated_at": run.calculated_at.isoformat(),
            "score_label": "Screening score",
            "screening_only": True,
            "legal_advice": False,
            "release_scope": "SCREENED_PRIVATE_BETA",
            "disclaimer": "Screening output only — not legal advice, a legal opinion or a compliance certificate.",
            "evaluation_status": stored_status,
            "score_available": score_available,
            "score": run.score if score_available else None,
            "risk_band": (
                getattr(run.risk_band, "value", run.risk_band)
                if score_available else "NOT_EVALUATED"
            ),
            "score_withheld_reason": (
                "; ".join(score_withheld_reasons) if score_withheld_reasons else None
            ),
            "engine_version": run.engine_version,
            "rule_catalogue_count": run.rule_catalogue_count,
            "catalogue_count_matches_canonical": catalogue_count_matches_canonical,
            "rule_outcomes_count": len(outcomes) if isinstance(outcomes, list) else None,
            "canonical_rule_count": len(canonical_rule_ids),
            "outcome_rule_ids_count": len(outcome_rule_ids),
            "missing_canonical_rule_ids": missing_canonical_rule_ids,
            "unmapped_outcome_rule_ids": unmapped_outcome_rule_ids,
            "duplicate_outcome_rule_ids": duplicate_outcome_rule_ids,
            "outcome_rule_id_parity": outcome_rule_id_parity,
            # Legacy snapshots without an explicit applicability field remain
            # UNKNOWN; never derive applicability from outcome or severity.
            "applicability_state_counts": count_snapshot_values("applicability_state", "UNKNOWN"),
            "outcome_state_counts": count_snapshot_values("outcome_state", "UNKNOWN"),
            "verification_status_counts": count_snapshot_values("verification_status", "UNKNOWN"),
            "rule_outcomes_hash": run.rule_outcomes_hash,
            "fact_provenance_count": len(provenance) if isinstance(provenance, list) else None,
            "fact_provenance_record_type_counts": provenance_record_type_counts,
            "unattributed_profile_record_count": unattributed_profile_record_count,
            "evidence_reference_count": evidence_reference_count,
            "evidence_reference_present": evidence_reference_count > 0,
            "score_hash": run.score_hash,
        })
    return {"company_id": str(company_id), "items": items}

@router.get("/dashboard/kpis", dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF"))], summary="Portfolio KPIs")
async def get_dashboard_kpis(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    # The service returns evidence-review metrics while legal scoring is withheld;
    # it never substitutes provisional rule states for statutory risk bands.
    svc = ComplianceService(db)
    # Administrators see the portfolio permitted by their signed database
    # context; legal staff remain restricted to their assigned companies.
    user_id = (
        current_user.id
        if current_user.role == UserRole.LEGAL_STAFF
        else None
    )
    return await svc.get_dashboard_kpis(user_id=user_id)


@router.get("/dashboard/deadlines", dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF"))], summary="Upcoming deadlines")
async def get_upcoming_deadlines(days_ahead: int = Query(default=30, ge=7, le=90), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    svc = CompanyService(db)
    portfolio_wide = current_user.role in (
        UserRole.SUPER_ADMIN, UserRole.ADMIN_STAFF
    )
    return await svc.get_upcoming_deadlines(
        days_ahead=days_ahead,
        user_id=None if portfolio_wide else current_user.id,
        include_assigned_staff=current_user.role == UserRole.LEGAL_STAFF,
        include_all_companies=portfolio_wide,
    )


@router.get("/dashboard/risk", dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF"))], summary="Risk distribution")
async def get_risk_distribution(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    _require_legal_dashboard_release()
    svc = CompanyService(db)
    portfolio_wide = current_user.role in (
        UserRole.SUPER_ADMIN, UserRole.ADMIN_STAFF
    )
    return await svc.get_risk_distribution(
        user_id=None if portfolio_wide else current_user.id,
        include_assigned_staff=current_user.role == UserRole.LEGAL_STAFF,
        include_all_companies=portfolio_wide,
    )

@router.get(
    "/{company_id}/charges",
    response_model=list[CompanyChargeResponse],
    dependencies=[Depends(require_company_access("company_id"))],
    summary="List company charge records",
)
async def list_company_charges(
    company_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    financial_access = await _financial_access_ids(db, current_user, [company_id])
    if company_id not in financial_access:
        raise HTTPException(status_code=403, detail="Financial-data access is required to view charge records.")
    result = await db.execute(
        select(CompanyCharge)
        .where(CompanyCharge.company_id == company_id, CompanyCharge.is_active.is_(True))
        .order_by(CompanyCharge.creation_date.desc(), CompanyCharge.created_at.desc())
    )
    return list(result.scalars().all())


@router.post(
    "/{company_id}/charges",
    response_model=CompanyChargeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF")),
        Depends(require_company_access("company_id")),
    ],
    summary="Record a reported company charge",
)
async def create_company_charge(
    company_id: uuid.UUID,
    body: CompanyChargeCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    company = await db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found.")
    charge = CompanyCharge(company_id=company_id, **body.model_dump())
    db.add(charge)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_company_charge_reference" in str(exc.orig):
            raise HTTPException(
                status_code=409,
                detail="A charge with this reference already exists for the company.",
            ) from exc
        raise
    await publish_domain_event(
        db, company_id=company_id,
        event_type=DomainEventType.COMPANY_CHARGE_RECORDED,
        aggregate_type="company_charge", aggregate_id=charge.id,
        actor_id=current_user.id,
        payload={"change": "recorded", "creation_date": charge.creation_date.isoformat(),
                 "evidence_state": "UNVERIFIED"},
    )
    await ActivityService(db).log(
        actor_user_id=current_user.id,
        company_id=company_id,
        action="COMPANY_CHARGE_RECORDED",
        resource_type="company_charge",
        resource_id=charge.id,
        description="A reported mortgage/charge record was added; legal facts remain unverified.",
        detail={"evidence_state": "UNVERIFIED"},
    )
    await db.refresh(charge)
    return charge


@router.patch(
    "/{company_id}/charges/{charge_id}/verify",
    response_model=CompanyChargeResponse,
    dependencies=[
        Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF")),
        Depends(require_company_access("company_id")),
    ],
    summary="Verify charge facts against documentary evidence",
)
async def verify_company_charge(
    company_id: uuid.UUID,
    charge_id: uuid.UUID,
    body: CompanyChargeVerificationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    result = await db.execute(
        select(CompanyCharge).where(
            CompanyCharge.id == charge_id,
            CompanyCharge.company_id == company_id,
            CompanyCharge.is_active.is_(True),
        )
    )
    charge = result.scalar_one_or_none()
    if charge is None:
        raise HTTPException(status_code=404, detail="Charge record not found.")

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="At least one charge fact or verification field is required.")
    verification_groups = (
        ("creation_date_verified", "creation_date_evidence_ref", "creation_date_verified_at", "creation_date_verified_by", ("creation_date",)),
        ("form_xviii_filing_status_verified", "form_xviii_filing_evidence_ref", "form_xviii_verified_at", "form_xviii_verified_by", ("form_xviii_filed",)),
        ("registrability_verified", "registrability_evidence_ref", "registrability_verified_at", "registrability_verified_by", ("registrable_under_s159",)),
        ("satisfaction_verified", "satisfaction_evidence_ref", "satisfaction_verified_at", "satisfaction_verified_by", ("satisfied",)),
        ("satisfaction_filing_status_verified", "satisfaction_filing_evidence_ref", "satisfaction_filing_verified_at", "satisfaction_filing_verified_by", ("satisfaction_filed",)),
    )
    for verified_field, evidence_field, verified_at_field, verified_by_field, required_facts in verification_groups:
        group_fields = {evidence_field, *required_facts}
        if verified_field == "form_xviii_filing_status_verified":
            group_fields.add("form_xviii_filed_date")
        elif verified_field == "satisfaction_verified":
            group_fields.add("satisfaction_date")
        elif verified_field == "satisfaction_filing_status_verified":
            group_fields.add("satisfaction_filed_date")
        if verified_field in updates and updates[verified_field] is None:
            raise HTTPException(status_code=422, detail=f"{verified_field} cannot be null.")
        if (
            getattr(charge, verified_field) is True
            and any(field in updates for field in group_fields)
            and verified_field not in updates
        ):
            raise HTTPException(
                status_code=422,
                detail=f"Changing {verified_field} facts requires explicit re-verification or setting the verified state to false.",
            )
        changed_fact_fields = set(required_facts)
        if verified_field == "form_xviii_filing_status_verified":
            changed_fact_fields.add("form_xviii_filed_date")
        elif verified_field == "satisfaction_verified":
            changed_fact_fields.add("satisfaction_date")
        elif verified_field == "satisfaction_filing_status_verified":
            changed_fact_fields.add("satisfaction_filed_date")
        if (
            getattr(charge, verified_field) is True
            and updates.get(verified_field) is True
            and any(field in updates for field in changed_fact_fields)
            and evidence_field not in updates
        ):
            raise HTTPException(
                status_code=422,
                detail=f"Changing verified {verified_field} facts requires a new evidence reference.",
            )
        if updates.get(verified_field) is False:
            # A revoked verification must also revoke its provenance. A later
            # re-verification must attach a new evidence reference.
            updates[evidence_field] = None
            updates[verified_at_field] = None
            updates[verified_by_field] = None
        if updates.get(verified_field) is True:
            evidence_ref = updates.get(evidence_field, getattr(charge, evidence_field))
            if not evidence_ref or any(
                updates.get(fact, getattr(charge, fact)) is None for fact in required_facts
            ):
                raise HTTPException(
                    status_code=422,
                    detail=f"{verified_field} requires its fact value and documentary evidence reference.",
                )
            if verified_field == "form_xviii_filing_status_verified" and updates.get("form_xviii_filed", charge.form_xviii_filed) is True and updates.get("form_xviii_filed_date", charge.form_xviii_filed_date) is None:
                raise HTTPException(status_code=422, detail="A filed Form XVIII requires its filing date.")
            if verified_field == "satisfaction_verified" and updates.get("satisfied", charge.satisfied) is True and updates.get("satisfaction_date", charge.satisfaction_date) is None:
                raise HTTPException(status_code=422, detail="A satisfied charge requires its satisfaction date.")
            if verified_field == "satisfaction_filing_status_verified" and updates.get("satisfaction_filed", charge.satisfaction_filed) is True and updates.get("satisfaction_filed_date", charge.satisfaction_filed_date) is None:
                raise HTTPException(status_code=422, detail="A filed Form XXVIII requires its filing date.")
            updates[verified_at_field] = datetime.now(UTC)
            updates[verified_by_field] = current_user.id

    for field_name, value in updates.items():
        setattr(charge, field_name, value)
    await db.flush()
    verified_groups = [
        field for field in (
            "creation_date_verified",
            "form_xviii_filing_status_verified",
            "registrability_verified",
            "satisfaction_verified",
            "satisfaction_filing_status_verified",
        ) if updates.get(field) is True
    ]
    await publish_domain_event(
        db, company_id=company_id,
        event_type=DomainEventType.COMPANY_CHARGE_EVIDENCE_CHANGED,
        aggregate_type="company_charge", aggregate_id=charge.id,
        actor_id=current_user.id,
        payload={"change": "evidence_state_updated", "changed_fields": sorted(updates),
                 "verified_groups": verified_groups},
    )
    await ActivityService(db).log(
        actor_user_id=current_user.id,
        company_id=company_id,
        action="COMPANY_CHARGE_EVIDENCE_VERIFIED",
        resource_type="company_charge",
        resource_id=charge.id,
        description="Charge facts were updated by an authorised legal reviewer.",
        detail={"changed_fields": sorted(updates), "verified_groups": [
            field for field in (
                "creation_date_verified",
                "form_xviii_filing_status_verified",
                "registrability_verified",
                "satisfaction_verified",
                "satisfaction_filing_status_verified",
            ) if updates.get(field) is True
        ]},
    )
    await db.refresh(charge)
    return charge


@router.get(
    "/{company_id}/rule-coverage",
    summary="Get live six-state rule coverage for an authorised company",
)
async def get_company_rule_coverage_live_endpoint(
    company_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_for_user),
    _: uuid.UUID = Depends(require_company_access("company_id")),
):
    """Return current DB activity and explicit applicability from the latest immutable run."""
    from app.services.rule_coverage_service import collect_company_rule_coverage

    result = await collect_company_rule_coverage(db, company_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Company not found.")
    return result
