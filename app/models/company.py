"""
NEUM LEX COUNSEL — ORM LAYER
company.py — Company + CompanyUserAccess models
This is the central model. Every other table references company_id.
Multi-tenant isolation enforced via PostgreSQL RLS on this table.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import (
    CompanyStatus,
    CompanyType,
    ExposureBand,
    LifecycleStage,
    RevenueTier,
    RiskBand,
)
from .mixins import FullMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    import uuid
    from datetime import date, datetime
    from decimal import Decimal

    from .charges import CompanyCharge
    from .commercial import Engagement, Task
    from .compliance import ComplianceEvaluationRun, ComplianceFlag, ComplianceScoreHistory
    from .documents import AIOutputLog, Document
    from .filings import AGM, AnnualReturn, Audit
    from .infrastructure import Notification, RegisteredOfficeHistory, StatutoryRegister
    from .people import Director, ShareComplianceEvent, Shareholder, ShareTransfer
    from .rescue import RescuePlan
    from .user import User


class Company(FullMixin, Base):
    __tablename__ = "companies"
    __table_args__ = (
        CheckConstraint(
            "NOT first_annual_list_status_verified OR ("
            "first_annual_list_filed IS NOT NULL "
            "AND first_annual_list_status_evidence_ref IS NOT NULL "
            "AND btrim(first_annual_list_status_evidence_ref) <> '' "
            "AND first_annual_list_status_verified_at IS NOT NULL "
            "AND first_annual_list_status_verified_by IS NOT NULL "
            "AND ((first_annual_list_filed IS TRUE AND first_annual_list_filed_date IS NOT NULL) "
            "OR (first_annual_list_filed IS FALSE AND first_annual_list_filed_date IS NULL)))",
            name="ck_companies_first_annual_list_status_provenance",
        ),
        CheckConstraint(
            "company_type::text = 'PRIVATE_LIMITED'",
            name="ck_companies_private_limited_only",
        ),
        CheckConstraint(
            "private_company_member_count IS NULL OR "
            "private_company_member_count BETWEEN 1 AND 50",
            name="ck_companies_private_member_count_range",
        ),
        CheckConstraint(
            "NOT (private_company_share_transfer_restriction_verified "
            "OR private_company_public_invitation_prohibition_verified "
            "OR private_company_member_limit_verified "
            "OR private_company_employee_exclusion_verified "
            "OR private_company_joint_holders_counted_once_verified "
            "OR private_company_opc_exclusion_verified "
            "OR private_company_formation_minimum_verified) OR ("
            "private_company_share_transfer_restriction_verified "
            "AND private_company_share_transfer_restriction_evidence_ref IS NOT NULL "
            "AND btrim(private_company_share_transfer_restriction_evidence_ref) <> '' "
            "AND private_company_public_invitation_prohibition_verified "
            "AND private_company_public_invitation_prohibition_evidence_ref IS NOT NULL "
            "AND btrim(private_company_public_invitation_prohibition_evidence_ref) <> '' "
            "AND private_company_member_limit_verified "
            "AND private_company_employee_exclusion_verified "
            "AND private_company_joint_holders_counted_once_verified "
            "AND private_company_opc_exclusion_verified "
            "AND private_company_formation_minimum_verified "
            "AND private_company_opc_exclusion_evidence_ref IS NOT NULL "
            "AND btrim(private_company_opc_exclusion_evidence_ref) <> '' "
            "AND private_company_member_count BETWEEN 1 AND 50 "
            "AND private_company_member_limit_evidence_ref IS NOT NULL "
            "AND btrim(private_company_member_limit_evidence_ref) <> '' "
            "AND private_company_classification_verified_at IS NOT NULL "
            "AND private_company_classification_verified_by IS NOT NULL)",
            name="ck_companies_private_classification_provenance",
        ),
    )

    # ── Core Identity ─────────────────────────────────────────────
    registration_number: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    company_name: Mapped[str] = mapped_column(String(500), nullable=False)
    company_name_search: Mapped[str | None] = mapped_column(
        TSVECTOR, nullable=True,
        comment="Auto-maintained by pg trigger for full-text search"
    )
    company_type: Mapped[CompanyType] = mapped_column(
        Enum(CompanyType, name="company_type"), nullable=False
    )

    # Section 2(1)(t) classification is separately reviewed from the intake
    # enum. The company_type label alone never establishes private-company status.
    private_company_share_transfer_restriction_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_share_transfer_restriction_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    private_company_public_invitation_prohibition_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_public_invitation_prohibition_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    private_company_member_limit_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_member_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    private_company_member_limit_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    private_company_employee_exclusion_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_joint_holders_counted_once_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_opc_exclusion_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_formation_minimum_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    private_company_opc_exclusion_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    private_company_classification_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    private_company_classification_verified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    company_status: Mapped[CompanyStatus] = mapped_column(
        Enum(CompanyStatus, name="company_status"),
        default=CompanyStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    lifecycle_stage: Mapped[LifecycleStage] = mapped_column(
        Enum(LifecycleStage, name="lifecycle_stage"),
        default=LifecycleStage.INCORPORATION,
        nullable=False,
    )

    # ── Incorporation ─────────────────────────────────────────────
    incorporation_date: Mapped[date] = mapped_column(Date, nullable=False)
    financial_year_end: Mapped[date] = mapped_column(Date, nullable=False)
    registered_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    industry_sector: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tin_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    vat_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    authorized_capital_bdt: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )
    paid_up_capital_bdt: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 2), nullable=True
    )

    # ── Compliance State ──────────────────────────────────────────
    current_compliance_score: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    current_risk_band: Mapped[RiskBand | None] = mapped_column(
        Enum(RiskBand, name="risk_band"), nullable=True, index=True
    )
    current_exposure_band: Mapped[ExposureBand | None] = mapped_column(
        Enum(ExposureBand, name="exposure_band"), nullable=True
    )
    last_evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rescue_required: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True
    )
    rescue_triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rescue_generation_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── AGM State ─────────────────────────────────────────────────
    first_agm_held: Mapped[bool] = mapped_column(Boolean, default=False)
    last_agm_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    agm_history_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    agm_history_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    agm_history_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    agm_history_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    agm_extension_granted_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    agm_extension_application_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    agm_extension_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    agm_extension_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    agm_extension_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    agm_extension_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    agm_default_count: Mapped[int] = mapped_column(Integer, default=0)

    # ── Audit State ───────────────────────────────────────────────
    first_auditor_appointed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    first_auditor_appointment_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    first_auditor_appointment_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_auditor_appointment_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    first_auditor_appointment_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_audit_signed_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── Returns State ─────────────────────────────────────────────
    last_return_filed_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unfiled_returns_count: Mapped[int] = mapped_column(Integer, default=0)
    # Section 36 first annual list is distinct from annual recurrence.
    first_annual_list_filed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    first_annual_list_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    first_annual_list_status_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    first_annual_list_status_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_annual_list_status_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_annual_list_status_verified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )

    # ── Trade License ───────────────────────────────────────────
    trade_license_obtained: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    trade_license_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── Tax Return Tracking ─────────────────────────────────────
    tax_return_filed_for_current_fy: Mapped[bool] = mapped_column(Boolean, default=False)
    last_tax_return_filed: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── Advance Tax (Quarterly) ──────────────────────────────────
    advance_tax_q1_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    advance_tax_q2_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    advance_tax_q3_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    advance_tax_q4_paid: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── TDS ─────────────────────────────────────────────────────
    tds_deposited_up_to_date: Mapped[bool] = mapped_column(Boolean, default=True)
    last_tds_deposit_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── VAT Returns ─────────────────────────────────────────────
    last_vat_return_filed: Mapped[date | None] = mapped_column(Date, nullable=True)
    vat_annual_return_filed_for_fy: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── Minimum Tax & Clearance ──────────────────────────────────
    minimum_tax_paid: Mapped[bool] = mapped_column(Boolean, default=True)
    tax_clearance_obtained: Mapped[bool] = mapped_column(Boolean, default=False)
    # ── Compliance Data (0027 — DEAD rule inputs) ─────────────────
    moa_aoa_filed: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    capital_reduction_pending: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    special_resolution_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    special_resolution_filed: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    register_of_directors_interests: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    register_of_contracts: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    winding_up_petition_filed: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    liquidator_appointed: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    court_ordered_winding_up: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    voluntary_winding_up: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    investigation_order: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    factory_license_obtained: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    factory_license_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    labour_court_order_pending: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    bsec_listed: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    bsec_quarterly_report_filed: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    cg_certificate_obtained: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    board_independent_director: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    audit_committee_established: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    agm_adjourned_without_notice: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    name_change_pending: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    name_change_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    name_change_sr_passed: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    object_clause_change_pending: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    object_clause_change_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    aoa_alteration_pending: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    aoa_alteration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    foreign_exchange_violation: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    annual_turnover_bdt: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    # ── 0031: Board/Accounts/Director extended (Companies Act) ──
    last_board_meeting_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    board_meeting_notice_given: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    board_minutes_prepared: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    financial_statements_presented: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    financial_statements_filed: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    books_of_account_kept: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    director_consent_filed: Mapped[bool | None] = mapped_column(Boolean, server_default="true", nullable=True)
    director_office_of_profit: Mapped[bool | None] = mapped_column(Boolean, server_default="false", nullable=True)
    managing_director_appointment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    member_count: Mapped[int | None] = mapped_column(Integer, server_default="0", nullable=True)
    # Section 150 applies only to qualifying public companies. These are
    # evidence-bound facts; legacy defaults are not treated as proof.
    business_commencement_declaration_filed: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    business_commencement_declaration_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    business_commencement_declaration_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    business_commencement_declaration_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    business_commencement_declaration_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    section150_prospectus_issued: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    section150_applicability_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    section150_applicability_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    section150_applicability_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    section150_applicability_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    tax_return_deadline_extended: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── Director Disqualification ────────────────────────────────
    any_director_disqualified: Mapped[bool] = mapped_column(Boolean, default=False)
    disqualification_details: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True
    )

    # ── Penalty History ─────────────────────────────────────────
    penalty_notices_received: Mapped[int] = mapped_column(Integer, default=0)
    penalty_notices_resolved: Mapped[int] = mapped_column(Integer, default=0)

    # ── Revenue Intelligence ──────────────────────────────────────
    # Admin-only — never exposed to client-facing roles
    revenue_tier: Mapped[RevenueTier | None] = mapped_column(
        Enum(RevenueTier, name="revenue_tier"), nullable=True
    )
    estimated_fee_bdt: Mapped[Decimal | None] = mapped_column(
        Numeric(15, 2), nullable=True
    )
    client_since: Mapped[date | None] = mapped_column(Date, nullable=True)
    assigned_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # ── Notes ─────────────────────────────────────────────────────
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── BSEC Corporate Governance ──────────────────────────────────────
    is_manufacturing: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, default=None,
        comment="Tri-state applicability: NULL=unknown, FALSE=not a factory, TRUE=manufacturing (R-003/R-008)",
    )
    worker_compensation_filed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # ── Bankruptcy / Winding Up ────────────────────────────────────────
    winding_up_petition_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    on_rjsc_strike_off_list: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    rjsc_strike_off_notice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rjsc_status: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_rjsc_compliance_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    encashment_certificate_uploaded: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    encashment_certificate_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    bida_registered: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    fdi_registration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    remittance_amount_usd: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True)
    foreign_shareholding_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)

    # ── RJSC Form Filings ──────────────────────────────────────────────
    form_iii_filed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    form_iii_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    form_iv_filed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    form_iv_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    form_vi_filed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    form_vi_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    form_xv_filed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    form_xv_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── Annual Return Attachments ──────────────────────────────────────
    balance_sheet_attached: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    schedule_x_attached: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    directors_list_attached: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    shareholders_list_attached: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    profit_loss_attached: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    # ── Capital / Resolutions ──────────────────────────────────────────
    special_resolution_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    capital_reduction_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    capital_reduction_court_order_obtained: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    paid_up_ge_authorized: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    # ── Corporate Structure Changes ────────────────────────────────────
    register_of_members_maintained: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    register_of_directors_maintained: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    register_of_charges_maintained: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    register_location: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        server_default="registered_office",
    )
    minutes_book_agm_maintained: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    minutes_book_board_maintained: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # ── Legal verification provenance ────────────────────────────────
    directors_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    directors_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    directors_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    directors_verification_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_private_subsidiary_of_public_company: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    subsidiary_status_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    subsidiary_status_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    subsidiary_status_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    subsidiary_status_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    moa_aoa_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    moa_aoa_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    moa_aoa_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    moa_aoa_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── AGM Details ────────────────────────────────────────────────────
    agm_scheduled_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notice_sent_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    members_present_at_agm: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    auditor_reappointed_at_agm: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    accounts_adopted_at_agm: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    # ── Audit Details ──────────────────────────────────────────────────
    audit_in_progress: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    first_auditor_appointment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    auditor_appointment_info_received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    auditor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auditor_firm_reg_no: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # ── Office / Address ───────────────────────────────────────────────
    registered_office_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    registered_office_change_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── Financial ──────────────────────────────────────────────────────
    last_tax_return_filed_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ── Shareholders ───────────────────────────────────────────────────
    share_certificates_issued: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    share_certificates_issued_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_allotment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    shareholder_change_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # ── Misc ────────────────────────────────────────────────────────────
    is_dormant: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    has_foreign_shareholder: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_fdi_registered: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    aoa_transfer_restriction: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    capital_increase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    capital_increase_special_resolution: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    minimum_directors_met: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")



    # ── Relationships ─────────────────────────────────────────────
    user_access: Mapped[list[CompanyUserAccess]] = relationship(
        "CompanyUserAccess", back_populates="company", lazy="selectin"
    )
    directors: Mapped[list[Director]] = relationship(
        "Director", back_populates="company", lazy="selectin"
    )
    shareholders: Mapped[list[Shareholder]] = relationship(
        "Shareholder", back_populates="company", lazy="selectin"
    )
    share_transfers: Mapped[list[ShareTransfer]] = relationship(
        "ShareTransfer", back_populates="company", lazy="selectin"
    )
    share_compliance_events: Mapped[list[ShareComplianceEvent]] = relationship(
        "ShareComplianceEvent", back_populates="company", lazy="selectin"
    )
    charges: Mapped[list["CompanyCharge"]] = relationship(
        "CompanyCharge", back_populates="company", lazy="selectin"
    )
    agms: Mapped[list[AGM]] = relationship(
        "AGM", back_populates="company", lazy="selectin",
        order_by="AGM.financial_year.desc()"
    )
    audits: Mapped[list[Audit]] = relationship(
        "Audit", back_populates="company", lazy="selectin"
    )
    annual_returns: Mapped[list[AnnualReturn]] = relationship(
        "AnnualReturn", back_populates="company", lazy="selectin",
        order_by="AnnualReturn.financial_year.desc()"
    )
    compliance_flags: Mapped[list[ComplianceFlag]] = relationship(
        "ComplianceFlag", back_populates="company", lazy="selectin"
    )
    score_history: Mapped[list[ComplianceScoreHistory]] = relationship(
        "ComplianceScoreHistory", back_populates="company", lazy="selectin",
        order_by="ComplianceScoreHistory.calculated_at.desc()"
    )
    evaluation_runs: Mapped[list["ComplianceEvaluationRun"]] = relationship(
        "ComplianceEvaluationRun", back_populates="company", lazy="raise",
        order_by="ComplianceEvaluationRun.calculated_at.desc()"
    )
    rescue_plans: Mapped[list[RescuePlan]] = relationship(
        "RescuePlan", back_populates="company", lazy="selectin"
    )
    tasks: Mapped[list[Task]] = relationship(
        "Task", back_populates="company", lazy="selectin"
    )
    engagements: Mapped[list[Engagement]] = relationship(
        "Engagement", back_populates="company", lazy="selectin"
    )
    documents: Mapped[list[Document]] = relationship(
        "Document", back_populates="company", lazy="selectin"
    )
    notifications: Mapped[list[Notification]] = relationship(
        "Notification", back_populates="company", lazy="selectin"
    )
    statutory_registers: Mapped[list[StatutoryRegister]] = relationship(
        "StatutoryRegister", back_populates="company", lazy="selectin"
    )
    office_history: Mapped[list[RegisteredOfficeHistory]] = relationship(
        "RegisteredOfficeHistory", back_populates="company", lazy="selectin"
    )
    ai_outputs: Mapped[list[AIOutputLog]] = relationship(
        "AIOutputLog", back_populates="company", lazy="selectin"
    )

    # ── Helpers ───────────────────────────────────────────────────
    @property
    def is_high_risk(self) -> bool:
        return self.current_risk_band in (RiskBand.RED, RiskBand.BLACK)

    @property
    def active_flags(self) -> list[ComplianceFlag]:
        from .enums import FlagStatus
        return [f for f in self.compliance_flags if f.flag_status == FlagStatus.ACTIVE]

    def __repr__(self) -> str:
        return f"<Company {self.registration_number} — {self.company_name}>"


class CompanyUserAccess(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    Junction: which users can access which companies.
    RLS uses this table to enforce company-level isolation.
    """
    __tablename__ = "company_user_access"
    __table_args__ = (
        UniqueConstraint("company_id", "user_id", name="uq_company_user_access"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    can_edit: Mapped[bool] = mapped_column(Boolean, default=False)
    can_view_financials: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    granted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── Relationships ─────────────────────────────────────────────
    company: Mapped[Company] = relationship(
        "Company", back_populates="user_access"
    )
    user: Mapped[User] = relationship(
        "User", back_populates="company_access"
    )

    def __repr__(self) -> str:
        return f"<CompanyUserAccess company={self.company_id} user={self.user_id}>"
