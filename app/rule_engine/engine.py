# ═══════════════════════════════════════════════════════════════════════
# NEUM LEX COUNSEL — RJSC COMPLIANCE INTELLIGENCE PLATFORM
# LAYER C: LEGAL RULE ENGINE — BANGLADESH CA 1994 COMPLIANT v2.1
# All ILRMF v2.1 Rules | Deterministic | AI-Non-Editable
# Version: 2.1 | Classification: PROPRIETARY IP — NEUM LEX COUNSEL
# Governed by: Internal AI Constitution v2.0
# ═══════════════════════════════════════════════════════════════════════

from __future__ import annotations

import hashlib
import json
import logging
import os
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional

from canonical_architecture.rjsc_scope import (
    RJSC_IN_SCOPE_RULE_IDS,
    RJSC_RULE_SCOPE,
    assert_rjsc_scope_parity,
    filter_rjsc_items,
    is_rjsc_rule_in_scope,
    rjsc_scope_identity,
)
from canonical_architecture.scoring_spec import (
    CATEGORY_CAPS,
    SCORING_SPEC_VERSION,
    category_deductions_from_flags,
    score_from_category_deductions,
)

from app.compliance.fact_provenance import business_date_today
from app.models.enums import CalendarEventType
from app.rule_engine.deadlines import (
    DeadlineStatus,
    add_calendar_months,
    deadline_due_date_for_rule,
    evaluate as evaluate_deadline,
    get_deadline_definition,
)

# Legacy F3 constants retained for source/test compatibility only.
# Current scoring policy does NOT deduct points for UNKNOWN facts: UNKNOWN
# findings are excluded from scoring and represented through profile-input
# completeness. Do not activate these constants without a separately approved
# scoring specification and regression suite.
UNKNOWN_COVERAGE_CAP = 5
UNKNOWN_COVERAGE_PER = 1


logger = logging.getLogger("nlc.rule_engine")

# ───────────────────────────────────────────────────────────────────────
# RULE ENGINE VERSION — Immutable in production
# ───────────────────────────────────────────────────────────────────────
RULE_ENGINE_VERSION = "2.8"
ILRMF_VERSION = "2.3"

# ═══════════════════════════════════════════════════════════════════════
# ENUMERATIONS
# ═══════════════════════════════════════════════════════════════════════

class Severity(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"
    BLACK = "BLACK"
    NOT_EVALUATED = "NOT_EVALUATED"

class RevenueTier(str, Enum):
    COMPLIANCE_PACKAGE = "COMPLIANCE_PACKAGE"
    STRUCTURED_REGULARIZATION = "STRUCTURED_REGULARIZATION"
    CORPORATE_RESCUE = "CORPORATE_RESCUE"

class ExposureBand(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    SEVERE = "SEVERE"

class RuleType(str, Enum):
    DEADLINE = "DEADLINE"
    DEPENDENCY = "DEPENDENCY"
    THRESHOLD = "THRESHOLD"
    CASCADE = "CASCADE"
    ESCALATION = "ESCALATION"
    CONDITIONAL = "CONDITIONAL"

class LifecycleStage(str, Enum):
    INCORPORATION = "INCORPORATION"
    PRE_FIRST_AGM = "PRE_FIRST_AGM"
    POST_FIRST_AGM = "POST_FIRST_AGM"
    ANNUAL_COMPLIANCE_CYCLE = "ANNUAL_COMPLIANCE_CYCLE"
    STRUCTURAL_CHANGE = "STRUCTURAL_CHANGE"
    IRREGULAR_STATUS = "IRREGULAR_STATUS"
    STATUTORY_DEFAULT = "STATUTORY_DEFAULT"
    DORMANT_STRIKE_OFF = "DORMANT_STRIKE_OFF"

# ═══════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ═══════════════════════════════════════════════════════════════════════

class RuleState(str, Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    VERIFIED_ABSENT = "VERIFIED_ABSENT"  # confirmed absence via verified external source
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    CONDITIONAL = "CONDITIONAL"
    CONTRADICTORY = "CONTRADICTORY"
    DISPUTED = "DISPUTED"
    REQUIRES_LAWYER_JUDGMENT = "REQUIRES_LAWYER_JUDGMENT"

class ApplicabilityState(str, Enum):
    APPLICABLE = "APPLICABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ApplicabilityDecision:
    state: ApplicabilityState
    reason: str

@dataclass
class ComplianceFlag:
    rule_id: str
    flag_code: str
    severity: Severity
    score_impact: int
    revenue_tier: RevenueTier
    description: str
    statutory_basis: str
    rule_version: str = RULE_ENGINE_VERSION
    triggered_date: date = field(default_factory=date.today)
    detail: Dict[str, Any] = field(default_factory=dict)
    resolved: bool = False
    is_black_override: bool = False
    escalation_pending: bool = False
    state: RuleState = RuleState.NON_COMPLIANT
    conditional_applies: bool = True
    applicability_state: str | None = None
    applicability_reason: str | None = None
    eval_state: str = "VIOLATION"   # F3: UNKNOWN -> impact forced to 0

    def __post_init__(self):
        # F3 UNKNOWN policy: unknown facts are indeterminate, not violations
        if self.state not in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT) or self.eval_state != "VIOLATION":
            self.score_impact = 0

@dataclass
class DirectorChange:
    director_id: str
    event_type: str
    event_date: date
    event_date_verified: bool = False
    event_date_evidence_ref: str | None = None
    # Form XII status and section 93(2) director-consent status are separate facts.
    # None means not verified; absence of an upload is not proof of non-filing.
    form_filed: bool | None = None
    form_filed_date: Optional[date] = None
    form_type: str = "XII"
    form_filed_verified: bool = False
    form_filed_evidence_ref: str | None = None
    consent_filed: bool | None = None
    consent_filed_date: Optional[date] = None
    consent_verified: bool = False
    consent_evidence_ref: str | None = None

@dataclass
class ShareTransfer:
    transfer_id: str
    transfer_date: date
    # None means the evidence/status has not been verified; do not infer absence.
    instrument_recorded: bool | None = None
    stamp_duty_paid: bool | None = None
    stamp_duty_applicability_verified: bool = False
    stamp_duty_amount: Optional[float] = None
    board_approval: bool | None = None
    share_register_updated: bool | None = None
    aoa_restriction_apply: bool | None = None
    board_approval_obtained: bool | None = None
    form_117_filed: bool | None = None
    transfer_registered: bool | None = None
    registration_refused: bool | None = None
    refusal_notice_sent: bool | None = None
    instrument_lodged_date: Optional[date] = None
    articles_clause_evidence_ref: str | None = None
    refusal_decision_evidence_ref: str | None = None
    transfer_registration_evidence_ref: str | None = None

@dataclass
class ShareComplianceEventEvidence:
    event_reference: str
    event_type: str
    event_date: date
    event_verified: bool = False
    event_evidence_ref: str | None = None
    filing_form: str | None = None
    filing_status: bool | None = None
    filing_status_verified: bool = False
    filing_date: date | None = None
    filing_evidence_ref: str | None = None
    certificate_issued: bool | None = None
    certificate_status_verified: bool = False
    certificate_issue_date: date | None = None
    certificate_evidence_ref: str | None = None
    conditions_of_issue_exception: bool | None = None
    conditions_of_issue_verified: bool = False
    conditions_of_issue_evidence_ref: str | None = None


@dataclass
class ChargeEvent:
    charge_id: str
    creation_date: date
    charge_type: str
    amount_bdt: float
    charge_holder: str
    form_xviii_filed: bool | None = None
    form_xviii_filed_date: Optional[date] = None
    creation_date_verified: bool = False
    creation_date_evidence_ref: str | None = None
    created_outside_bangladesh: bool | None = None
    foreign_creation_status_verified: bool = False
    foreign_creation_evidence_ref: str | None = None
    constructive_receipt_date: date | None = None
    constructive_receipt_date_verified: bool = False
    constructive_receipt_evidence_ref: str | None = None
    form_xviii_filing_status_verified: bool = False
    form_xviii_filing_evidence_ref: str | None = None
    form_xix_filed: bool = False
    form_xxviii_filed: bool = False
    satisfied: bool | None = None
    satisfaction_date: Optional[date] = None
    satisfaction_filed: bool | None = None
    satisfaction_filed_date: Optional[date] = None
    # Section 172 applies only to charges whose registration is required by s.159.
    registrable_under_s159: bool | None = None
    registrability_verified: bool = False
    registrability_evidence_ref: str | None = None
    satisfaction_verified: bool = False
    satisfaction_evidence_ref: str | None = None
    satisfaction_filing_status_verified: bool = False
    satisfaction_filing_evidence_ref: str | None = None

@dataclass
class CompanyProfile:
    company_id: str
    company_name: str
    company_type: str = "PRIVATE_LIMITED"
    # OPC status is a separate fact; it must not replace or collapse the
    # PRIVATE_LIMITED company classification.
    one_person_company: bool | None = None
    private_company_classification_review_required: bool = False
    private_company_classification_verified: bool = False
    private_company_classification_evidence_refs: dict[str, str] = field(default_factory=dict)
    # Section 36(1) applies only where share capital is independently verified.
    has_share_capital: bool | None = None
    incorporation_date: date | None = None
    financial_year_end: Optional[date] = field(default=None)
    agm_count: int | None = None
    # Complete ordered dates from independently verified AGM records.
    agm_dates: list[date] = field(default_factory=list)
    agm_history_verified: bool = False
    agm_history_evidence_ref: str | None = None
    agm_history_verified_at: date | None = None
    agm_history_verified_by: str | None = None
    first_agm_date: date | None = None
    first_agm_date_verified: bool = False
    first_agm_date_evidence_ref: str | None = None
    first_agm_date_verified_at: date | None = None
    first_agm_date_verified_by: str | None = None
    # Structured CompanyFact payloads; unverified assertions are review-only.
    agm_court_order_evidence: dict[str, Any] | None = None
    agm_court_order_lawyer_decision: dict[str, Any] | None = None
    articles_version_at_meeting: str | None = None
    last_agm_date: Optional[date] = None
    # Section 36(3): first/only ordinary general meeting in the calendar year.
    annual_list_anchor_date: date | None = None
    annual_list_anchor_verified: bool = False
    annual_list_anchor_evidence_ref: str | None = None
    first_annual_list_filed: bool | None = None
    first_annual_list_filed_date: date | None = None
    first_annual_list_status_verified: bool = False
    first_annual_list_status_evidence_ref: str | None = None
    first_annual_list_status_verified_at: date | None = None
    first_annual_list_status_verified_by: str | None = None
    annual_list_filed: bool | None = None
    annual_list_filed_date: date | None = None
    annual_list_filing_status_verified: bool = False
    annual_list_filing_status_evidence_ref: str | None = None
    annual_list_filing_status_verified_at: date | None = None
    annual_list_filing_status_verified_by: str | None = None
    agm_extension_granted_until: date | None = None
    agm_extension_application_date: date | None = None
    agm_extension_verified: bool = False
    agm_extension_evidence_ref: str | None = None
    agm_extension_verified_at: date | None = None
    agm_extension_verified_by: str | None = None
    agm_held_this_cycle: bool | None = None
    agm_held_without_audit: bool | None = None
    agm_scheduled_date: Optional[date] = None
    notice_sent_date: Optional[date] = None
    short_notice_consent_obtained: bool | None = None
    short_notice_consent_verified: bool = False
    short_notice_consent_evidence_ref: str | None = None
    members_present_at_agm: int | None = None
    # Section 85(1)(গ) is only the default where the Articles do not provide otherwise.
    agm_quorum_required: int | None = None
    agm_quorum_basis_verified: bool = False
    agm_attendance_verified: bool = False
    agm_attendance_evidence_ref: str | None = None
    agm_quorum_evidence_ref: str | None = None
    auditor_reappointed_at_agm: bool | None = None
    auditor_reappointment_verified: bool = False
    auditor_reappointment_evidence_ref: str | None = None
    accounts_adopted_at_agm: bool | None = None
    agm_minutes_prepared: bool | None = None
    first_auditor_appointed: bool | None = None
    first_auditor_appointment_date: Optional[date] = None
    auditor_appointment_info_received_date: Optional[date] = None
    first_auditor_appointment_verified: bool = False
    first_auditor_appointment_evidence_ref: str | None = None
    first_auditor_appointment_verified_at: date | None = None
    first_auditor_appointment_verified_by: str | None = None
    audit_complete: bool | None = None
    audit_completion_verified: bool = False
    audit_completion_evidence_ref: str | None = None
    audit_completion_verified_at: date | None = None
    audit_completion_verified_by: str | None = None
    last_audit_signed_date: Optional[date] = None
    audit_in_progress: bool = False
    auditor_name: Optional[str] = None
    auditor_firm_reg_no: Optional[str] = None
    last_return_filed_year: Optional[int] = None
    unfiled_returns_count: int | None = None
    annual_return_filed: bool | None = None
    annual_return_filing_status_verified: bool = False
    annual_return_filing_status_evidence_ref: str | None = None
    annual_return_filing_status_verified_at: date | None = None
    annual_return_filing_status_verified_by: str | None = None
    annual_return_content_complete: bool | None = None
    annual_return_filed_date: Optional[date] = None
    schedule_x_attached: bool = False
    balance_sheet_attached: bool = False
    profit_loss_attached: bool = False
    directors_list_attached: bool = False
    shareholders_list_attached: bool = False
    director_changes: List[DirectorChange] = field(default_factory=list)
    current_director_count: int | None = None
    directors_verified: bool = False
    directors_verification_evidence_ref: str | None = None
    directors_verified_at: date | None = None
    directors_verified_by: str | None = None
    is_private_subsidiary_of_public_company: bool | None = None
    subsidiary_status_verified: bool = False
    subsidiary_status_evidence_ref: str | None = None
    subsidiary_status_verified_at: date | None = None
    subsidiary_status_verified_by: str | None = None
    minimum_directors_met: bool | None = None
    shareholder_change_date: Optional[date] = None
    form_xv_filed: bool | None = None
    form_xv_filed_date: Optional[date] = None
    last_allotment_date: Optional[date] = None
    share_certificates_issued: bool | None = None
    share_certificates_issued_date: Optional[date] = None
    authorized_capital_bdt: float = 0.0
    paid_up_capital_bdt: float = 0.0
    paid_up_ge_authorized: bool | None = None
    share_transfers: List[ShareTransfer] = field(default_factory=list)
    share_compliance_events: List[ShareComplianceEventEvidence] = field(default_factory=list)
    registered_office_address: str = ""
    registered_office_change_date: Optional[date] = None
    form_vi_filed: bool = False
    form_vi_filed_date: Optional[date] = None
    aoa_transfer_restriction: bool = False
    has_foreign_shareholder: bool = False
    foreign_shareholding_pct: float = 0.0
    is_dormant: bool = False
    is_fdi_registered: bool = False
    fdi_registration_date: Optional[date] = None
    bida_registered: bool = False
    maintained_registers: List[str] = field(default_factory=lambda: ["members", "directors", "charges", "transfers", "debentures", "minutes_agm", "minutes_board"])
    register_of_members_maintained: bool = False
    register_of_directors_maintained: bool = False
    register_of_charges_maintained: bool = False
    minutes_book_agm_maintained: bool = False
    minutes_book_board_maintained: bool = False
    register_location: str = "registered_office"
    # Independent evidence fact; never infer approval from register_location.
    register_at_approved_location: bool | None = None
    capital_increase_date: Optional[date] = None
    capital_increase_resolution: bool | None = None
    capital_increase_special_resolution: bool = False
    form_iv_filed: bool | None = None
    form_iv_filed_date: Optional[date] = None
    form_iii_filed: bool | None = None
    form_iii_filed_date: Optional[date] = None
    # ── Board meeting (Section 95, 96, 89) ──
    last_board_meeting_date: Optional[date] = None
    board_meeting_notice_given: bool | None = None
    board_minutes_prepared: bool | None = None
    # ── Accounts (Section 181, 183, 190) ──
    financial_statements_presented: bool | None = None
    financial_statements_filed: bool | None = None
    books_of_account_kept: bool | None = None
    # ── Director extended (Section 93, 104, 110) ──
    director_consent_filed: bool | None = None
    director_office_of_profit: bool = False
    managing_director_appointment_date: Optional[date] = None
    # ── Members (Section 222) ──
    member_count: int | None = None
    below_minimum_members_since: date | None = None
    company_operating: bool | None = None
    # ── Business commencement (Section 150) ──
    business_commencement_declaration_filed: bool | None = None
    section150_prospectus_issued: bool | None = None
    section150_applicability_verified: bool = False
    section150_applicability_evidence_ref: str | None = None
    business_commencement_declaration_verified: bool = False
    business_commencement_declaration_evidence_ref: str | None = None
    charges: List[ChargeEvent] = field(default_factory=list)
    special_resolution_date: Optional[date] = None
    special_resolution_filed: bool = False
    special_resolution_filed_date: Optional[date] = None
    encashment_certificate_uploaded: bool = False
    encashment_certificate_date: Optional[date] = None
    remittance_amount_usd: float = 0.0
    rjsc_status: str = "ACTIVE"
    rjsc_strike_off_notice_date: Optional[date] = None
    on_rjsc_strike_off_list: bool = False
    last_rjsc_compliance_date: Optional[date] = None
    tin_obtained: bool | None = None
    tin_number: Optional[str] = None
    vat_registered: bool | None = None
    vat_number: Optional[str] = None
    last_tax_return_filed: Optional[date] = None
    trade_license_obtained: bool | None = None
    trade_license_expiry: Optional[date] = None
    last_tax_return_filed_year: Optional[int] = None
    tax_return_filed_for_current_fy: bool | None = None
    advance_tax_q1_paid: bool | None = None
    advance_tax_q2_paid: bool | None = None
    advance_tax_q3_paid: bool | None = None
    advance_tax_q4_paid: bool | None = None
    tds_deposited_up_to_date: bool = True
    last_tds_deposit_date: Optional[date] = None
    last_vat_return_filed: Optional[date] = None
    vat_annual_return_filed_for_fy: bool | None = None
    minimum_tax_paid: bool = True
    tax_clearance_obtained: bool = False
    tax_return_deadline_extended: bool = False
    any_director_disqualified: bool = False
    disqualification_details: List[str] = field(default_factory=list)
    # P0 LEGAL FIX: Structured disqualification grounds per Section 94.
    # Each entry must specify: ground_type, director_name, evidence_ref,
    # authority, effective_date. Without verified evidence, DEF-001
    # must NOT auto-trigger BLACK — it falls back to NOT_EVALUATED.
    # Ground types: UNSOUND_MIND, UNDISCHARGED_INSOLVENT,
    # PENDING_INSOLVENCY, UNPAID_CALL, MINOR, AOA_PRESCRIBED
    disqualification_grounds: List[dict] = field(default_factory=list)
    penalty_notices_received: int | None = 0
    penalty_notices_resolved: int | None = 0
    moa_aoa_filed: bool | None = None
    # Stored legacy booleans are not proof of registry verification.
    moa_aoa_verified: bool = False
    moa_aoa_evidence_ref: str | None = None
    moa_aoa_verified_at: date | None = None
    moa_aoa_verified_by: str | None = None
    annual_turnover_bdt: float = 0.0
    name_change_pending: bool = False
    name_change_date: Optional[date] = None
    name_change_sr_passed: bool = False
    object_clause_change_pending: bool = False
    object_clause_change_date: Optional[date] = None
    aoa_alteration_pending: bool = False
    aoa_alteration_date: Optional[date] = None
    capital_reduction_pending: bool = False
    capital_reduction_date: Optional[date] = None
    capital_reduction_court_order_obtained: bool = False
    # ── Insolvency (Bankruptcy Act 1997) ──
    winding_up_petition_filed: bool = False
    winding_up_petition_date: Optional[date] = None
    liquidator_appointed: bool = False
    court_ordered_winding_up: bool = False
    # ── Labour Act 2006 / Labour Rules 2015 licensing evidence ──
    # Manufacturing status is a fact, not the licensing-applicability predicate.
    is_manufacturing: bool | None = None
    # Backward-compatible field name: this represents the reviewed s.326/r.354
    # licence requirement for the actual establishment category, not only factories.
    factory_license_required_by_direction: bool | None = None
    # Legacy field names retained for compatibility; these represent the
    # s.326/r.354 labour licence for the reviewed establishment, not only a factory.
    factory_license_obtained: bool | None = None
    factory_license_expiry: Optional[date] = None
    labour_establishment_category: Optional[str] = None
    labour_license_scope_verified: bool = False
    labour_license_scope_evidence_ref: Optional[str] = None
    labour_license_scope_verified_at: Optional[date] = None
    labour_license_scope_verified_by: Optional[str] = None
    labour_license_status_verified: bool = False
    labour_license_status_evidence_ref: Optional[str] = None
    labour_license_status_verified_at: Optional[date] = None
    labour_license_status_verified_by: Optional[str] = None
    worker_compensation_filed: bool | None = None
    labour_court_order_pending: bool = False
    # -- Additional Companies Act 1994 --
    agm_adjourned_without_notice: bool = False
    register_of_directors_interests: bool | None = None
    register_of_contracts: bool | None = None
    # Section 130(1)/(3) review prompts are applicable only after a covered
    # contract/arrangement has been independently verified. Generic register
    # booleans alone do not establish that statutory trigger.
    s130_1_covered_transaction_verified: bool = False
    s130_1_covered_transaction_evidence_ref: str | None = None
    voluntary_winding_up: bool = False
    investigation_order: bool = False
    # -- BSEC Corporate Governance Code 2023 --
    bsec_listed: bool | None = None
    bsec_quarterly_report_filed: bool | None = None
    cg_certificate_obtained: bool | None = None
    board_independent_director: bool | None = None
    audit_committee_established: bool | None = None
    # -- Bangladesh Bank / Foreign Exchange --
    foreign_exchange_violation: bool = False
    # 85-rule workpack fields that were not previously exposed to the evaluator.
    # None is intentional: missing information must remain unknown, never false.
    RJSC_form_version: str | None = None
    active_black_flags: int | None = None
    active_red_flags: int | None = None
    active_yellow_flags: int | None = None
    agm_date: date | None = None
    agm_held: bool | None = None
    agm_scheduled: date | None = None
    alternative_location_notified: bool | None = None
    aoa_alteration: bool | None = None
    appointment_date: date | None = None
    appointment_delay_days: int | None = None
    articles_authority_evidence_ref: str | None = None
    articles_clause_evidence_ref: str | None = None
    authority: str | None = None
    board_approved: bool | None = None
    board_meeting_held: bool | None = None
    business_commenced: bool | None = None
    company_consent_given: bool | None = None
    declaration_filed: bool | None = None
    capital_increase: bool | None = None
    capital_increase_event_verified: bool | None = None
    capital_reduction: bool | None = None
    cessation_date: date | None = None
    charge_created: bool | None = None
    charge_creation_date: date | None = None
    consent_evidence_ref: str | None = None
    consent_filed: bool | None = None
    consent_filed_date: date | None = None
    consent_verified: bool | None = None
    consent_verified_at: date | None = None
    consent_verified_by: str | None = None
    continuing_status: str | None = None
    creation_date_evidence_ref: str | None = None
    departed_director_on_register: bool | None = None
    departure_date: date | None = None
    departure_delay_days: int | None = None
    director_appointed: bool | None = None
    director_change_unfiled_over_1_year: bool | None = None
    director_departed: bool | None = None
    director_holds_office_of_profit: bool | None = None
    director_name: str | None = None
    effective_date: date | None = None
    evidence_ref: str | None = None
    form_117_filed: bool | None = None
    form_viii_filed: bool | None = None
    form_xii_evidence_ref: str | None = None
    form_xii_filed: bool | None = None
    form_xii_status_verified: bool | None = None
    form_xii_verified_at: date | None = None
    form_xii_verified_by: str | None = None
    form_xviii_filed_date: date | None = None
    form_xviii_filing_evidence_ref: str | None = None
    has_black_override: bool | None = None
    has_held_first_agm: bool | None = None
    instrument_category: str | None = None
    instrument_evidence_ref: str | None = None
    instrument_lodged_date: date | None = None
    instrument_recorded: bool | None = None
    is_active: bool | None = None
    is_irregular: bool | None = None
    legal_review_required: bool | None = None
    managing_director_appointed: bool | None = None
    name_change: bool | None = None
    object_clause_change: bool | None = None
    pre_override_score: int | None = None
    quorum_required: int | None = None
    refusal_notice_evidence_ref: str | None = None
    refusal_notice_sent: bool | None = None
    registered_office_changed: bool | None = None
    registrability_evidence_ref: str | None = None
    registrar_extension_evidence_ref: str | None = None
    registration_refused: bool | None = None
    rjsc_registry_search_result: str | None = None
    satisfaction_evidence_ref: str | None = None
    satisfaction_filed_date: date | None = None
    satisfaction_filing_evidence_ref: str | None = None
    share_transfer: bool | None = None
    shareholder_resolution_evidence_ref: str | None = None
    shares_allotted: bool | None = None
    stamp_duty_applicability_verified: bool | None = None
    stamp_duty_evidence_ref: str | None = None
    stamp_duty_paid: bool | None = None
    transfer_registered: bool | None = None

    # Internal trust metadata populated only from fresh, independently verified
    # document-backed or structured source-reference CompanyFact rows.
    # It is not user-writable and never inferred from legacy DB booleans.
    verified_fact_keys: frozenset[str] = field(default_factory=frozenset)
    verified_fact_context: Dict[str, Dict[str, Any]] = field(default_factory=dict, repr=False)
    # Production evaluation binds every emitted rule to the LegalRule catalogue.
    # Direct pure-engine tests may omit this snapshot; service evaluations must set it.
    catalogue_binding_required: bool = False
    catalogue_rule_versions: Dict[str, str] = field(default_factory=dict)
    catalogue_rule_active: Dict[str, bool] = field(default_factory=dict)
    catalogue_rule_bases: Dict[str, str] = field(default_factory=dict)
    catalogue_identity_conflicts: Dict[str, Dict[str, Any]] = field(default_factory=dict, repr=False)
    legal_proposition_registry: Mapping[str, Any] | None = field(default=None, repr=False)
    qualified_legal_reviewer_ids: frozenset[str] = field(default_factory=frozenset)
    # These values must be populated from the persisted release register, never
    # from request payloads or environment configuration. Defaults are closed.
    legal_release_authorized: bool = False
    scoring_release_authorized: bool = False
    legal_proposition_load_failed: bool = False

@dataclass
class ScoreBreakdown:
    agm_score: int | None
    audit_score: int | None
    return_score: int | None
    director_score: int | None
    shareholding_score: int | None
    capital_score: int | None
    office_score: int | None
    register_score: int | None
    tax_score: int | None
    raw_total: int | None
    final_score: int | None
    override_applied: bool
    override_reason: Optional[str]
    risk_band: Severity
    exposure_band: ExposureBand | None
    revenue_tier: RevenueTier
    active_flag_count: int
    coverage: float
    black_flag_count: int
    red_flag_count: int
    yellow_flag_count: int
    green_flag_count: int
    # Additional sub-scores for reconciliation
    bankruptcy_score: int | None = 0
    labour_score: int | None = 0
    bsec_score: int | None = 0
    fx_score: int | None = 0
    escalation_score: int | None = 0
    score_hash: str = ""
    category_deductions: Dict[str, int] = field(default_factory=dict)
    coverage_basis: str = "WEIGHTED_PROFILE_INPUT_COMPLETENESS"
    scoring_spec_version: str = SCORING_SPEC_VERSION

@dataclass
class EngineOutput:
    company_id: str
    evaluation_date: date
    engine_version: str
    ilrmf_version: str
    flags: List[ComplianceFlag]
    score_breakdown: ScoreBreakdown
    lifecycle_stage: LifecycleStage
    rescue_sequence: List[Dict[str, Any]]
    fdi_module_active: bool
    tax_module_active: bool
    # One auditable disposition for every engine finding, including no-action
    # reasons and evidence/release-gate blocks.
    rescue_dispositions: List[Dict[str, Any]] = field(default_factory=list)

# ═══════════════════════════════════════════════════════════════════════
# BANGLADESH COMPANIES ACT 1994 CONSTANTS
# ═══════════════════════════════════════════════════════════════════════

FY_END_AGM_DEADLINE_DAYS = 182
AGM_NOTICE_MINIMUM_DAYS = 21
PRIVATE_COMPANY_QUORUM_SMALL = 2   # Section 85(1)(গ): private company with ≤6 members
PRIVATE_COMPANY_QUORUM_LARGE = 3   # Section 85(1)(গ): private company with >6 members
PRIVATE_COMPANY_QUORUM = PRIVATE_COMPANY_QUORUM_SMALL  # backward compat alias
ANNUAL_RETURN_DEADLINE_DAYS = 21   # Companies Act 1994, Section 36 (Schedule X)
DIRECTOR_FILING_DEADLINE_DAYS = 14
SHARE_CERTIFICATE_DEADLINE_DAYS = 90
REGISTERED_OFFICE_DEADLINE_DAYS = 28
# P0 LEGAL FIX: Section 210(6) says "within one month" — this is a
# CALENDAR MONTH, not 30 days. A calendar month from Jan 15 = Feb 15;
# from Jan 31 = Feb 28/29 (last day of month). Using 30 days would be
# legally incorrect for months with 28/29/31 days. We now compute the
# deadline by adding one calendar month to the incorporation date.
FIRST_AUDITOR_DEADLINE_DAYS = 30  # DEPRECATED: kept for backward compat, use _add_one_month()
CHARGE_REGISTRATION_DEADLINE_DAYS = 21  # Section 159(1): charge registration within 21 days of creation
ALLOTMENT_FILING_DEADLINE_DAYS = 60  # Section 151: return of allotment
CAPITAL_INCREASE_NOTICE_DEADLINE_DAYS = 15  # Section 56: notice of increase
SPECIAL_RESOLUTION_DEADLINE_DAYS = 15  # Companies Act 1994, Section 88 (15 days)

REQUIRED_REGISTERS = [
    "members", "charges", "transfers", "debentures",
    "minutes_agm", "minutes_board",
]
# Director particulars are an RJSC filing event under Section 115, not an
# internal register inferred from maintained_registers. DIR-001 evaluates
# Form XII separately when a director appointment/change event exists.
CORE_REGISTERS = ["members", "charges", "minutes_agm", "minutes_board"]

# Product-owner-authorized BLACK override allowlist. A BLACK label alone is
# never sufficient: the rule must also be in the product scoring allowlist and
# the finding must be active, applicable, evidence-supported and a violation.
# INC-003 is the only engine rule currently emitted with is_black_override=True
# as a company-law finding. ESC-003 is an internal escalation surcharge, not a
# source finding, and is intentionally excluded from PRODUCT_SCORING_RULE_IDS.
AUTHORIZED_BLACK_OVERRIDE_RULE_IDS: frozenset[str] = frozenset({"INC-003"})

# Backward-compatible alias; never use this set to grant authorization.
BLACK_OVERRIDE_RULES: set[str] = set()

# Authoritative category caps and allocation live in canonical_architecture.scoring_spec.

# ═══════════════════════════════════════════════════════════════════════
# PRODUCT SCORING RELEASE AND LEGAL VERIFICATION STATUS
# ═══════════════════════════════════════════════════════════════════════
# Product scoring eligibility is controlled separately by PRODUCT_SCORING_RULE_IDS
# and the force-off kill switch. Product configuration is not legal approval.
#
# VERIFIED_RULE_IDS is the rule-specific primary-source verification, qualified
# Bangladesh legal-practitioner review, and authorised product-owner disposition
# allowlist. A qualified reviewer may be internal or external; independent external
# counsel is not a separate gate. Product-owner attestation alone is insufficient.
# Each entry requires authenticated source evidence, operative interval, applicability,
# reviewer qualification, source digest and separate product-owner disposition.
# Keep empty until those records exist.
VERIFIED_RULE_IDS: frozenset[str] = frozenset()

# Product catalogue: all 85 owner-approved rules remain available for deterministic
# evaluation and visibility. Customer-facing scoring remains withheld until the explicit
# release switch is enabled AND every RJSC-scoped product rule is source-verified.
PRODUCT_SCORING_RULE_IDS: frozenset[str] = frozenset({
    "ACC-001",
    "ACC-002",
    "ACC-003",
    "AGM-001",
    "AGM-002",
    "AGM-003",
    "AGM-004",
    "AGM-005",
    "AGM-006",
    "AGM-007",
    "AR-001",
    "AR-002",
    "AR-003",
    "AR-004",
    "AUD-001",
    "AUD-002",
    "AUD-003",
    "AUD-004",
    "AUD-005",
    "BNK-001",
    "BNK-002",
    "BNK-003",
    "BOD-001",
    "BOD-002",
    "BOD-003",
    "BSEC-001",
    "BSEC-002",
    "BSEC-003",
    "BSEC-004",
    "CAP-001",
    "CAP-002",
    "CAP-003",
    "CAP-004",
    "CHG-001",
    "DEF-001",
    "DEF-002",
    "DIR-001",
    "DIR-002",
    "DIR-003",
    "DIR-004",
    "DIR-005",
    "DIR-006",
    "DIR-007",
    "DIR-008",
    "DIR-010",
    "ESC-001",
    "ESC-002",
    "ESC-003",
    "ESC-004",
    "ESC-005",
    "FX-001",
    "INC-001",
    "INC-003",
    "INC-004",
    "INC-005",
    "INC-006",
    "INC-007",
    "LBR-001",
    "LBR-002",
    "LBR-003",
    "MEM-001",
    "OFF-001",
    "REG-001",
    "REG-002",
    "REG-003",
    "SH-001",
    "SH-002",
    "SH-003",
    "STR-001",
    "STR-002",
    "STR-003",
    "TAX-001",
    "TAX-002",
    "TAX-003",
    "TAX-004",
    "TL-001",
    "TL-002",
    "TR-001",
    "TR-002",
    "TR-003",
    "TR-004",
    "TR-005",
    "TR-006",
    "VAT-002",
    "VAT-003",
})

# The same 85 product-approved rules may contribute configured deductions,
# but only for evidence-supported, applicable, confirmed violations. This
# allowlist does not independently verify statutory propositions.
SCORE_DEDUCTION_RULE_IDS: frozenset[str] = frozenset({
    "ACC-001",
    "ACC-002",
    "ACC-003",
    "AGM-001",
    "AGM-002",
    "AGM-003",
    "AGM-004",
    "AGM-005",
    "AGM-006",
    "AGM-007",
    "AR-001",
    "AR-002",
    "AR-003",
    "AR-004",
    "AUD-001",
    "AUD-002",
    "AUD-003",
    "AUD-004",
    "AUD-005",
    "BNK-001",
    "BNK-002",
    "BNK-003",
    "BOD-001",
    "BOD-002",
    "BOD-003",
    "BSEC-001",
    "BSEC-002",
    "BSEC-003",
    "BSEC-004",
    "CAP-001",
    "CAP-002",
    "CAP-003",
    "CAP-004",
    "CHG-001",
    "DEF-001",
    "DEF-002",
    "DIR-001",
    "DIR-002",
    "DIR-003",
    "DIR-004",
    "DIR-005",
    "DIR-006",
    "DIR-007",
    "DIR-008",
    "DIR-010",
    "ESC-001",
    "ESC-002",
    "ESC-003",
    "ESC-004",
    "ESC-005",
    "FX-001",
    "INC-001",
    "INC-003",
    "INC-004",
    "INC-005",
    "INC-006",
    "INC-007",
    "LBR-001",
    "LBR-002",
    "LBR-003",
    "MEM-001",
    "OFF-001",
    "REG-001",
    "REG-002",
    "REG-003",
    "SH-001",
    "SH-002",
    "SH-003",
    "STR-001",
    "STR-002",
    "STR-003",
    "TAX-001",
    "TAX-002",
    "TAX-003",
    "TAX-004",
    "TL-001",
    "TL-002",
    "TR-001",
    "TR-002",
    "TR-003",
    "TR-004",
    "TR-005",
    "TR-006",
    "VAT-002",
    "VAT-003",
})

# Product owner-controlled release switch. Default OFF. The switch is necessary
# but not sufficient: legal_score_is_released(company) also requires scope parity and
# source verification plus authorised product-owner disposition for every
# RJSC-scoped product rule.
LEGAL_SCORE_RELEASE_FORCE_OFF: bool = os.getenv("LEGAL_SCORE_RELEASE_FORCE_OFF", "true").strip().lower() in {"true", "1", "yes", "on"}


def persisted_scoring_approval_snapshot_complete(company) -> bool:
    """Require a current persisted approval for every RJSC product scoring rule.

    This is deliberately independent of current findings: a rule without an
    adverse finding still needs an approved, current legal proposition before
    the product can publish a company score. Candidate/in-process metadata,
    missing DB rows, revoked reviewers and expired approvals all fail closed.
    """
    if getattr(company, "legal_proposition_load_failed", False):
        return False
    registry = getattr(company, "legal_proposition_registry", None)
    reviewer_ids = getattr(company, "qualified_legal_reviewer_ids", None)
    if not isinstance(registry, Mapping) or not registry or not reviewer_ids:
        return False
    from canonical_architecture.legal_proposition import proposition_authorization_status

    required_rule_ids = PRODUCT_SCORING_RULE_IDS.intersection(RJSC_IN_SCOPE_RULE_IDS)
    if not required_rule_ids:
        return False
    for rule_id in sorted(required_rule_ids):
        try:
            approval = proposition_authorization_status(
                rule_id,
                qualified_legal_reviewer_ids=frozenset(reviewer_ids),
                proposition_registry=registry,
                require_persisted=True,
            )
        except Exception:
            return False
        if not isinstance(approval, dict) or approval.get("authorized") is not True:
            return False
    return True


def legal_score_is_released(company=None) -> bool:
    """Fail closed unless the persisted company adjudication authorizes scoring.

    The environment variable is a force-off kill switch only. It cannot grant
    release. The in-memory candidate catalogue and VERIFIED_RULE_IDS are not
    authorization sources; the runtime-loaded persisted proposition snapshot
    and its explicit register-level authorization fields are mandatory.
    """
    if LEGAL_SCORE_RELEASE_FORCE_OFF is True or company is None:
        return False
    try:
        from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
        assert_rjsc_scope_parity(STATUTORY_RULE_REGISTRY)
        if getattr(company, "legal_release_authorized", None) is not True:
            return False
        if getattr(company, "scoring_release_authorized", None) is not True:
            return False
        if getattr(company, "legal_proposition_load_failed", False) is True:
            return False
        registry = getattr(company, "legal_proposition_registry", None)
        reviewers = getattr(company, "qualified_legal_reviewer_ids", None)
        if not isinstance(registry, Mapping) or not registry:
            return False
        if not reviewers:
            return False
        return persisted_scoring_approval_snapshot_complete(company)
    except Exception:
        # Missing, unreadable, malformed or inconsistent register: no release.
        return False


def rescue_registry_integrity_failure(referenced_rule_ids) -> bool:
    """Return whether production registry integrity blocks rescue authorization.

    The production statutory registry is the only source of valid rule
    identities: a rule id is authorizable only as a valid production id, and
    every rule id this workflow references must be one. Scope parity must
    hold exactly, and any referenced id missing from the production registry
    is an integrity failure.

    This is distinct from a paused release switch: a paused switch keeps
    score-independent rescue authorization per the approved contract, while
    an integrity failure fails closed and blocks action.
    """
    try:
        from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
        registry_ids = frozenset(STATUTORY_RULE_REGISTRY)
        assert_rjsc_scope_parity(STATUTORY_RULE_REGISTRY)
    except Exception:
        return True
    for rule_id in referenced_rule_ids:
        if not isinstance(rule_id, str) or rule_id not in registry_ids:
            return True
    return False


REVENUE_TIER_MAP = {
    Severity.GREEN: RevenueTier.COMPLIANCE_PACKAGE,
    Severity.YELLOW: RevenueTier.COMPLIANCE_PACKAGE,
    Severity.RED: RevenueTier.STRUCTURED_REGULARIZATION,
    Severity.BLACK: RevenueTier.CORPORATE_RESCUE,

    Severity.NOT_EVALUATED: RevenueTier.COMPLIANCE_PACKAGE,
}

FOREIGN_WORK_PERMIT_THRESHOLD_USD = 50000
BIDA_ADVANTAGE_THRESHOLD_USD = 100000
# VAT registration and turnover-tax enlistment are separate regimes.
# Operative VAT Act as amended by VAT Amendment Act 2026 (Act 77/2026):
# registration threshold BDT 50 lakh; turnover-tax enlistment threshold BDT 30 lakh.
# Annual turnover alone does not establish rolling 12-month turnover, mandatory
# registration category, tax period or breach. Findings remain NOT_EVALUATED.
_VAT_REGISTRATION_THRESHOLD_BDT = 5000000
_VAT_TURNOVER_TAX_ENLISTMENT_THRESHOLD_BDT = 3000000


_COVERAGE_FIELDS: dict[str, float] = {
    # Essential company classification and registration facts.
    "company_type":             2.0,
    "incorporation_date":       2.0,
    # Core annual compliance history.
    "last_agm_date":            2.0,
    "last_audit_signed_date":   2.0,
    "last_return_filed_year":   2.0,
    "first_auditor_appointed":  1.0,
    "annual_return_filed":      1.0,
    # RJSC-relevant governance and statutory-record position only.
    # Tax, VAT, labour, licensing and other external-regulator inputs are
    # intentionally excluded from RJSC score coverage.
    "current_director_count":   0.5,
    "member_count":             0.5,
    "register_of_members_maintained": 1.0,
    "register_of_directors_maintained": 1.0,
    "register_of_charges_maintained": 1.0,
    "minutes_book_agm_maintained": 1.0,
    "minutes_book_board_maintained": 1.0,
}


def _input_coverage(company) -> float:
    """Weighted completeness of fresh, evidence-backed company-profile inputs.

    Only keys supplied by the internal fresh VERIFIED document-fact allowlist
    count. Legacy profile verification booleans and evidence-reference strings
    are not a substitute for a current CompanyFact provenance record.
    """
    verified = set(getattr(company, "verified_fact_keys", ()) or ())
    if not {"company_type", "incorporation_date"}.issubset(verified):
        return 0.0
    total_weight = sum(_COVERAGE_FIELDS.values())
    known_weight = 0.0
    for field_name, weight in _COVERAGE_FIELDS.items():
        value = getattr(company, field_name, None)
        if value is None or field_name not in verified:
            continue
        if field_name in {"member_count", "current_director_count"}:
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                continue
        known_weight += weight
    return min(1.0, known_weight / total_weight)

def _rjsc_score_profile_inputs(company: CompanyProfile) -> dict[str, Any]:
    """Hash only facts and catalogue identity that can affect RJSC scoring.

    Non-RJSC profile fields, verified-fact keys, and catalogue metadata are
    intentionally excluded. Their raw findings may remain available from the
    evaluator, but they cannot perturb an RJSC score hash.
    """
    verified_keys = set(getattr(company, "verified_fact_keys", ()) or ())
    payload: dict[str, Any] = {
        "company_id": company.company_id,
        "first_agm_date": (
            company.first_agm_date
            if (
                company.first_agm_date is not None
                and "first_agm_date" in verified_keys
                and company.first_agm_date_verified is True
                and company.first_agm_date_evidence_ref
                and company.first_agm_date_verified_at is not None
                and company.first_agm_date_verified_by
            )
            else None
        ),
        "first_agm_date_evidence_ref": (
            company.first_agm_date_evidence_ref
            if "first_agm_date" in verified_keys else None
        ),
        "company_name": company.company_name,
        "company_type": company.company_type,
        "incorporation_date": company.incorporation_date,
        "financial_year_end": company.financial_year_end,
        # AGM first-event date changes statutory deadline calculations and must
        # participate in evaluation identity even when the resulting score is unchanged.
        "coverage_inputs": {
            field_name: getattr(company, field_name, None)
            for field_name in _COVERAGE_FIELDS
        },
        "verified_fact_keys": sorted(
            set(getattr(company, "verified_fact_keys", ()) or ())
            & set(_COVERAGE_FIELDS)
        ),
        "catalogue_binding_required": bool(company.catalogue_binding_required),
    }
    for field_name in (
        "catalogue_rule_versions",
        "catalogue_rule_active",
        "catalogue_rule_bases",
        "catalogue_identity_conflicts",
    ):
        values = getattr(company, field_name, {}) or {}
        payload[field_name] = {
            rule_id: value
            for rule_id, value in values.items()
            if is_rjsc_rule_in_scope(str(rule_id))
        }
    return payload


def _rjsc_scoring_categories() -> set[str]:
    """Categories that contain at least one in-scope RJSC rule."""
    return {
        category
        for category, (_cap, prefixes) in CATEGORY_CAPS.items()
        if any(rule_id.startswith(prefixes) for rule_id in RJSC_IN_SCOPE_RULE_IDS)
    }



class NLCRuleEngine:
    _ESC_RULE_IDS: frozenset = frozenset({"ESC-001", "ESC-002", "ESC-003"})

    def __init__(self, today: date | None = None):
        self._default_today = today
        self.today = today or business_date_today()
        self._flags: List[ComplianceFlag] = []

    @staticmethod
    def _facts_share_evidence_context(
        company: CompanyProfile, first_key: str, second_key: str
    ) -> bool:
        """Require two facts used for one finding to share a document or source reference."""
        contexts = getattr(company, "verified_fact_context", {}) or {}
        first = contexts.get(first_key) or {}
        second = contexts.get(second_key) or {}
        first_document = first.get("document_id")
        second_document = second.get("document_id")
        if first_document and second_document and first_document == second_document:
            return True
        first_source = first.get("source_reference")
        second_source = second.get("source_reference")
        return bool(first_source and second_source and first_source == second_source)

    @staticmethod
    def _fact_has_evidence_context(company: CompanyProfile, fact_key: str) -> bool:
        """Require a document or source reference for a verified fact."""
        contexts = getattr(company, "verified_fact_context", {}) or {}
        context = contexts.get(fact_key) or {}
        return bool(context.get("document_id") or context.get("source_reference"))

    def evaluate(self, company: CompanyProfile, today: date | None = None) -> EngineOutput:
        """Evaluate a company profile. Thread-safety: create a fresh NLCRuleEngine() per call — self._flags is instance state."""
        self._flags = []
        self._rule_versions = dict(company.catalogue_rule_versions or {})
        self._rule_active = dict(company.catalogue_rule_active or {})
        self._rule_bases = dict(company.catalogue_rule_bases or {})
        self._catalogue_binding_required = company.catalogue_binding_required is True
        self.today = today or self._default_today or business_date_today()

        # NLC's RJSC assessment product is restricted to private limited
        # companies. Do not run public, one-person or foreign-branch profiles
        # through RJSC rules, scoring, risk or rescue workflows.
        company_type = str(getattr(company.company_type, "value", company.company_type)).upper()
        classification_review_required = (
            getattr(company, "private_company_classification_review_required", False) is True
        )
        classification_verified = (
            getattr(company, "private_company_classification_verified", False) is True
        )
        if company_type != "PRIVATE_LIMITED" or (
            classification_review_required and not classification_verified
        ):
            blocked_profile = replace(company, legal_proposition_load_failed=True)
            score = self._calculate_score([], blocked_profile)
            score.override_reason = (
                "COMPANY_TYPE_OUT_OF_SCOPE"
                if company_type != "PRIVATE_LIMITED"
                else "PRIVATE_COMPANY_CLASSIFICATION_UNVERIFIED"
            )
            return EngineOutput(
                company_id=company.company_id,
                evaluation_date=self.today,
                engine_version=RULE_ENGINE_VERSION,
                ilrmf_version=ILRMF_VERSION,
                flags=[],
                score_breakdown=score,
                lifecycle_stage=self._determine_lifecycle_stage(company),
                rescue_sequence=[],
                fdi_module_active=False,
                tax_module_active=False,
                rescue_dispositions=[],
            )

        self._run_incorporation_rules(company)
        self._run_auditor_rules(company)
        self._run_agm_rules(company)
        self._run_annual_return_rules(company)
        self._run_director_rules(company)
        self._run_shareholder_rules(company)
        self._run_transfer_rules(company)
        self._run_register_rules(company)
        self._run_office_rules(company)
        self._run_capital_rules(company)
        self._run_insolvency_rules(company)
        self._run_labour_rules(company)
        self._run_companies_act_extended_rules(company)
        self._run_bsec_rules(company)
        self._run_fx_rules(company)
        self._run_tax_rules(company)
        self._run_board_meeting_rules(company)
        self._run_accounts_rules(company)
        self._run_structural_change_rules(company)
        self._run_escalation_rules(company)

        # Keep the full evaluator result available for audit and other regulatory
        # workflows. The RJSC scope registry controls only RJSC decision paths.
        rjsc_flags = filter_rjsc_items(self._flags)

        # One proposition gate is shared by compliance output and rescue authorization.
        # Candidate findings remain visible for review but cannot be treated as
        # adjudicated statutory findings until the proposition has authenticated
        # authority, resolved qualifications and a recorded adjudication.
        from canonical_architecture.legal_proposition import (
            assess_proposition_application,
            proposition_authorization_status,
            temporal_resolution_for_company_evaluation,
        )

        # No database snapshot means no legal authority. Never substitute
        # the in-process candidate registry for a missing or empty persisted
        # approval snapshot.
        persisted_registry_snapshot = getattr(
            company, "legal_proposition_registry", None
        )
        proposition_registry = (
            persisted_registry_snapshot
            if persisted_registry_snapshot is not None
            else {}
        )
        qualified_reviewer_ids: frozenset[str] = getattr(
            company, "qualified_legal_reviewer_ids", frozenset()
        )

        from canonical_architecture.private_limited_applicability import (
            is_private_limited_rule_assessment_eligible,
            private_limited_rule_applicability,
        )

        for flag in self._flags:
            scope_row = RJSC_RULE_SCOPE.get(flag.rule_id, {})
            if scope_row.get("scope_class") == "PARTIAL":
                detail = dict(flag.detail) if isinstance(flag.detail, dict) else {}
                detail.setdefault(
                    "candidate_state",
                    getattr(flag.state, "value", str(flag.state)),
                )
                detail.update(
                    {
                        "scope_class": "PARTIAL",
                        "scope_gate": "INFORMATIONAL_ONLY",
                        "score_eligible": False,
                        "risk_eligible": False,
                        "rescue_eligible": False,
                        "release_eligible": False,
                    }
                )
                # PARTIAL means informational-only, not automatically a
                # lawyer-judgment finding. Preserve the evaluator's candidate
                # state: an evidence gap remains UNKNOWN, while a genuinely
                # legal-interpretation issue may remain REQUIRES_LAWYER_JUDGMENT.
                detail.setdefault(
                    "candidate_eval_state",
                    str(flag.eval_state or "UNKNOWN"),
                )
                detail["breach_determined"] = False
                flag.detail = detail
                # A partial-scope prompt is not a statutory finding. Preserve
                # the evaluator's pre-gate candidate only as audit metadata;
                # the public state remains UNKNOWN and cannot drive risk,
                # scoring, or rescue workflows.
                flag.state = RuleState.UNKNOWN
                flag.eval_state = "UNKNOWN"
                flag.severity = Severity.NOT_EVALUATED
                flag.score_impact = 0
                flag.conditional_applies = False
                flag.is_black_override = False
                continue
            if not is_rjsc_rule_in_scope(flag.rule_id):
                continue
            applicability_record = private_limited_rule_applicability(flag.rule_id)
            applicability_approved = is_private_limited_rule_assessment_eligible(flag.rule_id)
            detail = dict(flag.detail or {})
            detail["private_limited_applicability"] = {
                "status": applicability_record.get("private_limited_applicability_status"),
                "assessment_eligible": applicability_approved,
                "registry_version": "PRIVATE_LIMITED_APPLICABILITY_2026-12-19.1",
            }
            flag.detail = detail
            # Legal authorization also governs non-scoring RJSC findings that
            # may enter rescue or counsel-review workflows. Scoring eligibility
            # remains independently restricted in _eligible_scoring_flags().
            proposition_gate = proposition_authorization_status(
                flag.rule_id,
                qualified_legal_reviewer_ids=qualified_reviewer_ids,
                proposition_registry=proposition_registry,
                require_persisted=True,
            )
            proposition = proposition_registry.get(flag.rule_id)
            detail = dict(flag.detail or {})
            temporal_resolution = None
            if proposition is not None:
                temporal_resolution = temporal_resolution_for_company_evaluation(
                    proposition, company
                )
                detail["legal_temporal_resolution"] = temporal_resolution
            application_assessment = None
            if proposition is not None and temporal_resolution is not None:
                verified_fact_keys = set(
                    getattr(company, "verified_fact_keys", frozenset()) or ()
                )
                conflicted_fact_keys = set(
                    getattr(company, "conflicted_fact_keys", frozenset()) or ()
                )
                required_fact_states = {
                    key: (
                        "CONFLICTED" if key in conflicted_fact_keys
                        else "VERIFIED" if key in verified_fact_keys
                        else "UNKNOWN"
                    )
                    for key in proposition.required_fact_keys
                }
                event_date_value = temporal_resolution.get("event_date")
                try:
                    event_date_value = (
                        date.fromisoformat(event_date_value)
                        if isinstance(event_date_value, str) else event_date_value
                    )
                except ValueError:
                    event_date_value = None
                application_assessment = assess_proposition_application(
                    proposition,
                    event_date=event_date_value if isinstance(event_date_value, date) else None,
                    required_fact_states=required_fact_states,
                    qualified_legal_reviewer_ids=qualified_reviewer_ids,
                )
                detail["legal_application_assessment"] = application_assessment
            temporal_selection_authorized = bool(
                temporal_resolution is not None
                and temporal_resolution.get("status") == "SELECTED"
                and temporal_resolution.get("event_date_verification_status") == "VERIFIED"
                and not temporal_resolution.get("unresolved_temporal_issues")
            )
            application_ready = bool(
                application_assessment is not None
                and application_assessment.get("status") == "READY_FOR_RULE_EVALUATION"
            )
            statutory_authorized = bool(
                applicability_approved
                and proposition_gate.get("authorized") is True
                and temporal_selection_authorized
                and application_ready
            )
            detail["legal_proposition"] = proposition_gate
            detail["legal_proposition_status"] = proposition_gate["status"]
            detail["statutory_finding_authorized"] = statutory_authorized
            if not statutory_authorized:
                detail.update({
                    "legal_validation_status": (
                        "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW"
                        if not applicability_approved
                        else "PENDING_REQUIRED_FACT_OR_EVIDENCE_VERIFICATION"
                        if proposition_gate.get("authorized") is True
                        and temporal_selection_authorized
                        else "PENDING_COMPANY_EVENT_DATE_TEMPORAL_SELECTION"
                        if proposition_gate.get("authorized") is True
                        else "PENDING_SOURCE_VERIFICATION_AND_OWNER_DISPOSITION"
                    ),
                    "candidate_severity": str(getattr(flag.severity, "value", flag.severity)),
                    "candidate_state": str(getattr(flag.state, "value", flag.state)),
                    "candidate_eval_state": flag.eval_state,
                    "candidate_score_impact": flag.score_impact,
                })
                # Preserve the evaluator's raw candidate only as audit detail.
                # Without a current persisted legal approval, it is not a
                # statutory breach, adverse state, or rescue trigger.
                if flag.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT):
                    flag.state = RuleState.UNKNOWN
                    flag.eval_state = "UNKNOWN"
                    flag.severity = Severity.NOT_EVALUATED
                    flag.score_impact = 0
                    flag.is_black_override = False
                detail["legal_finding_disposition"] = "UNVERIFIED_CANDIDATE_NOT_A_BREACH"
            if getattr(company, "legal_proposition_load_failed", False):
                # A database/permission/loader failure is an unavailable legal
                # authority snapshot, not a candidate finding or breach.
                flag.state = RuleState.UNKNOWN
                flag.eval_state = "UNKNOWN"
                flag.severity = Severity.NOT_EVALUATED
                flag.score_impact = 0
                detail["legal_validation_status"] = "LEGAL_APPROVAL_REGISTER_UNAVAILABLE"
                detail["legal_approval_load_failed"] = True
            flag.detail = detail

        # Coverage is calculated in _calculate_score via _input_coverage(company)

        stage = self._determine_lifecycle_stage(company)
        score = self._calculate_score(rjsc_flags, company)
        rescue = self._generate_rescue_sequence(company, rjsc_flags, score)
        rescue_dispositions = self._build_rescue_dispositions(
            rjsc_flags, score, rescue
        )

        fdi_active = company.has_foreign_shareholder or company.is_fdi_registered
        tax_active = not company.tin_obtained or not company.vat_registered

        return EngineOutput(
            company_id=company.company_id,
            evaluation_date=self.today,
            engine_version=RULE_ENGINE_VERSION,
            ilrmf_version=ILRMF_VERSION,
            flags=list(self._flags),
            score_breakdown=score,
            lifecycle_stage=stage,
            rescue_sequence=rescue,
            fdi_module_active=fdi_active,
            tax_module_active=tax_active,
            rescue_dispositions=rescue_dispositions,
        )

    # ───────────────────────────────────────────────────────────────────
    # MODULE 0: INCORPORATION
    # ───────────────────────────────────────────────────────────────────
    def _is_old_enough_to_assess(self, c: CompanyProfile) -> bool:
        """Issue 2 fix: returns True if company is >30 days old (enough to assess MoA filing).
        Returns False for fresh companies where False may just mean 'not yet assessed'."""
        if c.incorporation_date is None:
            return True  # If no incorporation date, allow the rule to fire
        days_old = (self.today - c.incorporation_date).days
        return days_old > 30

    def _run_incorporation_rules(self, c: CompanyProfile) -> None:
        # Issue 2 fix: only fire INC-001 if company is >30 days old.
        # P0 EVIDENCE SEMANTICS: MoA/AoA absence in NLC records is a DATA GAP,
        # not a confirmed legal breach. RJSC cannot register a company without
        # MoA/AoA (Section 23), so absence in NLC's database means the
        # documents haven't been uploaded/verified — not that they don't exist.
        # The correct state is NOT_EVALUATED, not RED.
        if not (
            c.moa_aoa_verified is True
            and bool(c.moa_aoa_evidence_ref)
            and c.moa_aoa_verified_at is not None
            and bool(c.moa_aoa_verified_by)
        ) and c.moa_aoa_filed is not True:
            self._add_flag(ComplianceFlag(
                rule_id="INC-001",
                flag_code="MOA_AOA_NOT_VERIFIED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="MoA/AoA status has not been explicitly verified against RJSC or authenticated company records. Stored values alone are not proof.",
                statutory_basis="Section 23, Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"verification_status": "not_verified"},
            ))
        elif c.moa_aoa_filed is None:
            self._add_flag(ComplianceFlag(
                rule_id="INC-001",
                flag_code="MOA_AOA_VERIFIED_STATUS_MISSING",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="A reviewer recorded a verification event but did not record whether the MoA/AoA was filed.",
                statutory_basis="Section 23, Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"verification_status": "incomplete"},
            ))
        elif c.moa_aoa_filed is False and self._is_old_enough_to_assess(c):
            self._add_flag(ComplianceFlag(
                rule_id="INC-001",
                flag_code="MOA_AOA_CONFIRMED_MISSING",
                severity=Severity.RED,
                score_impact=15,
                revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                description="MoA/AoA absence was explicitly verified against RJSC or authenticated company records. Confirm the underlying registry record and history.",
                statutory_basis="Section 23, Companies Act 1994 (Bangladesh)",
                detail={"verification_status": "confirmed_missing"},
            ))


        # INC-003 is evaluated only from independently verified classification
        # and director-count facts. An empty local collection is not evidence
        # that RJSC records zero directors.
        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        count = c.current_director_count
        company_type_verified = "company_type" in verified
        director_count_verified = (
            "current_director_count" in verified
            and c.directors_verified is True
            and bool(c.directors_verification_evidence_ref)
            and c.directors_verified_at is not None
            and bool(c.directors_verified_by)
        )
        # A zero derived from no local director rows is absence of evidence,
        # not a verified zero-director finding. Do not emit INC-003 in that case.
        if count == 0 and not director_count_verified:
            pass
        elif not company_type_verified or c.company_type not in ("PRIVATE_LIMITED", "PUBLIC_LIMITED"):
            self._add_flag(ComplianceFlag(
                rule_id="INC-003",
                flag_code="DIRECTOR_MINIMUM_COMPANY_TYPE_UNKNOWN",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Company classification is not independently verified as a type governed by the applicable Section 90 director minimum; no threshold or breach is inferred.",
                statutory_basis="Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"current_count": count, "company_type": c.company_type},
            ))
        elif count is None or not director_count_verified:
            # Preserve an explicit UNKNOWN when there is a non-zero or missing
            # count, but never convert local records into a statutory breach.
            self._add_flag(ComplianceFlag(
                rule_id="INC-003",
                flag_code="DIRECTOR_COUNT_UNAVAILABLE" if count is None else "DIRECTOR_COUNT_NOT_VERIFIED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="The current director count is unavailable or lacks independently verified RJSC/company-record provenance; no breach is inferred.",
                statutory_basis="Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"current_count": count, "verification_status": "MISSING" if count is None else "PENDING"},
            ))
        elif c.company_type == "PUBLIC_LIMITED":
            required = 3
            if count < required:
                self._add_flag(ComplianceFlag(
                    rule_id="INC-003",
                    flag_code="MINIMUM_DIRECTORS_NOT_MET",
                    severity=Severity.BLACK,
                    score_impact=15,
                    is_black_override=True,
                    revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                    description=f"Verified public limited company has {count} director(s); Section 90(1) requires at least {required}.",
                    statutory_basis="Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
                    detail={"current_count": count, "required": required, "company_type": c.company_type},
                ))
        elif c.company_type == "PRIVATE_LIMITED":
            subsidiary_status_verified = (
                "is_private_subsidiary_of_public_company" in verified
                and c.subsidiary_status_verified is True
                and bool(c.subsidiary_status_evidence_ref)
                and c.subsidiary_status_verified_at is not None
                and bool(c.subsidiary_status_verified_by)
                and c.is_private_subsidiary_of_public_company is not None
            )
            if count == 2 and not subsidiary_status_verified:
                self._add_flag(ComplianceFlag(
                    rule_id="INC-003",
                    flag_code="DIRECTOR_MINIMUM_APPLICABILITY_UNKNOWN",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="Two directors are verified, but private-subsidiary status is not; the applicable Section 90 threshold cannot be selected and no breach is inferred.",
                    statutory_basis="Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                    detail={"current_count": count, "subsidiary_status": "UNKNOWN"},
                ))
            else:
                required = 3 if count == 2 and c.is_private_subsidiary_of_public_company is True else 2
                if count < required:
                    self._add_flag(ComplianceFlag(
                        rule_id="INC-003",
                        flag_code="MINIMUM_DIRECTORS_NOT_MET",
                        severity=Severity.BLACK,
                        score_impact=15,
                        is_black_override=True,
                        revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                        description=f"Verified private limited company has {count} director(s); the applicable Section 90 minimum is {required}.",
                        statutory_basis="Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
                        detail={"current_count": count, "required": required,
                                "private_subsidiary_of_public_company": c.is_private_subsidiary_of_public_company},
                    ))

        if c.paid_up_capital_bdt > c.authorized_capital_bdt:
            self._add_flag(ComplianceFlag(
                rule_id="INC-004",
                flag_code="PAID_UP_AUTHORIZED_CAPITAL_MISMATCH",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Paid-up capital exceeds the recorded authorised capital. This is a data/legal review trigger, not an automatic finding that excess allotments are void. Verify the current capital register, special/ordinary resolutions, Form IV filing and RJSC record under Section 56.",
                statutory_basis="Section 56, Companies Act 1994 (Bangladesh) — applicability and consequences require lawyer review",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"paid_up": c.paid_up_capital_bdt, "authorized": c.authorized_capital_bdt}
            ))

        if c.has_foreign_shareholder:
            if c.encashment_certificate_uploaded is False:
                self._add_flag(ComplianceFlag(
                    rule_id="INC-005",
                    flag_code="ENCASHMENT_CERTIFICATE_MISSING",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=("No AD-bank encashment-certificate record is present. This is an internal evidence-review signal only; "
                                 "it does not prove a breach. Verify the applicable GFET paragraph, current Bangladesh Bank circulars, "
                                 "foreign-currency-account retention rules and zone-specific exceptions."),
                    statutory_basis=("GFET-2018 Vol.1, Chapter 9, paragraph 2(A); FE Circular No.10 (21 June 2023); "
                                     "FEID Circular No.01 (27 January 2025) and subsequent applicable circulars"),
                    detail={
                        "foreign_pct": c.foreign_shareholding_pct,
                        "evidence_status": "NOT_VERIFIED",
                        "breach_determined": False,
                    },
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                    conditional_applies=True,
                ))


        # MEM-001: Section 222 requires a continuous six-month shortfall and
        # member-specific knowledge before personal liability arises. A count
        # alone cannot establish those elements or identify the liable member.
        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        member_count = c.member_count
        if (
            c.company_type in ("PRIVATE_LIMITED", "PUBLIC_LIMITED")
            and "company_type" in verified
            and "member_count" in verified
            and isinstance(member_count, int)
            and not isinstance(member_count, bool)
        ):
            min_members = 2 if c.company_type == "PRIVATE_LIMITED" else 7
            if member_count < min_members:
                six_month_threshold_met = False
                if (
                    "below_minimum_members_since" in verified
                    and "company_operating" in verified
                    and c.below_minimum_members_since is not None
                    and c.company_operating is True
                ):
                    six_month_threshold_met = (
                        self.today > self._add_months(c.below_minimum_members_since, 6)
                    )
                self._add_flag(ComplianceFlag(
                    rule_id="MEM-001",
                    flag_code="BELOW_MINIMUM_MEMBERS_REQUIRES_LEGAL_REVIEW",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                    description=(
                        f"Verified membership is {member_count}, below the {min_members}-member "
                        f"minimum. Section 222 requires the company to carry on business for "
                        "more than six months with the reduced membership; personal liability "
                        "also depends on each member's knowledge. "
                        + (
                            "The six-month and continuing-business facts are verified; "
                            "member-specific knowledge and liability still require lawyer review."
                            if six_month_threshold_met
                            else "The six-month period and/or continuing-business condition is not established."
                        )
                    ),
                    statutory_basis="Section 222, Companies Act 1994 (Bangladesh)",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={
                        "member_count": member_count,
                        "minimum": min_members,
                        "below_minimum_members_since": (
                            c.below_minimum_members_since.isoformat()
                            if c.below_minimum_members_since else None
                        ),
                        "company_operating": c.company_operating,
                        "six_month_threshold_met": six_month_threshold_met,
                        "member_specific_knowledge_verified": False,
                    },
                ))

        # INC-007: Section 150 is not universal. It does not apply to
        # private companies or to companies that do not issue a prospectus
        # inviting public subscription (s.150(6)). Require verified scope.
        if (
            "company_type" in verified
            and c.company_type == "PUBLIC_LIMITED"
            and c.section150_prospectus_issued is True
            and "section150_prospectus_issued" in verified
            and c.section150_applicability_verified
            and bool(c.section150_applicability_evidence_ref)
            and c.business_commencement_declaration_verified
            and bool(c.business_commencement_declaration_evidence_ref)
            and c.business_commencement_declaration_filed is False
            and "business_commencement_declaration_filed" in verified
        ):
            self._add_flag(ComplianceFlag(
                rule_id="INC-007",
                flag_code="SECTION_150_COMMENCEMENT_DECLARATION_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                description=(
                    "Internal review signal only: verified Section 150 applicability "
                    "and a reported missing commencement declaration require counsel "
                    "review of every statutory condition, exemption and filing record. "
                    "No legal breach is determined."
                ),
                statutory_basis="Section 150(1) and (6), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"applicability_evidence_ref": c.section150_applicability_evidence_ref},
            ))

        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        if c.trade_license_obtained is False and "trade_license_obtained" in verified:
            self._add_flag(ComplianceFlag(
                rule_id="TL-001",
                flag_code="TRADE_LICENSE_VERIFIED_ABSENT",
                severity=Severity.YELLOW,
                score_impact=5,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "An authorized document-backed fact was verified as showing "
                    "that the required trade licence has not been obtained. Confirm "
                    "the competent City Corporation or Paurashava and applicable "
                    "business-activity scope."
                ),
                statutory_basis="Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
                state=RuleState.VERIFIED_ABSENT,
                eval_state="VIOLATION",
                detail={"trade_license": False, "verified_fact_key": "trade_license_obtained"},
            ))
        elif (
            c.trade_license_obtained is True
            and "trade_license_obtained" in verified
            and c.trade_license_expiry is not None
            and "trade_license_expiry" in verified
            and self._facts_share_evidence_context(
                c, "trade_license_obtained", "trade_license_expiry"
            )
            and c.trade_license_expiry < self.today
        ):
            days_expired = (self.today - c.trade_license_expiry).days
            sev = Severity.RED if days_expired > 90 else Severity.YELLOW
            imp = 10 if days_expired > 90 else 5
            self._add_flag(ComplianceFlag(
                rule_id="TL-002",
                flag_code="TRADE_LICENSE_VERIFIED_EXPIRED",
                severity=sev,
                score_impact=imp,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"The verified trade licence expired {days_expired} days ago. "
                    "Confirm the current local-authority renewal rules and any grace period."
                ),
                statutory_basis="Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
                state=RuleState.NON_COMPLIANT,
                eval_state="VIOLATION",
                detail={"expired_days": days_expired, "verified_fact_keys": ["trade_license_obtained", "trade_license_expiry"]},
            ))
        elif (
            c.trade_license_obtained is True
            and "trade_license_obtained" in verified
            and c.trade_license_expiry is not None
            and "trade_license_expiry" in verified
            and not self._facts_share_evidence_context(
                c, "trade_license_obtained", "trade_license_expiry"
            )
        ):
            self._add_flag(ComplianceFlag(
                rule_id="TL-002",
                flag_code="TRADE_LICENSE_FACTS_NOT_LINKED_TO_SAME_LICENCE",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Licence status and expiry are individually verified but are not linked to the same licence document or source reference; do not infer expiry.",
                statutory_basis="Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"verified_fact_keys": ["trade_license_obtained", "trade_license_expiry"]},
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 1: AUDITOR
    # ───────────────────────────────────────────────────────────────────
    @staticmethod
    def _add_months(d: date, months: int) -> date:
        """Add calendar months, clamping to the last valid day of the target month."""
        import calendar as _cal
        month_index = d.year * 12 + d.month - 1 + months
        target_year, zero_month = divmod(month_index, 12)
        target_month = zero_month + 1
        last_day = _cal.monthrange(target_year, target_month)[1]
        return date(target_year, target_month, min(d.day, last_day))

    @staticmethod
    def _add_one_month(d: date) -> date:
        """Section 210(6): one calendar month, not a fixed 30-day period."""
        return NLCRuleEngine._add_months(d, 1)

    def _run_auditor_rules(self, c: CompanyProfile) -> None:
        # AUD-001 has conflicting candidate triggers in the tracker and audit
        # checklist. The persisted definition selects the anchor; no fallback
        # between incorporation and information-received dates is permitted.
        reg_date = c.incorporation_date
        verified = set(getattr(c, "verified_fact_keys", ()) or ())

        def add_aud001_unknown(code: str, description: str) -> None:
            self._add_flag(ComplianceFlag(
                rule_id="AUD-001",
                flag_code=code,
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=description,
                statutory_basis="Section 210(6), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
            ))

        event_type = CalendarEventType.AUDITOR_APPOINTMENT
        deadline_definition = get_deadline_definition("AUD-001", event_type=event_type)
        if deadline_definition is None:
            add_aud001_unknown(
                "AUDITOR_DEADLINE_UNRESOLVED",
                "No unique source-linked AUD-001 deadline definition is loaded; no default period or anchor is inferred.",
            )
        else:
            # Section 210(6) is the company's Board-appointment duty.
            # Its only permitted anchor is the verified registration date.
            # Section 210(2)'s separate auditor notification clock must never
            # be substituted for the company's first-auditor deadline.
            deadline_event_date = (
                reg_date
                if deadline_definition.anchor_event == "incorporation_date"
                and "incorporation_date" in verified
                else None
            )

            appointment_evidence_verified = (
                c.first_auditor_appointment_verified is True
                and bool(c.first_auditor_appointment_evidence_ref)
                and c.first_auditor_appointment_verified_at is not None
                and bool(c.first_auditor_appointment_verified_by)
                and "first_auditor_appointed" in verified
            )
            appointment_date_verified = (
                c.first_auditor_appointment_date is not None
                and "first_auditor_appointment_date" in verified
            )
            if appointment_date_verified and c.first_auditor_appointed is False:
                add_aud001_unknown(
                    "FIRST_AUDITOR_EVIDENCE_CONTRADICTORY",
                    "A verified appointment date conflicts with the recorded non-appointment status; reconcile the evidence before deadline evaluation.",
                )
                appointment_date_verified = False
            absence_verified = (
                appointment_evidence_verified
                and c.first_auditor_appointed is False
                and not appointment_date_verified
            )
            status = evaluate_deadline(
                "AUD-001",
                deadline_event_date,
                c.first_auditor_appointment_date if appointment_date_verified else None,
                evaluation_timestamp=self.today,
                filing_absence_verified=absence_verified,
                event_type=event_type,
            )
            if status == DeadlineStatus.VIOLATION:
                due = deadline_due_date_for_rule("AUD-001", deadline_event_date, event_type=event_type)
                delay = (self.today - due).days if not appointment_date_verified and due else (
                    (c.first_auditor_appointment_date - due).days
                    if due and c.first_auditor_appointment_date else 0
                )
                self._add_flag(ComplianceFlag(
                    rule_id="AUD-001",
                    flag_code=(
                        "FIRST_AUDITOR_NOT_APPOINTED"
                        if absence_verified else "FIRST_AUDITOR_APPOINTED_LATE"
                    ),
                    severity=Severity.YELLOW,
                    score_impact=10,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "The verified first-auditor appointment event is later than "
                        "the source-linked deadline. Confirm the governing instrument "
                        "and any applicable extension before taking action."
                    ),
                    statutory_basis=deadline_definition.statutory_section,
                    state=RuleState.NON_COMPLIANT,
                    eval_state="VIOLATION",
                    detail={
                        "form": deadline_definition.form,
                        "anchor_event": deadline_definition.anchor_event,
                        "event_date": str(deadline_event_date),
                        "deadline_date": str(due) if due else None,
                        "deadline_unit": deadline_definition.deadline_unit,
                        "deadline_value": (
                            deadline_definition.deadline_value
                            if deadline_definition.deadline_value is not None
                            else deadline_definition.deadline_days
                        ),
                        "delay_days": delay,
                        "source_url": deadline_definition.source_url,
                        "source_sha256": deadline_definition.source_sha256,
                        "appointment_evidence_ref": c.first_auditor_appointment_evidence_ref,
                        "anchor_fact_evidence_ref": (
                            (getattr(c, "verified_fact_context", {}) or {})
                            .get("incorporation_date", {})
                            .get("source_reference")
                            or (getattr(c, "verified_fact_context", {}) or {})
                            .get("incorporation_date", {})
                            .get("document_id")
                        ),
                    },
                ))
            elif status == DeadlineStatus.COMPLIANT:
                pass
            else:
                add_aud001_unknown(
                    "AUDITOR_DEADLINE_INSUFFICIENT_DATA",
                    "AUD-001 requires a verified anchor date, appointment date or verified non-appointment evidence, and one enabled source-linked definition.",
                )

        if c.agm_scheduled_date and c.audit_complete is False:
            audit_status_verified = (
                c.audit_completion_verified is True
                and bool(c.audit_completion_evidence_ref)
                and c.audit_completion_verified_at is not None
                and bool(c.audit_completion_verified_by)
            )
            warning = c.agm_scheduled_date
            if self.today >= warning:
                days_to = (c.agm_scheduled_date - self.today).days
                if not audit_status_verified:
                    self._add_flag(ComplianceFlag(
                        rule_id="AUD-002",
                        flag_code="AUDIT_COMPLETION_STATUS_UNVERIFIED",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="Audit completion is recorded as false but lacks reviewer, timestamp and evidence provenance.",
                        statutory_basis="Section 183, Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                    ))
                else:
                    self._add_flag(ComplianceFlag(
                        rule_id="AUD-002",
                        flag_code="AUDIT_READINESS_REQUIRES_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"Verified audit completion is not recorded and the AGM is "
                            f"scheduled in {days_to} days. This is a pre-meeting readiness "
                            "alert, not proof that Section 183 has already been breached. "
                            "Verify the audit engagement, completion timetable, meeting "
                            "record and whether the statements will be laid before the AGM."
                        ),
                        statutory_basis="Section 183, Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                        detail={
                            "days_to_agm": days_to,
                            "is_pre_agm_readiness_alert": True,
                            "statutory_default_established": False,
                        },
                    ))

        if c.agm_held_this_cycle and c.audit_complete is False:
            audit_status_verified = (
                c.audit_completion_verified is True
                and bool(c.audit_completion_evidence_ref)
                and c.audit_completion_verified_at is not None
                and bool(c.audit_completion_verified_by)
            )
            if not audit_status_verified:
                self._add_flag(ComplianceFlag(
                    rule_id="AUD-003",
                    flag_code="AUDIT_COMPLETION_STATUS_UNVERIFIED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="AGM record indicates an incomplete audit, but the audit status lacks reviewer, timestamp and evidence provenance.",
                    statutory_basis="Sections 183 and 210, Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            else:
                self._add_flag(ComplianceFlag(
                    rule_id="AUD-003",
                    flag_code="AGM_HELD_WITHOUT_COMPLETED_AUDIT",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Verified audit completion is absent for an AGM. Section 183 governs "
                        "accounts laid before the AGM; a lawyer must assess the actual accounts, "
                        "auditor appointment and applicable exceptions before determining consequences."
                    ),
                    statutory_basis="Sections 183 and 210, Companies Act 1994 (Bangladesh)",
                    detail={"legal_review_required": True, "override_to_black": False},
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                ))

        if c.agm_held_this_cycle and c.auditor_reappointed_at_agm is None:
            self._add_flag(ComplianceFlag(
                rule_id="AUD-005",
                flag_code="SUBSEQUENT_AUDITOR_STATUS_UNKNOWN",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="No verified record establishes whether the retiring auditor was reappointed or a statutory exception applied. This is an evidence-status finding, not a 120-day statutory deadline.",
                statutory_basis="Section 210(3), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
            ))

        if (c.agm_held_this_cycle and c.auditor_reappointed_at_agm is False
                and c.auditor_reappointment_verified is True
                and bool(c.auditor_reappointment_evidence_ref)):
            self._add_flag(ComplianceFlag(
                rule_id="AUD-004",
                flag_code="AUDITOR_NOT_REAPPOINTED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Auditor reappointment is recorded as declined. Check the statutory exceptions and notice requirements under Section 210(3) before determining non-compliance.",
                statutory_basis="Section 210(3), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 2: AGM
    # ───────────────────────────────────────────────────────────────────
    def _fact_has_evidence_context(
        self, c: CompanyProfile, fact_key: str
    ) -> bool:
        """Require a fact-specific persisted evidence reference."""
        context = getattr(c, "verified_fact_context", None)
        if not isinstance(context, dict):
            return False
        fact_context = context.get(fact_key)
        if not isinstance(fact_context, dict):
            return False
        return any(
            isinstance(fact_context.get(key), str)
            and bool(fact_context[key].strip())
            for key in ("source_reference", "evidence_ref", "document_id")
        )

    def _agm_history_is_verified(self, c: CompanyProfile) -> bool:
        return (
            c.agm_history_verified is True
            and bool(c.agm_history_evidence_ref)
            and c.agm_history_verified_at is not None
            and bool(c.agm_history_verified_by)
        )

    def _first_agm_date_is_verified(self, c: CompanyProfile) -> bool:
        return (
            c.first_agm_date is not None
            and c.first_agm_date_verified is True
            and bool(c.first_agm_date_evidence_ref)
            and c.first_agm_date_verified_at is not None
            and bool(c.first_agm_date_verified_by)
            and "first_agm_date" in set(getattr(c, "verified_fact_keys", ()) or ())
            and (c.agm_count != 1 or c.last_agm_date is None or c.first_agm_date == c.last_agm_date)
        )

    def _subsequent_agm_deadline_components(
        self, c: CompanyProfile
    ) -> tuple[date, date, date, str] | None:
        verified_keys = set(getattr(c, "verified_fact_keys", ()) or ())
        # A complete, independently verified AGM-history record makes its
        # last_agm_date the controlling (latest known) statutory event.
        # Otherwise, a separately provenance-verified first AGM may be used
        # as the latest known verified event. A bare/unverified date is never
        # promoted to an AGM event.
        if self._agm_history_is_verified(c) and c.last_agm_date is not None:
            preceding_agm_date = c.last_agm_date
        elif (
            c.agm_count == 1
            and self._first_agm_date_is_verified(c)
            and c.first_agm_date is not None
        ):
            # A first-event date can represent the latest known event only
            # when the verified history establishes exactly one AGM.
            preceding_agm_date = c.first_agm_date
        else:
            # If multiple meetings may have occurred, the first meeting is
            # never a safe substitute for the latest event.
            return None

        interval_deadline = deadline_due_date_for_rule(
            "AGM-002", preceding_agm_date, event_type=CalendarEventType.SUBSEQUENT_AGM
        )
        if interval_deadline is None:
            return None
        first_agm_deadline = (
            deadline_due_date_for_rule(
                "AGM-001",
                c.incorporation_date,
                event_type=CalendarEventType.FIRST_AGM,
            )
            if c.incorporation_date is not None
            and "incorporation_date" in verified_keys
            else None
        )
        first_agm_within_statutory_window = (
            c.agm_count == 1
            and c.incorporation_date is not None
            and "incorporation_date" in verified_keys
            and preceding_agm_date.year == c.incorporation_date.year
            and first_agm_deadline is not None
            and preceding_agm_date <= first_agm_deadline
        )
        if first_agm_within_statutory_window and c.incorporation_date is not None:
            # The proviso removes the need for another AGM in the year of
            # incorporation and the following calendar year. The first AGM's
            # actual calendar year is already satisfied by that meeting.
            next_required_calendar_year = max(
                c.incorporation_date.year + 2,
                preceding_agm_date.year + 1,
            )
            calendar_year_deadline = date(next_required_calendar_year, 12, 31)
        else:
            calendar_year_deadline = date(preceding_agm_date.year + 1, 12, 31)
        # Keep the 15-month interval as its own deadline. The calendar-year
        # duty is evaluated independently from the complete AGM date history.
        return interval_deadline, calendar_year_deadline, interval_deadline, "15_MONTH_INTERVAL"

    def _subsequent_agm_deadline(self, c: CompanyProfile) -> date | None:
        components = self._subsequent_agm_deadline_components(c)
        if components is None:
            return None
        _, calendar_year_deadline, base_deadline, _ = components

        if c.agm_extension_granted_until is None:
            return base_deadline
        extension_verified = (
            c.agm_extension_verified is True
            and bool(c.agm_extension_evidence_ref)
            and c.agm_extension_verified_at is not None
            and bool(c.agm_extension_verified_by)
        )
        if not extension_verified or c.agm_extension_application_date is None:
            return None
        application_days_after_deadline = (
            c.agm_extension_application_date - base_deadline
        ).days
        if application_days_after_deadline < 0 or application_days_after_deadline > 30:
            return None
        statutory_limit = base_deadline + timedelta(days=90)
        if c.agm_extension_granted_until < base_deadline:
            return base_deadline
        # A grant crossing the original deadline's English calendar year
        # creates a separate Section 81(1) calendar-year question. Do not
        # silently cap it to 31 December or treat it as a cure: route to counsel.
        if c.agm_extension_granted_until.year > base_deadline.year:
            return None
        if c.agm_extension_granted_until > min(statutory_limit, calendar_year_deadline):
            return None
        return c.agm_extension_granted_until

    def _run_agm_rules(self, c: CompanyProfile) -> None:
        # Always initialise the verified-fact set: court-order evidence is optional,
        # but first-AGM deadline anchoring below also depends on verified dates.
        verified_keys = set(getattr(c, "verified_fact_keys", ()) or ())
        # Section 81 deadlines depend on a complete, verified AGM history.
        # Missing history is an explicit UNKNOWN review state, not an assumed
        # absence of meetings and not a deadline breach.
        # A potentially relevant court order is evidence, never an automatic
        # extension, waiver, compliance result, or score uplift. The two
        # structured payloads arrive through the normal CompanyFact pipeline.
        if c.agm_court_order_evidence is not None:
            from app.compliance.agm_court_order import agm_court_order_scoring_guard

            raw_order_evidence = c.agm_court_order_evidence
            order_evidence = (
                dict(raw_order_evidence)
                if isinstance(raw_order_evidence, dict)
                else raw_order_evidence
            )
            order_details = (
                order_evidence if isinstance(order_evidence, dict) else {}
            )
            verified_keys = set(getattr(c, "verified_fact_keys", ()) or ())
            order_fact_context = (
                getattr(c, "verified_fact_context", {}) or {}
            ).get("agm_court_order_evidence", {})
            order_was_verified = order_fact_context.get("verification_status") == "VERIFIED"
            order_status_stale = (
                order_was_verified and order_fact_context.get("freshness_status") == "STALE"
            )
            order_publication_hold = False
            if "agm_court_order_evidence" not in verified_keys:
                if isinstance(order_evidence, dict):
                    order_evidence["authenticated"] = False
                    order_evidence["verified_by"] = None
                    order_evidence["verified_at"] = None
                    if order_status_stale:
                        order_evidence["order_status"] = "UNKNOWN"
            lawyer_decision = c.agm_court_order_lawyer_decision
            # No independent qualified-counsel registry is currently wired to
            # the engine. A decision's own reviewer_id or qualification claims
            # must never be used to construct its trust allowlist. Keep the
            # court-order path fail-closed until an independently administered
            # registry is available to this evaluation.
            qualified_counsel_ids: frozenset[str] | None = None
            lawyer_decision = None
            review = agm_court_order_scoring_guard(
                order_evidence, lawyer_decision, as_of=self.today,
                qualified_counsel_ids=qualified_counsel_ids,
            )
            # Malformed evidence cannot create a publication hold merely
            # because a corrupted profile carries a stale/verified key.
            order_publication_hold = bool(review.get("evidence_verified")) or order_status_stale
            affected_event = str(
                order_details.get("affected_event") or ""
            ).upper()
            if affected_event.startswith("FIRST_AGM"):
                target_rules = (
                    ["AGM-001", "AGM-002"] if c.agm_count is None
                    else ["AGM-001"] if c.agm_count == 0
                    else ["AGM-002"]
                )
            elif affected_event.startswith("SUBSEQUENT_AGM"):
                target_rules = ["AGM-002"] if c.agm_count is None or c.agm_count > 0 else []
            else:
                # Scope an ambiguous order only to the currently relevant AGM
                # track; unknown AGM history must hold both tracks for review.
                if c.agm_count == 0:
                    target_rules = ["AGM-001"]
                elif c.agm_count is not None and c.agm_count > 0:
                    target_rules = ["AGM-002"]
                else:
                    target_rules = ["AGM-001", "AGM-002"]
            if target_rules:
                review_state = (
                    RuleState.REQUIRES_LAWYER_JUDGMENT
                    if (
                        review["evidence_verified"]
                        and review["requires_lawyer_judgment"]
                    )
                    else RuleState.UNKNOWN
                )
                review_detail = {
                    "court_order_review": review,
                    "court_name": order_details.get("court_name"),
                    "case_number": order_details.get("case_number"),
                    "order_date": order_details.get("order_date"),
                    "affected_event": affected_event or None,
                    "evidence_ref": order_details.get("evidence_ref"),
                    "order_status": order_details.get("order_status", "UNKNOWN"),
                    "automatic_clearance": False,
                    "score_uplift": 0,
                    "publication_hold": order_publication_hold,
                    "status_refresh_required": order_status_stale,
                }
                review_description = (
                    "Potentially relevant court-order evidence is recorded. "
                    "Its legal effect has not been translated into this rule's "
                    "deadline logic; no compliance, breach clearance, or score "
                    "adjustment is inferred."
                )
                if "AGM-001" in target_rules:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-001",
                        flag_code="AGM_COURT_ORDER_REQUIRES_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=review_description,
                        # Preserve the canonical catalogue basis exactly;
                        # review routing belongs in the description/detail.
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        detail=review_detail,
                        state=review_state,
                        eval_state="UNKNOWN",
                    ))
                if "AGM-002" in target_rules:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002",
                        flag_code="AGM_COURT_ORDER_REQUIRES_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=review_description,
                        # Preserve the canonical catalogue basis exactly;
                        # review routing belongs in the description/detail.
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        detail=review_detail,
                        state=review_state,
                        eval_state="UNKNOWN",
                    ))
                # An unverified or malformed order assertion is retained as
                # an UNKNOWN audit annotation but cannot suppress an otherwise
                # evidenced default. A verified order blocks publication below
                # until counsel review is translated into rule-specific logic.
                # Defer only the affected statutory deadline track. Independent
                # AGM notice, consent, quorum and minutes checks still run.
                court_order_held_rules = (
                    set(target_rules) if order_publication_hold else set()
                )
            else:
                court_order_held_rules = set()
        else:
            court_order_held_rules = set()

        if self._agm_history_is_verified(c) and c.agm_count is not None and c.agm_count > 0:
            verified_agm_dates = sorted(set(c.agm_dates))
            if len(verified_agm_dates) != c.agm_count:
                self._add_flag(ComplianceFlag(
                    rule_id="AGM-002",
                    flag_code="AGM_CALENDAR_YEAR_HISTORY_INCOMPLETE",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="The verified AGM count does not match the complete verified AGM-date series; the calendar-year limb cannot be determined.",
                    statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                    detail={"verified_agm_count": c.agm_count, "verified_agm_dates_count": len(verified_agm_dates)},
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            elif "AGM-002" not in court_order_held_rules:
                first_date = verified_agm_dates[0]
                first_deadline = (
                    deadline_due_date_for_rule(
                        "AGM-001", c.incorporation_date, event_type=CalendarEventType.FIRST_AGM
                    )
                    if c.incorporation_date is not None and "incorporation_date" in verified_keys
                    else None
                )
                first_agm_proviso_applies = (
                    c.incorporation_date is not None
                    and first_deadline is not None
                    and first_date <= first_deadline
                )
                first_required_year = (
                    c.incorporation_date.year + 2
                    if first_agm_proviso_applies and c.incorporation_date is not None
                    else c.incorporation_date.year
                    if c.incorporation_date is not None
                    else None
                )
                missing_calendar_years = (
                    [
                        year for year in range(first_required_year, self.today.year)
                        if not any(meeting.year == year for meeting in verified_agm_dates)
                    ]
                    if first_required_year is not None else []
                )
                historical_interval_gaps = []
                for preceding_date, following_date in zip(
                    verified_agm_dates, verified_agm_dates[1:]
                ):
                    interval_due = deadline_due_date_for_rule(
                        "AGM-002", preceding_date,
                        event_type=CalendarEventType.SUBSEQUENT_AGM,
                    )
                    if interval_due is not None and following_date > interval_due:
                        historical_interval_gaps.append({
                            "preceding_agm_date": preceding_date.isoformat(),
                            "following_agm_date": following_date.isoformat(),
                            "15_month_due_date": interval_due.isoformat(),
                            "delay_days": (following_date - interval_due).days,
                        })
                if historical_interval_gaps:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002",
                        flag_code="AGM_15_MONTH_INTERVAL_HISTORY_REQUIRES_COUNSEL",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="The verified AGM date series contains one or more intervals exceeding 15 calendar months. Historical Registrar-extension records are not represented as a complete event-linked series, so the legal effect and any extension must be reviewed before an adverse finding.",
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        detail={
                            "historical_interval_gaps": historical_interval_gaps,
                            "extension_history_complete": False,
                            "legal_effect": "REQUIRES_LAWYER_JUDGMENT",
                        },
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                    ))
                extension_components = self._subsequent_agm_deadline_components(c)
                extension_base_deadline = (
                    extension_components[2] if extension_components is not None else None
                )
                extension_crosses_calendar_year = (
                    c.agm_extension_granted_until is not None
                    and extension_base_deadline is not None
                    and c.agm_extension_verified is True
                    and c.agm_extension_verified_at is not None
                    and bool(c.agm_extension_verified_by)
                    and bool(c.agm_extension_evidence_ref)
                    and c.agm_extension_application_date is not None
                    and c.agm_extension_granted_until > extension_base_deadline
                    and c.agm_extension_granted_until.year > extension_base_deadline.year
                )
                if extension_crosses_calendar_year:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002",
                        flag_code="AGM_EXTENSION_CALENDAR_YEAR_EFFECT_REQUIRES_COUNSEL",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="The verified Registrar extension crosses a calendar-year boundary. Whether it satisfies the independent calendar-year AGM duty requires qualified counsel; no automatic cure or breach is inferred.",
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        detail={
                            "extension_application_date": c.agm_extension_application_date.isoformat(),
                            "extension_granted_until": c.agm_extension_granted_until.isoformat(),
                            "missing_calendar_years": missing_calendar_years,
                            "legal_effect": "REQUIRES_LAWYER_JUDGMENT",
                        },
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                    ))
                elif missing_calendar_years:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002",
                        flag_code="AGM_CALENDAR_YEAR_DEFAULT",
                        severity=Severity.RED,
                        score_impact=0,
                        revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                        description="No verified AGM is recorded in one or more completed English calendar years required by Section 81(1), independently of the 15-month interval.",
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        detail={
                            "missing_calendar_years": missing_calendar_years,
                            "calendar_year_limb": "ONE_AGM_EACH_ENGLISH_CALENDAR_YEAR",
                            "first_agm_proviso_applied": first_agm_proviso_applies,
                            "first_agm_date": first_date.isoformat(),
                        },
                    ))
        if not self._agm_history_is_verified(c) and "AGM-001" not in court_order_held_rules:
            self._add_flag(ComplianceFlag(
                rule_id="AGM-001",
                flag_code="AGM_HISTORY_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="AGM history has not been independently verified; no first- or subsequent-AGM default is inferred.",
                statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                detail={"agm_count": c.agm_count, "last_agm_date": str(c.last_agm_date) if c.last_agm_date else None},
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
            ))
        if self._agm_history_is_verified(c):
            if c.agm_count is None and "AGM-001" not in court_order_held_rules:
                self._add_flag(ComplianceFlag(
                    rule_id="AGM-001", flag_code="AGM_COUNT_UNKNOWN",
                    severity=Severity.NOT_EVALUATED, score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="AGM history is marked verified but the AGM count is missing.",
                    statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN, eval_state="UNKNOWN",
                ))
            elif c.agm_count == 0 and "AGM-001" not in court_order_held_rules:
                if c.incorporation_date is None:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-001", flag_code="INCORPORATION_DATE_UNKNOWN",
                        severity=Severity.NOT_EVALUATED, score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="First-AGM deadline cannot be calculated without a verified incorporation date.",
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN, eval_state="UNKNOWN",
                    ))
                else:
                    deadline_definition = get_deadline_definition(
                        "AGM-001", c.incorporation_date, event_type=CalendarEventType.FIRST_AGM
                    )
                    deadline_event_date = (
                        c.incorporation_date
                        if deadline_definition is not None
                        and deadline_definition.anchor_event == "incorporation_date"
                        and "incorporation_date" in verified_keys
                        else None
                    )
                    deadline = deadline_due_date_for_rule(
                        "AGM-001", deadline_event_date, event_type=CalendarEventType.FIRST_AGM
                    )
                    # Section 81(1)'s Registrar-extension mechanism is not
                    # applied to the first-AGM 18-month deadline.
                    if deadline is None:
                        self._add_flag(ComplianceFlag(
                            rule_id="AGM-001", flag_code="FIRST_AGM_DEADLINE_UNRESOLVED",
                            severity=Severity.NOT_EVALUATED, score_impact=0,
                            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                            description="The source-linked 18-calendar-month deadline definition is unavailable or not enabled; no first-AGM default is determined.",
                            statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                            state=RuleState.UNKNOWN, eval_state="UNKNOWN",
                        ))
                    elif deadline_definition is not None and self.today > deadline:
                        delay = (self.today - deadline).days
                        severity = Severity.BLACK if delay > 365 else Severity.RED
                        period_value = (
                            deadline_definition.deadline_value
                            if deadline_definition.deadline_value is not None
                            else deadline_definition.deadline_days
                        )
                        period_unit = (
                            "calendar months"
                            if deadline_definition.deadline_unit in {"MONTH", "MONTHS"}
                            else "calendar days"
                        )
                        self._add_flag(ComplianceFlag(
                            rule_id="AGM-001", flag_code="FIRST_AGM_DEFAULT",
                            severity=severity,
                            score_impact=self._graduated_agm_deduction(delay),
                            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                            description=(
                                f"First AGM was not held by the source-linked Section 81(1) "
                                f"deadline ({period_value} {period_unit} from incorporation); "
                                f"overdue by {delay} days."
                            ),
                            statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                            detail={
                                "delay_days": delay,
                                "deadline": deadline.isoformat(),
                                "deadline_anchor_event": deadline_definition.anchor_event,
                                "deadline_period_value": period_value,
                                "deadline_period_unit": deadline_definition.deadline_unit,
                                "deadline_basis": (
                                    f"{period_value}_CALENDAR_MONTHS_FROM_INCORPORATION"
                                    if (
                                        deadline_definition.deadline_unit in {"MONTH", "MONTHS"}
                                        and deadline_definition.anchor_event == "incorporation_date"
                                    )
                                    else (
                                        f"{period_value}_{deadline_definition.deadline_unit}_FROM_"
                                        f"{deadline_definition.anchor_event.upper()}"
                                    )
                                ),
                                "statutory_period_months": (
                                    period_value
                                    if deadline_definition.deadline_unit in {"MONTH", "MONTHS"}
                                    else None
                                ),

                                "incorporation_date": c.incorporation_date.isoformat(),
                            },
                        ))
            elif (
                c.agm_count is not None
                and c.agm_count > 0
                and "AGM-002" not in court_order_held_rules
            ):
                if (
                    c.agm_count == 1
                    and not self._first_agm_date_is_verified(c)
                    and not (
                        self._agm_history_is_verified(c)
                        and c.last_agm_date is not None
                    )
                ):
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002",
                        flag_code="FIRST_AGM_DATE_REQUIRES_VERIFICATION",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "The first AGM date lacks complete, verified event "
                            "provenance; no subsequent-AGM deadline or score is inferred."
                        ),
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        detail={
                            "first_agm_date": (
                                c.first_agm_date.isoformat()
                                if c.first_agm_date is not None else None
                            ),
                            "evidence_ref": c.first_agm_date_evidence_ref,
                            "verified": c.first_agm_date_verified,
                        },
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                    ))
                elif c.agm_count != 1 and c.last_agm_date is None:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002", flag_code="LAST_AGM_DATE_UNVERIFIED",
                        severity=Severity.NOT_EVALUATED, score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="AGM history is marked verified but the last AGM date is missing.",
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN, eval_state="UNKNOWN",
                    ))
                elif c.agm_held_this_cycle is None:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-002",
                        flag_code="CURRENT_YEAR_AGM_STATUS_UNKNOWN",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="Whether an AGM was held in the current calendar year is not verified; no subsequent-AGM default is inferred.",
                        statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                    ))
                elif c.agm_held_this_cycle is False:
                    agm_deadline = self._subsequent_agm_deadline(c)
                    deadline_components = self._subsequent_agm_deadline_components(c)
                    if deadline_components is None:
                        interval_deadline = calendar_year_deadline = base_deadline = None
                        deadline_basis = "UNKNOWN"
                    else:
                        (
                            interval_deadline,
                            calendar_year_deadline,
                            base_deadline,
                            deadline_basis,
                        ) = deadline_components
                    if agm_deadline is None and c.agm_extension_granted_until is not None:
                        self._add_flag(ComplianceFlag(
                            rule_id="AGM-002", flag_code="AGM_EXTENSION_REQUIRES_REVIEW",
                            severity=Severity.NOT_EVALUATED, score_impact=0,
                            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                            description="A recorded AGM extension is not supported by verified, timely application and grant evidence. No automatic default determination is made.",
                            statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                            state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                            detail={"extension_until": str(c.agm_extension_granted_until)},
                        ))
                    elif agm_deadline is None:
                        self._add_flag(ComplianceFlag(
                            rule_id="AGM-002",
                            flag_code="SUBSEQUENT_AGM_DEADLINE_UNRESOLVED",
                            severity=Severity.NOT_EVALUATED,
                            score_impact=0,
                            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                            description="The operative subsequent-AGM deadline could not be resolved from verified AGM history and the effective-dated rule definition; no extension defect or default is inferred.",
                            statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                            state=RuleState.UNKNOWN,
                            eval_state="UNKNOWN",
                        ))
                    elif self.today > agm_deadline:
                        delay = (self.today - agm_deadline).days
                        severity = Severity.BLACK if delay > 365 else Severity.RED
                        basis = (
                            "VALIDATED_EXTENSION"
                            if (
                                c.agm_extension_granted_until is not None
                                and c.agm_extension_granted_until == agm_deadline
                                and base_deadline is not None
                                and agm_deadline is not None
                                and agm_deadline > base_deadline
                            )
                            else deadline_basis
                        )
                        self._add_flag(ComplianceFlag(
                            rule_id="AGM-002", flag_code="SUBSEQUENT_AGM_DEFAULT",
                            severity=severity,
                            score_impact=self._graduated_agm_deduction(delay),
                            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                            description=f"AGM overdue by {delay} days. Section 81(1): deadline determined by {basis}.",
                            statutory_basis="Section 81(1), Companies Act 1994 (Bangladesh)",
                            detail={
                                "delay_days": delay,
                                "deadline": str(agm_deadline),
                                "basis": basis,
                                "interval_deadline": str(interval_deadline) if interval_deadline else None,
                                "calendar_year_deadline": (
                                    calendar_year_deadline.isoformat() if calendar_year_deadline else None
                                ),
                                "statutory_base_deadline": (
                                    base_deadline.isoformat() if base_deadline else None
                                ),
                                "extension_application_date": (
                                    c.agm_extension_application_date.isoformat()
                                    if c.agm_extension_application_date else None
                                ),
                                "extension_granted_until": (
                                    c.agm_extension_granted_until.isoformat()
                                    if c.agm_extension_granted_until else None
                                ),
                                "extension_evidence_ref": c.agm_extension_evidence_ref,
                                "extension_verified": c.agm_extension_verified is True,
                                "extension_statutory_limit": min(
                                    base_deadline + timedelta(days=90),
                                    calendar_year_deadline,
                                ).isoformat() if base_deadline and calendar_year_deadline else None,
                            },
                        ))
        # Unverified AGM history is not converted into a deadline breach.
        # Notice, quorum and minutes checks below use their own evidence requirements.

        consent_verified = (
            c.short_notice_consent_verified is True
            and bool(c.short_notice_consent_evidence_ref)
            and "short_notice_consent_obtained" in verified_keys
        )
        if c.agm_scheduled_date and c.notice_sent_date:
            notice_days = (c.agm_scheduled_date - c.notice_sent_date).days
            notice_definition = get_deadline_definition("AGM-003")
            notice_deadline = deadline_due_date_for_rule("AGM-003", c.agm_scheduled_date)
            notice_facts_verified = (
                {"agm_scheduled_date", "notice_sent_date"}.issubset(verified_keys)
                and self._facts_share_evidence_context(
                    c, "agm_scheduled_date", "notice_sent_date"
                )
            )
            if c.notice_sent_date > self.today or not notice_facts_verified:
                self._add_flag(ComplianceFlag(
                    rule_id="AGM-003",
                    flag_code="AGM_NOTICE_DATES_REQUIRES_VERIFICATION",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="AGM date and notice dispatch date are not both verified from the same documentary event, or the notice date is future-dated; no notice defect is determined.",
                    statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh) — tracker candidate, pending source verification",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            elif notice_deadline is None:
                self._add_flag(ComplianceFlag(
                    rule_id="AGM-003",
                    flag_code="AGM_NOTICE_DEADLINE_UNRESOLVED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="The effective-dated AGM notice deadline is unavailable or disabled; no notice defect is determined.",
                    statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            elif notice_deadline is not None and c.notice_sent_date > notice_deadline:
                required_days = (
                    notice_definition.deadline_value or notice_definition.deadline_days
                    if notice_definition is not None else None
                )
                clear_days = (
                    max(0, notice_days - 1)
                    if notice_definition is not None and notice_definition.counting_convention == "CLEAR_DAYS"
                    else notice_days
                )
                period_label = (
                    "clear days" if notice_definition is not None and notice_definition.counting_convention == "CLEAR_DAYS"
                    else "calendar days"
                )
                if not consent_verified:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-003",
                        flag_code="AGM_SHORT_NOTICE_CONSENT_UNVERIFIED",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"AGM notice provided {clear_days} {period_label}; the source-linked "
                            f"notice period is {required_days} {period_label}, but written "
                            "consent from all members entitled to attend and vote has not been verified."
                        ),
                        statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh) — tracker candidate, pending source verification",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                        detail={
                            "notice_days_elapsed": notice_days,
                            "counted_days": clear_days,
                            "required_days": required_days,
                            "counting_convention": notice_definition.counting_convention if notice_definition else None,
                            "deadline": notice_deadline.isoformat(),
                            "form": notice_definition.form if notice_definition else "UNRESOLVED",
                        },
                    ))
                elif c.short_notice_consent_obtained is False:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-003",
                        flag_code="AGM_NOTICE_DEFECTIVE",
                        severity=Severity.YELLOW,
                        score_impact=5,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"AGM notice provided {clear_days} {period_label} against the "
                            f"source-linked {required_days}-day notice requirement; "
                            "written short-notice consent is verified absent."
                        ),
                        statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh) — tracker candidate, pending source verification",
                        detail={
                            "notice_days_elapsed": notice_days,
                            "counted_days": clear_days,
                            "required_days": required_days,
                            "counting_convention": notice_definition.counting_convention if notice_definition else None,
                            "deadline": notice_deadline.isoformat(),
                            "form": notice_definition.form if notice_definition else "UNRESOLVED",
                            "short_notice_consent": False,
                        },
                    ))

        if c.agm_scheduled_date and c.notice_sent_date is None:
            notice_definition = get_deadline_definition("AGM-004")
            warn = deadline_due_date_for_rule("AGM-004", c.agm_scheduled_date)
            notice_absence_verified = (
                "notice_sent_date" in verified_keys
                and self._fact_has_evidence_context(c, "notice_sent_date")
            )
            if warn is None:
                self._add_flag(ComplianceFlag(
                    rule_id="AGM-004",
                    flag_code="AGM_NOTICE_WARNING_DEADLINE_UNRESOLVED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="The effective-dated pre-AGM notice warning deadline is unavailable or disabled; no notice failure is inferred.",
                    statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            elif self.today >= warn:
                days_rem = (c.agm_scheduled_date - self.today).days
                required_days = (
                    notice_definition.deadline_value or notice_definition.deadline_days
                    if notice_definition is not None else None
                )
                if not notice_absence_verified or not consent_verified:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-004",
                        flag_code="AGM_NOTICE_OR_CONSENT_UNVERIFIED",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"No notice date is recorded by the source-linked "
                            f"{required_days}-day pre-AGM deadline; any written "
                            "short-notice consent has not been verified."
                        ),
                        statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh) — tracker candidate, pending source verification",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                        detail={"days_to_agm": days_rem, "required_days": required_days, "deadline": warn.isoformat()},
                    ))
                elif c.short_notice_consent_obtained is False:
                    self._add_flag(ComplianceFlag(
                        rule_id="AGM-004",
                        flag_code="AGM_NOTICE_NOT_ISSUED",
                        severity=Severity.RED,
                        score_impact=15,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"AGM notice was not issued by the source-linked "
                            f"{required_days}-day pre-AGM deadline; written short-notice "
                            "consent is verified absent."
                        ),
                        statutory_basis="Section 85(1)(ক), Companies Act 1994 (Bangladesh) — tracker candidate, pending source verification",
                        detail={"days_to_agm": days_rem, "required_days": required_days, "deadline": warn.isoformat(), "short_notice_consent": False},
                    ))

        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        attendance_verified = (
            c.agm_attendance_verified is True
            and bool(c.agm_attendance_evidence_ref)
            and {"agm_held_this_cycle", "members_present_at_agm"}.issubset(verified)
            and self._fact_has_evidence_context(c, "agm_held_this_cycle")
            and self._fact_has_evidence_context(c, "members_present_at_agm")
        )
        articles_quorum_verified = (
            c.agm_quorum_basis_verified is True
            and bool(c.agm_quorum_evidence_ref)
            and c.agm_quorum_required is not None
            and "agm_quorum_required" in verified
            and self._fact_has_evidence_context(c, "agm_quorum_required")
        )
        member_count_verified = (
            c.member_count is not None
            and c.member_count >= 1
            and "member_count" in verified
            and self._fact_has_evidence_context(c, "member_count")
        )
        # Section 85(1)(গ) private-company default: one member where total
        # membership is seven or fewer; otherwise two. Verified Articles
        # quorum overrides this statutory default.
        statutory_default_quorum = (
            1 if c.member_count is not None and c.member_count <= 7 else 2
        ) if member_count_verified else None
        quorum_required = (
            c.agm_quorum_required if articles_quorum_verified else statutory_default_quorum
        )
        quorum_basis_verified = articles_quorum_verified or member_count_verified
        if c.agm_held_this_cycle and attendance_verified and not quorum_basis_verified:
            self._add_flag(ComplianceFlag(
                rule_id="AGM-005",
                flag_code="AGM_QUORUM_BASIS_UNKNOWN",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Attendance is verified, but neither the total member count needed for the Section 85(1)(გ) statutory default nor an Articles-based quorum is verified.",
                statutory_basis="Section 85(1)(გ), Companies Act 1994 (Bangladesh), read with the Articles",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
            ))
        if (
            c.agm_held_this_cycle
            and c.members_present_at_agm is not None
            and attendance_verified
            and quorum_basis_verified
            and quorum_required is not None
            and c.members_present_at_agm < quorum_required
        ):
            self._add_flag(ComplianceFlag(
                rule_id="AGM-005",
                flag_code="AGM_QUORUM_DEFECTIVE",
                severity=Severity.RED,
                score_impact=15,
                revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                description=f"Recorded attendance ({c.members_present_at_agm}) is below the verified quorum ({quorum_required}).",
                statutory_basis="Section 85(1)(გ), Companies Act 1994 (Bangladesh), read with the Articles",
                detail={
                    "present": c.members_present_at_agm,
                    "required": quorum_required,
                    "member_count": c.member_count,
                    "quorum_basis": "VERIFIED_ARTICLES" if articles_quorum_verified else "SECTION_85_1_C_STATUTORY_DEFAULT",
                },
            ))
        # Section 89 requires minutes to be entered in the statutory minute
        # book. A missing product upload or an unverified False profile value
        # is not evidence that minutes were not entered. Escalate only when an
        # authenticated inspection fact covers both the minutes and minute book.
        verified_facts = set(getattr(c, "verified_fact_keys", ()) or ())
        fact_context = getattr(c, "verified_fact_context", {}) or {}
        minutes_context = fact_context.get("agm_minutes_prepared", {}) or {}
        minute_book_context = fact_context.get("minutes_book_agm_maintained", {}) or {}
        minutes_absence_verified = (
            c.agm_minutes_prepared is False
            and "agm_minutes_prepared" in verified_facts
            and "minutes_book_agm_maintained" in verified_facts
            and c.minutes_book_agm_maintained is False
            and bool(minutes_context.get("document_id"))
            and bool(minutes_context.get("source_reference"))
            and bool(minute_book_context.get("document_id"))
            and bool(minute_book_context.get("source_reference"))
        )
        if c.agm_held_this_cycle and minutes_absence_verified:
            self._add_flag(ComplianceFlag(
                rule_id="AGM-006",
                flag_code="AGM_MINUTES_ENTRY_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Verified inspection evidence indicates the AGM minutes were not prepared/entered in the statutory minute book. This is a review trigger; the system does not infer absence from a missing upload.",
                statutory_basis="Section 89(1), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "minutes_evidence_ref": minutes_context.get("source_reference"),
                    "minute_book_evidence_ref": minute_book_context.get("source_reference"),
                    "product_upload_absence_is_not_proof": True,
                },
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 3: ANNUAL RETURNS
    # ───────────────────────────────────────────────────────────────────
    def _run_annual_return_rules(self, c: CompanyProfile) -> None:
        # Annual-list rules are conditional on independently verified share-capital
        # status. That condition must not short-circuit the separate backlog and
        # annual-return-content review rules below.
        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        share_capital_verified = (
            "has_share_capital" in verified
            and self._fact_has_evidence_context(c, "has_share_capital")
        )
        annual_list_assessment_enabled = (
            c.has_share_capital is True and share_capital_verified
        )
        if not annual_list_assessment_enabled and not (
            c.has_share_capital is False and share_capital_verified
        ):
            self._add_flag(ComplianceFlag(
                rule_id="AR-001",
                flag_code="ANNUAL_LIST_APPLICABILITY_UNRESOLVED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Section 36(1) applies to companies having share capital. "
                    "The company's share-capital status is not independently "
                    "verified; no annual-list default is inferred."
                ),
                statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "reported_has_share_capital": c.has_share_capital,
                    "share_capital_fact_verified": share_capital_verified,
                },
            ))
        if annual_list_assessment_enabled:
            # Section 36 first-list obligation is a separate 18-calendar-month
            # clock from incorporation; it is not the annual recurrence anchor.
            incorporation_verified = (
                c.incorporation_date is not None
                and "incorporation_date" in verified
                and self._fact_has_evidence_context(c, "incorporation_date")
            )
            if not incorporation_verified:
                self._add_flag(ComplianceFlag(
                    rule_id="AR-001",
                    flag_code="FIRST_ANNUAL_LIST_INCORPORATION_DATE_UNVERIFIED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "The first Section 36 annual-list deadline cannot be calculated "
                        "without independently verified incorporation-date evidence."
                    ),
                    statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            else:
                # The boolean verification predicate above is not a type guard;
                # keep the concrete date non-null before serializing it into evidence.
                assert c.incorporation_date is not None
                first_list_event_type = CalendarEventType.FIRST_ANNUAL_LIST
                first_list_deadline = deadline_due_date_for_rule(
                    "AR-001", c.incorporation_date, event_type=first_list_event_type
                )
                first_list_definition = get_deadline_definition(
                    "AR-001", c.incorporation_date, event_type=first_list_event_type
                )
                first_list_period_value = (
                    first_list_definition.deadline_value
                    if first_list_definition and first_list_definition.deadline_value is not None
                    else first_list_definition.deadline_days if first_list_definition else None
                )
                first_list_period_unit = (
                    "calendar months"
                    if first_list_definition
                    and first_list_definition.deadline_unit in {"MONTH", "MONTHS"}
                    else "calendar days"
                )
                first_list_status_verified = (
                    c.first_annual_list_status_verified is True
                    and c.first_annual_list_filed is not None
                    and bool(c.first_annual_list_status_evidence_ref)
                    and c.first_annual_list_status_verified_at is not None
                    and bool(c.first_annual_list_status_verified_by)
                )
                if first_list_deadline is None:
                    first_list_code = "FIRST_ANNUAL_LIST_DEADLINE_UNRESOLVED"
                    first_list_description = (
                        "The source-linked first-list definition (18 calendar months from "
                        "incorporation) is unavailable or not activated; no deadline is inferred."
                    )
                    first_list_state = RuleState.UNKNOWN
                    first_list_eval_state = "UNKNOWN"
                elif not first_list_status_verified:
                    first_list_code = "FIRST_ANNUAL_LIST_STATUS_UNVERIFIED"
                    first_list_description = (
                        "The first Section 36 annual-list filing status is not independently "
                        "verified against RJSC evidence; no default is inferred."
                    )
                    first_list_state = RuleState.UNKNOWN
                    first_list_eval_state = "UNKNOWN"
                elif c.first_annual_list_filed is False and self.today > first_list_deadline:
                    first_list_delay = (self.today - first_list_deadline).days
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="FIRST_ANNUAL_LIST_DEFAULT",
                        severity=Severity.RED if first_list_delay > 90 else Severity.YELLOW,
                        score_impact=self._graduated_ar_deduction(first_list_delay),
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"Authenticated RJSC evidence confirms the first Section 36 "
                            f"annual list was not filed within the source-linked "
                            f"{first_list_period_value} {first_list_period_unit} from incorporation. "
                            f"Overdue by {first_list_delay} days."
                        ),
                        statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                        detail={
                            "incorporation_date": c.incorporation_date.isoformat(),
                            "statutory_deadline": first_list_deadline.isoformat(),
                            "delay_days": first_list_delay,
                            "deadline_basis": "STATUTORY_18_CALENDAR_MONTHS_FROM_INCORPORATION",
                            "deadline_period_value": first_list_period_value,
                            "deadline_period_unit": first_list_period_unit,
                            "evidence_ref": c.first_annual_list_status_evidence_ref,
                            "verified_at": str(c.first_annual_list_status_verified_at),
                            "verified_by": c.first_annual_list_status_verified_by,
                        },
                    ))
                elif (
                    c.first_annual_list_filed is True
                    and c.first_annual_list_filed_date is not None
                    and c.first_annual_list_filed_date > first_list_deadline
                ):
                    first_list_delay = (
                        c.first_annual_list_filed_date - first_list_deadline
                    ).days
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="FIRST_ANNUAL_LIST_FILED_LATE",
                        severity=Severity.RED if first_list_delay > 90 else Severity.YELLOW,
                        score_impact=self._graduated_ar_deduction(first_list_delay),
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"The first Section 36 annual list was filed {first_list_delay} "
                            f"days after the source-linked {first_list_period_value} "
                            f"{first_list_period_unit} incorporation deadline."
                        ),
                        statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                        detail={
                            "incorporation_date": c.incorporation_date.isoformat(),
                            "filed_date": c.first_annual_list_filed_date.isoformat(),
                            "statutory_deadline": first_list_deadline.isoformat(),
                            "delay_days": first_list_delay,
                            "deadline_basis": "STATUTORY_18_CALENDAR_MONTHS_FROM_INCORPORATION",
                            "evidence_ref": c.first_annual_list_status_evidence_ref,
                            "verified_at": str(c.first_annual_list_status_verified_at),
                            "verified_by": c.first_annual_list_status_verified_by,
                        },
                    ))
                elif (
                    c.first_annual_list_filed is True
                    and c.first_annual_list_filed_date is None
                ):
                    first_list_code = "FIRST_ANNUAL_LIST_STATUS_CONTRADICTORY"
                    first_list_description = (
                        "First annual-list status is verified as filed but the filing date is missing."
                    )
                    first_list_state = RuleState.CONTRADICTORY
                    first_list_eval_state = "UNKNOWN"
                else:
                    first_list_code = None
                    first_list_description = ""
                    first_list_state = RuleState.UNKNOWN
                    first_list_eval_state = "UNKNOWN"
                if first_list_deadline is None or not first_list_status_verified or (
                    c.first_annual_list_filed is True
                    and c.first_annual_list_filed_date is None
                ):
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code=first_list_code or "FIRST_ANNUAL_LIST_NOT_EVALUATED",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=first_list_description or "First annual-list status is not evaluable.",
                        statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                        state=first_list_state,
                        eval_state=first_list_eval_state,
                        detail={
                            "incorporation_date": c.incorporation_date.isoformat(),
                            "deadline": first_list_deadline.isoformat() if first_list_deadline else None,
                            "evidence_ref": c.first_annual_list_status_evidence_ref,
                        },
                    ))

            anchor_date = c.annual_list_anchor_date
            anchor_verified = bool(
                anchor_date is not None
                and c.annual_list_anchor_verified is True
                and c.annual_list_anchor_evidence_ref
            )
            if not anchor_verified:
                self._add_flag(ComplianceFlag(
                    rule_id="AR-001",
                    flag_code="ANNUAL_LIST_ANCHOR_UNRESOLVED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Section 36 annual-list timing cannot be evaluated without the "
                        "verified date of the first or only ordinary general meeting "
                        "in the relevant calendar year. The most recent AGM date is "
                        "not substituted."
                    ),
                    statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                    detail={
                        "last_agm_date_not_used_as_proxy": (
                            c.last_agm_date.isoformat() if c.last_agm_date else None
                        ),
                        "annual_list_anchor_verified": c.annual_list_anchor_verified,
                        "annual_list_anchor_evidence_ref": c.annual_list_anchor_evidence_ref,
                        "section36_first_list_18_month_deadline_candidate": (
                            add_calendar_months(c.incorporation_date, 18).isoformat()
                            if (
                                c.incorporation_date is not None
                                and "incorporation_date" in verified
                            ) else None
                        ),
                        "section36_first_list_candidate_only": True,
                        "section36_first_list_status": (
                            "REQUIRES_SEPARATE_FIRST_RETURN_FILING_EVIDENCE"
                        ),
                    },
                ))
            if anchor_verified:
                verified = set(getattr(c, "verified_fact_keys", ()) or ())
                filing_status_verified = (
                    c.annual_list_filing_status_verified is True
                    and bool(c.annual_list_filing_status_evidence_ref)
                    and c.annual_list_filing_status_verified_at is not None
                    and bool(c.annual_list_filing_status_verified_by)
                    and c.annual_list_anchor_verified is True
                    and bool(c.annual_list_anchor_evidence_ref)
                )
                event_type = CalendarEventType.ANNUAL_RETURN
                deadline = deadline_due_date_for_rule("AR-001", anchor_date, event_type=event_type)
                deadline_definition = get_deadline_definition("AR-001", anchor_date, event_type=event_type)
                period_value = (
                    deadline_definition.deadline_value
                    if deadline_definition and deadline_definition.deadline_value is not None
                    else deadline_definition.deadline_days if deadline_definition else None
                )
                period_unit = (
                    "calendar months"
                    if deadline_definition and deadline_definition.deadline_unit in {"MONTH", "MONTHS"}
                    else "calendar days"
                )
                if deadline is None:
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="ANNUAL_RETURN_DEADLINE_UNRESOLVED",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="The source-linked Schedule X deadline definition is unavailable or not enabled; annual-return timeliness is not evaluated.",
                        statutory_basis="Section 36(1)–(3), Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                    ))
                elif not filing_status_verified:
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="ANNUAL_RETURN_FILING_STATUS_UNVERIFIED",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="Annual-return filing status has not been verified against an authenticated RJSC filing record; no default is inferred.",
                        statutory_basis="Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                        detail={"annual_list_anchor_date": str(anchor_date), "deadline": str(deadline)},
                    ))
                elif c.annual_list_filed is False and self.today > deadline:
                    delay = (self.today - deadline).days
                    severity = Severity.RED if delay > 90 else Severity.YELLOW
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="ANNUAL_RETURN_DEFAULT",
                        severity=severity,
                        score_impact=self._graduated_ar_deduction(delay),
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=f"Authenticated RJSC evidence confirms Schedule X (Annual Return) was not filed within the source-linked {period_value} {period_unit} after the AGM. Overdue by {delay} days.",
                        statutory_basis="Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
                        detail={
                            "delay_days": delay,
                            "statutory_deadline": deadline.isoformat(),
                            "form": "Schedule X",
                            "deadline_period_value": period_value,
                            "deadline_period_unit": period_unit,
                            "deadline_basis": "RJSC_PROCEDURE",
                            "anchor_event": "first_or_only_ordinary_general_meeting_in_calendar_year",
                            "section36_first_list_18_month_deadline_candidate": (
                                add_calendar_months(c.incorporation_date, 18).isoformat()
                                if (
                                    c.incorporation_date is not None
                                    and "incorporation_date" in verified
                                ) else None
                            ),
                            "section36_first_list_candidate_only": True,
                            "evidence_ref": c.annual_list_filing_status_evidence_ref,
                            "verified_at": str(c.annual_list_filing_status_verified_at),
                            "verified_by": c.annual_list_filing_status_verified_by,
                        },
                    ))
                elif (
                    c.annual_list_filed is True
                    and c.annual_list_filed_date is not None
                    and c.annual_list_filed_date > deadline
                ):
                    delay = (c.annual_list_filed_date - deadline).days
                    severity = Severity.RED if delay > 90 else Severity.YELLOW
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="ANNUAL_RETURN_FILED_LATE",
                        severity=severity,
                        score_impact=self._graduated_ar_deduction(delay),
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=f"Authenticated RJSC evidence confirms Schedule X (Annual Return) was filed {delay} days after the source-linked {period_value} {period_unit} AGM deadline.",
                        statutory_basis="Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
                        detail={
                            "delay_days": delay,
                            "filed_date": str(c.annual_list_filed_date),
                            "deadline": str(deadline),
                            "deadline_basis": "RJSC_PROCEDURE",
                            "evidence_ref": c.annual_list_filing_status_evidence_ref,
                            "verified_at": str(c.annual_list_filing_status_verified_at),
                            "verified_by": c.annual_list_filing_status_verified_by,
                        },
                    ))
                elif c.annual_list_filed is None:
                    self._add_flag(ComplianceFlag(
                        rule_id="AR-001",
                        flag_code="ANNUAL_RETURN_FILING_STATUS_CONTRADICTORY",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="RJSC filing-status verification is recorded but the filed/not-filed result is missing.",
                        statutory_basis="Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
                        state=RuleState.CONTRADICTORY,
                        eval_state="UNKNOWN",
                    ))

        if c.unfiled_returns_count is not None and c.unfiled_returns_count >= 2:
            self._add_flag(ComplianceFlag(
                rule_id="AR-002",
                flag_code="ANNUAL_RETURN_BACKLOG_REVIEW_REQUIRED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"{c.unfiled_returns_count} annual returns are reported outstanding. "
                    "This is an internal review signal only; backlog alone does not "
                    "establish Registrar strike-off, dissolution or director liability."
                ),
                statutory_basis=(
                    "Section 36 and Schedule X (annual-return duty); Section 346 "
                    "governs a separate Registrar strike-off procedure."
                ),
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                is_black_override=False,
                escalation_pending=True,
                detail={
                    "unfiled_count": c.unfiled_returns_count,
                    "deadline_basis": "RJSC_PROCEDURE",
                    "basis_applies_per_unfiled_year": True,
                    "year_level_anchors_available": False,
                    "finding_state": "REQUIRES_LAWYER_JUDGMENT",
                },
            ))

        if c.unfiled_returns_count is not None and c.unfiled_returns_count >= 3:
            self._add_flag(ComplianceFlag(
                rule_id="AR-003",
                flag_code="ANNUAL_RETURN_BACKLOG_REVIEW_REQUIRED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"{c.unfiled_returns_count} annual returns are reported outstanding. "
                    "A three-year backlog does not itself prove that RJSC has begun "
                    "Section 346 proceedings, that the company is dissolved, or that "
                    "a director has incurred a separate penalty."
                ),
                statutory_basis=(
                    "Section 36 and Schedule X (annual-return duty); Section 346 "
                    "requires separate Registrar grounds and statutory notice steps."
                ),
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                is_black_override=False,
                escalation_pending=True,
                detail={
                    "unfiled_count": c.unfiled_returns_count,
                    "deadline_basis": "RJSC_PROCEDURE",
                    "basis_applies_per_unfiled_year": True,
                    "year_level_anchors_available": False,
                    "finding_state": "REQUIRES_LAWYER_JUDGMENT",
                },
            ))

        if c.annual_return_filed and c.annual_return_content_complete is False:
            verified = set(getattr(c, "verified_fact_keys", ()) or ())
            filing_status_verified = "annual_return_filed" in verified
            content_verified = "annual_return_content_complete" in verified
            missing = [
                label
                for field_name, label in (
                    ("schedule_x_attached", "Schedule X"),
                    ("balance_sheet_attached", "Balance Sheet"),
                    ("profit_loss_attached", "P&L Account"),
                    ("directors_list_attached", "Directors List"),
                    ("shareholders_list_attached", "Shareholders List"),
                )
                if field_name in verified and getattr(c, field_name, None) is False
            ]
            same_filing_evidence = self._facts_share_evidence_context(
                c, "annual_return_filed", "annual_return_content_complete"
            )
            if filing_status_verified and content_verified and same_filing_evidence:
                self._add_flag(ComplianceFlag(
                    rule_id="AR-004",
                    flag_code="ANNUAL_RETURN_VERIFIED_INCOMPLETE",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Authenticated RJSC filing evidence and a verified content "
                        "fact establish that the annual list/return is incomplete "
                        "under Section 36 and Schedule X."
                    ),
                    statutory_basis="Section 36, Schedule X, Companies Act 1994 (Bangladesh)",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={
                        "deadline_basis": "NO_FIXED_DEADLINE",
                        "finding_class": "CONTENT_DEFECT_NOT_DEADLINE_DEFAULT",
                        "missing": missing,
                        "verified_fact_keys": sorted(
                            verified.intersection({
                                "annual_return_content_complete",
                                "schedule_x_attached",
                                "balance_sheet_attached",
                                "profit_loss_attached",
                                "directors_list_attached",
                                "shareholders_list_attached",
                            })
                        ),
                        "filing_status_fact_verified": True,
                    },
                ))
            else:
                self._add_flag(ComplianceFlag(
                    rule_id="AR-004",
                    flag_code="ANNUAL_RETURN_CONTENT_REQUIRES_VERIFICATION",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "The profile reports incomplete annual-return content, but "
                        "the filing receipt and content checklist are not both "
                        "verified. This is an evidence-review prompt, not a breach."
                    ),
                    statutory_basis="Section 36, Schedule X, Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                    detail={"reported_missing": missing},
                ))

# ───────────────────────────────────────────────────────────────────
# MODULE 4: DIRECTORS
# ───────────────────────────────────────────────────────────────────
    def _run_director_rules(self, c: CompanyProfile) -> None:
        for change in c.director_changes:
            if change.event_type == "appointment":
                rule_id = "DIR-001"
                event_type_resolved = True
            elif change.event_type in ("resignation", "removal", "death"):
                rule_id = "DIR-002"
                event_type_resolved = True
            else:
                # An unclassified but evidenced director event remains a
                # non-scoring candidate; it is not treated as an appointment.
                rule_id = "DIR-001" if change.event_date is not None else None
                event_type_resolved = False
            if (
                change.event_date is None
                or not change.event_date_verified
                or not change.event_date_evidence_ref
            ):
                if change.event_type in ("appointment", "resignation", "removal", "death") and rule_id is not None:
                    self._add_flag(ComplianceFlag(
                        rule_id=rule_id,
                        flag_code="DIRECTOR_EVENT_DATE_INSUFFICIENT_DATA",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "The appointment/cessation event date is missing or lacks "
                            "independent provenance; the Section 115 filing period cannot be calculated."
                        ),
                        statutory_basis="Section 115(2), Companies Act 1994 (Bangladesh)",
                        detail={"director_id": change.director_id, "event_type": change.event_type},
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                    ))
                continue
            delay = (self.today - change.event_date).days
            director_deadline_status = (
                evaluate_deadline(
                    rule_id,
                    change.event_date,
                    (
                        change.form_filed_date
                        if change.form_filed_verified and change.form_filed_evidence_ref
                        else None
                    ),
                    evaluation_timestamp=self.today,
                    filing_absence_verified=(
                        change.form_filed is False
                        and change.form_filed_verified
                        and bool(change.form_filed_evidence_ref)
                    ),
                    event_type=CalendarEventType.FORM_XII,
                )
                if rule_id is not None and event_type_resolved
                else DeadlineStatus.INSUFFICIENT_DATA
            )

            if rule_id in {"DIR-001", "DIR-002"} and (
                change.form_filed is None
                or not change.form_filed_verified
                or not change.form_filed_evidence_ref
            ):
                self._add_flag(ComplianceFlag(
                    rule_id=rule_id,
                    flag_code="DIRECTOR_FORM_XII_STATUS_UNKNOWN",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Director Form XII filing status is unknown. Obtain the "
                        "authenticated RJSC filing record or registry response; "
                        "non-production is not proof of non-filing."
                    ),
                    statutory_basis="Section 115(2), Companies Act 1994 (Bangladesh)",
                    detail={"director_id": change.director_id},
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))

            if (
                rule_id is not None
                and change.form_filed is not None
                and change.form_filed_verified
                and bool(change.form_filed_evidence_ref)
                and director_deadline_status == DeadlineStatus.INSUFFICIENT_DATA
            ):
                self._add_flag(ComplianceFlag(
                    rule_id=rule_id,
                    flag_code="DIRECTOR_FORM_XII_DEADLINE_NOT_EVALUATED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Verified Form XII filing status exists, but no unique "
                        "source-linked deadline definition is available for this "
                        "event. Timeliness remains unknown."
                    ),
                    statutory_basis="Section 115(2), Companies Act 1994 (Bangladesh)",
                    detail={
                        "director_id": change.director_id,
                        "event_type": change.event_type,
                        "deadline_status": director_deadline_status.value,
                        "event_date": change.event_date.isoformat(),
                        "event_date_verified": True,
                        "event_date_evidence_ref": change.event_date_evidence_ref,
                        "form_filed": change.form_filed,
                        "filing_status_verified": True,
                        "filing_evidence_ref": change.form_filed_evidence_ref,
                    },
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))

            if (
                rule_id is not None
                and change.form_filed is False
                and change.form_filed_verified
                and bool(change.form_filed_evidence_ref)
                and event_type_resolved
                and director_deadline_status == DeadlineStatus.VIOLATION
            ):
                if change.event_type == "appointment":
                    rule_id = "DIR-001"
                    flag_code = "FORM_XII_APPOINTMENT_REQUIRES_REVIEW"
                elif change.event_type in ("resignation", "removal", "death"):
                    rule_id = "DIR-002"
                    flag_code = "FORM_XII_CESSATION_REQUIRES_REVIEW"
                else:
                    rule_id = "DIR-001"
                    flag_code = "FORM_XII_CHANGE_REQUIRES_REVIEW"

                director_deadline = deadline_due_date_for_rule(
                    rule_id, change.event_date, event_type=CalendarEventType.FORM_XII
                )
                filing_or_assessment_date = getattr(change, "form_filed_date", None) or self.today
                days_overdue = (
                    max(0, (filing_or_assessment_date - director_deadline).days)
                    if director_deadline is not None else 0
                )
                director_definition = get_deadline_definition(
                    rule_id, change.event_date, event_type=CalendarEventType.FORM_XII
                )
                period_value = (
                    director_definition.deadline_value
                    if director_definition and director_definition.deadline_value is not None
                    else director_definition.deadline_days if director_definition else None
                )
                self._add_flag(ComplianceFlag(
                    rule_id=rule_id,
                    flag_code=flag_code,
                    severity=Severity.YELLOW,
                    score_impact=10,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        f"Verified RJSC filing evidence shows no Form XII filing "
                        f"by the source-linked Section 115(2) deadline for the "
                        f"{change.event_type} event ({days_overdue} days overdue; "
                        f"source-linked period: {period_value} days). "
                        "This is a filing-default assessment only; it does not "
                        "invalidate the director appointment or determine a penalty."
                    ),
                    statutory_basis="Section 115(2), Companies Act 1994 (Bangladesh)",
                    detail={
                        "director_id": change.director_id,
                        "delay": days_overdue,
                        "type": change.event_type,
                        "deadline": director_deadline.isoformat() if director_deadline else None,
                        "form": "Form XII",
                        "deadline_period_days": period_value,
                        "deadline_period_value": period_value,
                        "anchor_event": director_definition.anchor_event if director_definition else None,
                        "event_date_verified": True,
                        "event_date_evidence_ref": change.event_date_evidence_ref,
                        "filing_status_verified": True,
                        "filing_evidence_ref": change.form_filed_evidence_ref,
                    },
                    state=RuleState.NON_COMPLIANT,
                    eval_state="VIOLATION",
                ))

                # >365 days is an NLC internal escalation threshold, not a
                # separate statutory deadline or a continuing-offence rule.
                if delay > 365:
                    self._add_flag(ComplianceFlag(
                        rule_id="DIR-003",
                        flag_code="DIRECTOR_FILING_LONG_DELAY_INTERNAL_ESCALATION",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                        description=(
                            f"NLC internal follow-up threshold exceeded ({delay} days). "
                            "This is a commercial escalation policy, not an additional "
                            "statutory offence or daily penalty. The underlying filing "
                            "duty and any consequence require separate legal review."
                        ),
                        statutory_basis="Section 115(2), Companies Act 1994 (Bangladesh); 365-day threshold is NLC policy only",
                        detail={"director_id": change.director_id, "delay": delay, "policy_threshold_days": 365},
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                    ))

                if change.event_type in ("resignation", "removal", "death"):
                    self._add_flag(ComplianceFlag(
                        rule_id="DIR-004",
                        flag_code="DIRECTOR_CESSATION_LEGAL_EFFECT_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "Cessation particulars are reported late or unfiled. The "
                            "effect on third-party reliance and any continuing liability "
                            "requires case-specific legal review; non-filing alone does "
                            "not automatically establish continuing director liability."
                        ),
                        statutory_basis="Section 115, Companies Act 1994 (Bangladesh)",
                        detail={"director_id": change.director_id, "legal_review_required": True},
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                    ))

            # DIR-007 is limited to the founding-director consent required
            # before registration by s.92(1)(ক). It is not a 30-day post-
            # appointment filing rule. Later director appointments do not
            # trigger this statutory consent test.
            # Section 93(2) consent is a distinct filing from Form XII. Do not
            # infer it from form_filed; require its own verified status.
            consent_deadline_status = evaluate_deadline(
                "DIR-007",
                change.event_date,
                change.consent_filed_date,
                evaluation_timestamp=self.today,
                filing_absence_verified=(
                    change.consent_filed is False
                    and change.consent_verified
                    and bool(change.consent_evidence_ref)
                ),
            )
            if (
                change.event_type == "appointment"
                and change.consent_filed is not None
                and change.consent_verified
                and bool(change.consent_evidence_ref)
                and consent_deadline_status == DeadlineStatus.INSUFFICIENT_DATA
            ):
                self._add_flag(ComplianceFlag(
                    rule_id="DIR-007",
                    flag_code="DIRECTOR_CONSENT_DEADLINE_NOT_EVALUATED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Verified director consent filing status is recorded, but "
                        "the source-linked Form IX deadline is unresolved. No "
                        "statutory breach or score is assigned."
                    ),
                    statutory_basis=(
                        "Section 93(2), Companies Act 1994 (Bangladesh); "
                        "section 92/Form IX mapping requires review"
                    ),
                    detail={
                        "director_id": change.director_id,
                        "form": "Form IX",
                        "deadline_status": consent_deadline_status.value,
                        "consent_filed": change.consent_filed,
                        "event_date": change.event_date.isoformat()
                        if change.event_date
                        else None,
                        "consent_status_verified": True,
                        "consent_evidence_ref": change.consent_evidence_ref,
                    },
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))

            if (
                change.event_type == "appointment"
                and c.incorporation_date is not None
                and "incorporation_date" in set(getattr(c, "verified_fact_keys", ()) or ())
                and change.event_date is not None
                and change.event_date <= c.incorporation_date
                and change.consent_verified
                and bool(change.consent_evidence_ref)
            ):
                consent_date_verified = (
                    change.consent_filed_date is not None
                    and "director_consent_filed_date" in set(
                        getattr(c, "verified_fact_keys", ()) or ()
                    )
                )
                consent_missing_verified = (
                    change.consent_filed is False and consent_date_verified
                )
                consent_late_verified = (
                    consent_date_verified
                    and change.consent_filed_date is not None
                    and change.consent_filed_date >= c.incorporation_date
                )
                if consent_missing_verified or consent_late_verified:
                    self._add_flag(ComplianceFlag(
                        rule_id="DIR-007",
                        flag_code="FOUNDING_DIRECTOR_CONSENT_BEFORE_REGISTRATION_REQUIRES_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "Verified founding-director consent evidence requires "
                            "review against the s.92(1)(ক) requirement that written "
                            "consent be filed before registration. No 30-day post-"
                            "appointment statutory deadline is applied."
                        ),
                        statutory_basis="Section 92(1)(ক), Companies Act 1994 (Bangladesh)",
                        detail={
                            "director_id": change.director_id,
                            "company_registration_date": c.incorporation_date.isoformat(),
                            "consent_filed_date": (
                                change.consent_filed_date.isoformat()
                                if change.consent_filed_date else None
                            ),
                            "consent_evidence_ref": change.consent_evidence_ref,
                            "deadline_basis": "BEFORE_REGISTRATION",
                            "score_impact": 0,
                        },
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                    ))

                self._add_flag(ComplianceFlag(
                    rule_id="DIR-007",
                    flag_code="DIRECTOR_CONSENT_FILING_REQUIRES_REVIEW",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        f"Written director consent is reported outside the source-linked Form IX "
                        f"deadline ({consent_delay} days overdue). The source-linked "
                        "period and trigger must be reconciled with sections 92/93 "
                        "and current RJSC Form IX instructions. "
                        "No default is determined without authenticated filing evidence."
                    ),
                    statutory_basis="Section 93(2), Companies Act 1994 (Bangladesh); section 92/Form IX mapping requires review",
                    detail={
                        "director_id": change.director_id,
                        "delay": consent_delay,
                        "statutory_deadline": consent_due_date.isoformat() if consent_due_date else None,
                        "form": "Form IX",
                        "deadline_period_value": consent_period_value,
                        "anchor_event": consent_definition.anchor_event if consent_definition else None,
                    },
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 5: SHAREHOLDING
    # ───────────────────────────────────────────────────────────────────
    def _run_shareholder_rules(self, c: CompanyProfile) -> None:
        # SH-001: every verified allotment has its own Form XV filing clock.
        # SH-002: section 158 is triggered by both allotment and registered transfer.
        # SH-003: Form IV clock starts from a verified capital-increase resolution.
        # Unverified events or filing/certificate states remain UNKNOWN, never FAIL.
        events = [
            event for event in c.share_compliance_events
            if event.event_verified and event.event_evidence_ref
        ]

        overdue_allotments = []
        overdue_certificates = []
        overdue_capital_increases = []
        for event in events:
            delay = (self.today - event.event_date).days
            if delay < 0:
                continue

            if (
                event.event_type == "ALLOTMENT"
                and event.filing_form == "FORM_XV"
                and event.filing_status_verified
                and event.filing_status is False
                and event.filing_evidence_ref
            ):
                due_date = deadline_due_date_for_rule("SH-001", event.event_date)
                if due_date is not None and self.today > due_date:
                    overdue_allotments.append((event, (self.today - due_date).days))

            # SH-002 is PARTIAL. A missing certificate_issued field is not equivalent
            # to failure to prepare certificates and keep them ready for delivery
            # under s.158(1); preserve only a neutral counsel-review prompt.
            if (
                event.event_type in {"ALLOTMENT", "TRANSFER_REGISTERED"}
                and event.certificate_status_verified
                and event.certificate_issued is False
                and event.certificate_evidence_ref
                and event.event_date <= self.today
                and event.event_date + timedelta(days=90) < self.today
                and not (
                    event.conditions_of_issue_verified
                    and event.conditions_of_issue_exception is True
                    and bool(event.conditions_of_issue_evidence_ref)
                )
            ):
                overdue_certificates.append((event, delay))

            if (
                event.event_type == "CAPITAL_INCREASE_RESOLUTION"
                and event.filing_form == "FORM_IV"
                and event.filing_status_verified
                and event.filing_status is False
                and event.filing_evidence_ref
            ):
                due_date = deadline_due_date_for_rule("SH-003", event.event_date)
                if due_date is not None and self.today > due_date:
                    overdue_capital_increases.append((event, (self.today - due_date).days))

        if overdue_allotments:
            event, delay = max(overdue_allotments, key=lambda item: item[1])
            allotment_deadline = deadline_due_date_for_rule("SH-001", event.event_date)
            allotment_definition = get_deadline_definition("SH-001")
            allotment_period = (
                allotment_definition.deadline_value
                if allotment_definition and allotment_definition.deadline_value is not None
                else allotment_definition.deadline_days if allotment_definition else None
            )
            self._add_flag(ComplianceFlag(
                rule_id="SH-001",
                flag_code="FORM_XV_ALLOTMENT_NOT_FILED",
                severity=Severity.YELLOW if delay < 90 else Severity.RED,
                score_impact=8,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"Verified allotment event {event.event_reference} has no verified "
                    f"Form XV filing after the source-linked section 151 period; {delay} days overdue."
                ),
                statutory_basis="Section 151, Companies Act 1994 (Bangladesh)",
                detail={
                    "event_reference": event.event_reference,
                    "event_date": event.event_date.isoformat(),
                    "delay_days": delay,
                    "elapsed_days": (self.today - event.event_date).days,
                    "statutory_deadline": allotment_deadline.isoformat() if allotment_deadline else None,
                    "form": "Form XV",
                    "deadline_period_days": allotment_period,
                    "anchor_event": allotment_definition.anchor_event if allotment_definition else None,
                    "filing_evidence_ref": event.filing_evidence_ref,
                    "overdue_event_count": len(overdue_allotments),
                },
            ))

        if overdue_certificates:
            event, delay = max(overdue_certificates, key=lambda item: item[1])
            self._add_flag(ComplianceFlag(
                rule_id="SH-002",
                flag_code="SHARE_CERTIFICATE_READINESS_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"Verified {event.event_type.lower()} event {event.event_reference} "
                    "has a verified certificate-status issue requiring counsel review. "
                    "The profile field does not establish whether the certificate was prepared and kept ready for delivery under s.158(1); "
                    "this partial rule is informational only and determines no breach."
                    "has a certificate-status issue requiring counsel review. The profile field "
                    "does not establish whether the certificate was prepared and kept ready for "
                    "delivery. Section 158(1) allows conditions of issue to provide otherwise; "
                    "the exception must be checked before any conclusion. This is a company-to-"
                    "member duty, not an RJSC filing, and this prompt is non-scoring."
                ),
                statutory_basis="Section 158(1), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "event_reference": event.event_reference,
                    "event_type": event.event_type,
                    "event_date": event.event_date.isoformat(),
                    "deadline_candidate": (event.event_date + timedelta(days=90)).isoformat(),
                    "deadline_basis": "90_CALENDAR_DAYS_SUBJECT_TO_CONDITIONS_OF_ISSUE",
                    "conditions_of_issue_exception": event.conditions_of_issue_exception,
                    "conditions_of_issue_verified": event.conditions_of_issue_verified,
                    "conditions_of_issue_evidence_ref": event.conditions_of_issue_evidence_ref,
                    "delay_days": delay,
                    "certificate_evidence_ref": event.certificate_evidence_ref,
                    "overdue_event_count": len(overdue_certificates),
                },
            ))

        if overdue_capital_increases:
            event, delay = max(overdue_capital_increases, key=lambda item: item[1])
            capital_increase_deadline = deadline_due_date_for_rule("SH-003", event.event_date)
            capital_increase_definition = get_deadline_definition("SH-003")
            capital_increase_period = (
                capital_increase_definition.deadline_value
                if capital_increase_definition and capital_increase_definition.deadline_value is not None
                else capital_increase_definition.deadline_days if capital_increase_definition else None
            )
            self._add_flag(ComplianceFlag(
                rule_id="SH-003",
                flag_code="FORM_IV_CAPITAL_INCREASE_NOT_FILED",
                severity=Severity.YELLOW if delay < 90 else Severity.RED,
                score_impact=8,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"Verified capital-increase resolution {event.event_reference} has no "
                    f"verified Form IV filing after the source-linked section 56 deadline; {delay} days overdue."
                ),
                statutory_basis="Section 56, Companies Act 1994 (Bangladesh)",
                detail={
                    "event_reference": event.event_reference,
                    "event_date": event.event_date.isoformat(),
                    "delay_days": delay,
                    "elapsed_days": (self.today - event.event_date).days,
                    "statutory_deadline": capital_increase_deadline.isoformat() if capital_increase_deadline else None,
                    "form": "Form IV",
                    "deadline_period_days": capital_increase_period,
                    "anchor_event": capital_increase_definition.anchor_event if capital_increase_definition else None,
                    "filing_evidence_ref": event.filing_evidence_ref,
                    "overdue_event_count": len(overdue_capital_increases),
                },
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 6: SHARE TRANSFERS
    # ───────────────────────────────────────────────────────────────────
    def _run_transfer_rules(self, c: CompanyProfile) -> None:
        for transfer in c.share_transfers:
            transfer_review_flags = []

            # Section 38(3): verify a duly executed/stamped transfer instrument.
            # Missing or unproduced records are review prompts, not proof of absence.
            if transfer.instrument_recorded is False or transfer.form_117_filed is False:
                flag = ComplianceFlag(
                    rule_id="TR-001",
                    flag_code="TRANSFER_INSTRUMENT_REQUIRES_VERIFICATION",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Internal review signal only: verify the prescribed transfer "
                        "instrument, signatures, stamping, share certificate and any "
                        "statutory exception under section 38(3). A missing upload is "
                        "not proof that no valid instrument exists."
                    ),
                    statutory_basis="Section 38(3), Companies Act 1994 (Bangladesh)",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={"transfer_id": transfer.transfer_id},
                )
                self._add_flag(flag)
                transfer_review_flags.append(flag)

            # Stamp duty depends on the instrument, execution facts and current
            # Schedule I. Never infer non-payment from a missing receipt alone.
            if transfer.stamp_duty_applicability_verified and transfer.stamp_duty_paid is False:
                flag = ComplianceFlag(
                    rule_id="TR-002",
                    flag_code="STAMP_DUTY_REQUIRES_INSTRUMENT_REVIEW",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Internal review signal only: verify instrument category, "
                        "execution/registration facts, current Stamp Act Schedule I "
                        "rate, exemption/adjudication and authenticated payment evidence. "
                        "No inadmissibility or invalidity is determined."
                    ),
                    statutory_basis="Stamp Act 1899, current Schedule I and applicable amendments",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={"transfer_id": transfer.transfer_id},
                )
                self._add_flag(flag)
                transfer_review_flags.append(flag)

            # Board approval is not universal. It is relevant only where the
            # company's actual Articles impose a valid restriction.
            restriction_applies = (
                transfer.aoa_restriction_apply is True
                and bool(transfer.articles_clause_evidence_ref)
            )
            board_approval_missing = (
                restriction_applies and transfer.board_approval_obtained is False
            )
            if board_approval_missing:
                flag = ComplianceFlag(
                    rule_id="TR-003",
                    flag_code="ARTICLES_TRANSFER_RESTRICTION_REQUIRES_REVIEW",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Internal review signal only: an Articles transfer restriction "
                        "is reported and board approval is not verified. Review the "
                        "operative Articles, transfer class, notice, board powers and "
                        "section 38(7). Board approval is not a universal statutory requirement."
                    ),
                    statutory_basis="Section 38(7), Companies Act 1994 (Bangladesh), and the company’s Articles",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={"transfer_id": transfer.transfer_id},
                )
                self._add_flag(flag)
                transfer_review_flags.append(flag)

            # Section 38(4): where registration is refused, the company
            # must notify both transferor and transferee within 30 days of
            # lodgement. Do not infer refusal or non-notice from missing data.
            if (
                transfer.registration_refused is True
                and transfer.refusal_notice_sent is False
                and transfer.instrument_lodged_date is not None
                and bool(transfer.refusal_decision_evidence_ref)
            ):
                refusal_delay = (self.today - transfer.instrument_lodged_date).days
                if refusal_delay > 30:
                    flag = ComplianceFlag(
                        rule_id="TR-004",
                        flag_code="TRANSFER_REFUSAL_NOTICE_REQUIRES_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            f"A refusal to register is reported but notice to both "
                            f"parties is not verified {refusal_delay} days after the "
                            "instrument was lodged. Section 38(4) requires notice "
                            "within 30 days; verify lodgement, refusal, dispatch and "
                            "receipt evidence before any default conclusion."
                        ),
                        statutory_basis="Section 38(4), Companies Act 1994 (Bangladesh)",
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                        detail={"transfer_id": transfer.transfer_id, "delay": refusal_delay},
                    )
                    self._add_flag(flag)
                    transfer_review_flags.append(flag)

            # Section 38(7) preserves the company's power under its Articles
            # to refuse registration; it does not make every restricted transfer
            # automatically void. Require proof it was registered despite the restriction.
            if (
                transfer.transfer_registered is True
                and bool(transfer.transfer_registration_evidence_ref)
                and board_approval_missing
            ):
                flag = ComplianceFlag(
                    rule_id="TR-005",
                    flag_code="REGISTERED_TRANSFER_DESPITE_REPORTED_ARTICLES_RESTRICTION",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.CORPORATE_RESCUE,
                    description=(
                        "Internal review signal only: a transfer is reported registered "
                        "despite an Articles restriction and missing board approval. "
                        "Section 38(7) concerns the company's power to refuse registration; "
                        "do not declare the transfer void or title absent without counsel "
                        "review of the Articles, registration, notices and remedies."
                    ),
                    statutory_basis="Section 38(7), Companies Act 1994 (Bangladesh), and the company's Articles",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={"transfer_id": transfer.transfer_id},
                )
                self._add_flag(flag)
                transfer_review_flags.append(flag)

            if len(transfer_review_flags) >= 2:
                self._add_flag(ComplianceFlag(
                    rule_id="TR-006",
                    flag_code="TRANSFER_RECORD_REVIEW_COMPOSITE",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                    description=(
                        f"{len(transfer_review_flags)} transfer-record review signals "
                        "require document and Articles reconciliation. This composite "
                        "is not a statutory breach or invalidity finding."
                    ),
                    statutory_basis="Sections 34 and 38, Companies Act 1994 (Bangladesh), and applicable Articles",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    detail={"transfer_id": transfer.transfer_id, "count": len(transfer_review_flags)},
                ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 7: STATUTORY REGISTERS
    # ───────────────────────────────────────────────────────────────────
    def _run_register_rules(self, c: CompanyProfile) -> None:
        """Evaluate only register facts whose absence is explicitly verified.

        The legacy maintained_registers array is an unattributed profile field.
        It is not evidence that a statutory register does not exist.
        """
        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        register_fields = {
            "members": "register_of_members_maintained",
            "directors": "register_of_directors_maintained",
            "charges": "register_of_charges_maintained",
            "minutes_agm": "minutes_book_agm_maintained",
            "minutes_board": "minutes_book_board_maintained",
        }
        verified_missing = {
            register_name: field_name
            for register_name, field_name in register_fields.items()
            if field_name in verified and getattr(c, field_name, None) is False
        }
        core_names = {"members", "charges", "minutes_agm", "minutes_board"}
        core_missing = sorted(core_names.intersection(verified_missing))
        non_core_missing = sorted(set(verified_missing) - core_names)

        if non_core_missing:
            # The generic director-register inventory signal needs a separate
            # proposition/evidence review; do not turn it into a scored breach.
            self._add_flag(ComplianceFlag(
                rule_id="REG-001",
                flag_code="STATUTORY_REGISTER_REVIEW_REQUIRED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "A verified register-status fact requires review of the exact "
                    "register duty, company scope, Articles and statutory source. "
                    "This aggregate signal is not a confirmed statutory breach."
                ),
                statutory_basis=(
                    "Companies Act 1994 (Bangladesh) and applicable Articles; "
                    "individual register duties require their own statutory mapping"
                ),
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"verified_missing_registers": non_core_missing},
            ))

        if core_missing:
            parts = []
            if "members" in core_missing:
                parts.append("Members register (Section 34 — internal)")
            if "charges" in core_missing:
                parts.append("Charges register (Section 174 — internal)")
            if "minutes_agm" in core_missing or "minutes_board" in core_missing:
                parts.append("Meeting minutes (Section 89 — internal)")

            self._add_flag(ComplianceFlag(
                rule_id="REG-002",
                flag_code="CORE_REGISTERS_VERIFIED_ABSENT",
                severity=Severity.RED,
                score_impact=12,
                revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                description=(
                    "Verified absence of core statutory records: "
                    f"{', '.join(core_missing)}. "
                    f"Legal basis: {'; '.join(parts)}. "
                    "Only the individually verified document-backed register facts "
                    "are included; legacy register inventories and missing uploads "
                    "do not establish absence."
                ),
                statutory_basis="Sections 34, 89, 174, Companies Act 1994 (Bangladesh)",
                state=RuleState.VERIFIED_ABSENT,
                eval_state="VIOLATION",
                detail={
                    "missing_core": core_missing,
                    "verified_fact_keys": sorted(verified_missing.values()),
                    "obligation_types_distinguished": True,
                },
            ))

        # Section 34(2) permits a notified alternative location. A verified
        # non-office location is therefore a review prompt, not an automatic breach.
        if (
            "register_location" in verified
            and c.register_location != "registered_office"
        ):
            self._add_flag(ComplianceFlag(
                rule_id="REG-003",
                flag_code="REGISTER_LOCATION_REQUIRES_NOTICE_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Verified register location differs from the registered office. "
                    "Check Board authority, the alternative-location notice and the "
                    "statutory inspection requirements before determining compliance."
                ),
                statutory_basis="Unresolved location proposition; Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"location": c.register_location},
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 8: REGISTERED OFFICE
    # ───────────────────────────────────────────────────────────────────
    def _run_office_rules(self, c: CompanyProfile) -> None:
        if not c.registered_office_change_date or c.form_vi_filed is not False:
            return
        resolution_definition = get_deadline_definition("OFF-001")
        deadline = deadline_due_date_for_rule(
            "OFF-001", c.registered_office_change_date
        )
        if deadline is None:
            self._add_flag(ComplianceFlag(
                rule_id="OFF-001",
                flag_code="REGISTERED_OFFICE_DEADLINE_UNRESOLVED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="The source-linked Form VI deadline definition is unavailable or not enabled; no late-filing conclusion is determined.",
                statutory_basis="Section 77(2), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
            ))
            return
        if self.today <= deadline:
            return
        delay = (self.today - deadline).days
        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        office_facts_verified = (
            {"registered_office_change_date", "form_vi_filed"}.issubset(verified)
            and self._facts_share_evidence_context(
                c, "registered_office_change_date", "form_vi_filed"
            )
        )
        if office_facts_verified:
            self._add_flag(ComplianceFlag(
                rule_id="OFF-001",
                flag_code="REGISTERED_OFFICE_CHANGE_VERIFIED_NOT_FILED",
                severity=Severity.YELLOW if delay < 90 else Severity.RED,
                score_impact=3,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"Verified registered-office change has no verified Form VI filing "
                    f"receipt by the source-linked Section 77 deadline; {delay} days overdue."
                ),
                statutory_basis="Section 77(2), Companies Act 1994 (Bangladesh)",
                state=RuleState.VERIFIED_ABSENT,
                eval_state="VIOLATION",
                detail={
                    "delay_days": delay,
                    "deadline": deadline.isoformat(),
                    "form": "Form VI",
                    "verified_fact_keys": ["registered_office_change_date", "form_vi_filed"],
                },
            ))
        else:
            self._add_flag(ComplianceFlag(
                rule_id="OFF-001",
                flag_code="REGISTERED_OFFICE_CHANGE_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "A registered-office change and missing Form VI are reported, but "
                    "the change date and RJSC filing status are not both verified and "
                    "linked to the same event. This is not a confirmed breach."
                ),
                statutory_basis="Section 77(2), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"delay_days_reported": delay, "deadline": deadline.isoformat(), "form": "Form VI", "anchor_event": resolution_definition.anchor_event if resolution_definition else None},
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 9: CAPITAL & CHARGES
    # ───────────────────────────────────────────────────────────────────
    def _run_capital_rules(self, c: CompanyProfile) -> None:
        if c.capital_increase_date and c.capital_increase_resolution is False:
            self._add_flag(ComplianceFlag(
                rule_id="CAP-001",
                flag_code="CAPITAL_ALTERATION_AUTHORITY_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Internal review signal only: verify the exact capital alteration "
                    "type, Articles authority and resolution required by section 53. "
                    "Section 54 addresses specified consolidation/conversion/subdivision "
                    "notices; increase of registered share capital is separately governed "
                    "by section 56. Do not assume a special resolution without the Act "
                    "and the company's Articles."
                ),
                statutory_basis="Sections 53, 54 and 56, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
            ))

        for charge in c.charges:
            registration_unknown = []
            if not charge.creation_date_verified or not charge.creation_date_evidence_ref:
                registration_unknown.append("CHARGE_CREATION_DATE_UNVERIFIED")
            if (
                charge.registrable_under_s159 is None
                or not charge.registrability_verified
                or not charge.registrability_evidence_ref
            ):
                registration_unknown.append("SECTION_159_REGISTRABILITY_UNKNOWN")
            elif charge.registrable_under_s159 is False:
                registration_unknown = []
            if charge.created_outside_bangladesh is None or not charge.foreign_creation_status_verified:
                registration_unknown.append("CHARGE_CREATION_LOCATION_UNVERIFIED")
            elif charge.created_outside_bangladesh is True and (
                charge.constructive_receipt_date is None
                or not charge.constructive_receipt_date_verified
                or not charge.constructive_receipt_evidence_ref
            ):
                registration_unknown.append("FOREIGN_CHARGE_CONSTRUCTIVE_RECEIPT_DATE_UNVERIFIED")
            if (
                charge.form_xviii_filed is None
                or not charge.form_xviii_filing_status_verified
                or not charge.form_xviii_filing_evidence_ref
            ):
                registration_unknown.append("RJSC_FORM_XVIII_STATUS_UNVERIFIED")
            if charge.form_xviii_filed is True and charge.form_xviii_filed_date is None:
                registration_unknown.append("FORM_XVIII_FILING_DATE_UNKNOWN")
            if charge.form_xviii_filed is False and charge.form_xviii_filed_date is not None:
                registration_unknown.append("FORM_XVIII_STATUS_DATE_CONFLICT")

            registrability_verified_not_applicable = (
                charge.registrable_under_s159 is False
                and charge.registrability_verified
                and bool(charge.registrability_evidence_ref)
            )
            if registration_unknown and not registrability_verified_not_applicable:
                self._add_flag(ComplianceFlag(
                    rule_id="CAP-002",
                    flag_code="CHARGE_REGISTRATION_REQUIRES_EVIDENCE_REVIEW",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="Charge registration status, creation date or Section 159 applicability is not sufficiently evidenced. Missing evidence is UNKNOWN, not proof of non-registration.",
                    statutory_basis="Section 159(1), Companies Act 1994 (Bangladesh)",
                    detail={"charge_id": charge.charge_id, "unknown_reasons": registration_unknown},
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            elif charge.registrable_under_s159 is True:
                deadline_anchor_date = (
                    charge.constructive_receipt_date
                    if charge.created_outside_bangladesh is True
                    else charge.creation_date
                )
                deadline_anchor_event = (
                    "CONSTRUCTIVE_POSTAL_RECEIPT_DATE"
                    if charge.created_outside_bangladesh is True
                    else "CHARGE_CREATION_DATE"
                )
                registration_deadline = deadline_due_date_for_rule(
                    "CAP-002", deadline_anchor_date
                )
                registration_status = evaluate_deadline(
                    "CAP-002",
                    deadline_anchor_date,
                    (
                        charge.form_xviii_filed_date
                        if charge.form_xviii_filing_status_verified
                        and charge.form_xviii_filing_evidence_ref
                        else None
                    ),
                    evaluation_timestamp=self.today,
                    filing_absence_verified=(
                        charge.form_xviii_filed is False
                        and charge.form_xviii_filing_status_verified
                        and bool(charge.form_xviii_filing_evidence_ref)
                    ),
                )
                if charge.form_xviii_filed is False and registration_deadline is not None:
                    days_overdue = (self.today - registration_deadline).days
                    if registration_status == DeadlineStatus.VIOLATION:
                        self._add_flag(ComplianceFlag(
                            rule_id="CAP-002",
                            flag_code="CHARGE_NOT_REGISTERED",
                            severity=Severity.YELLOW if days_overdue < 90 else Severity.RED,
                            score_impact=5,
                            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                            description=(
                                f"{charge.charge_type} charge (Tk {charge.amount_bdt:,.2f}) "
                                f"was not registered by the source-linked Section 159(1) "
                                f"deadline after creation. Overdue by {days_overdue} days."
                            ),
                            statutory_basis="Section 159(1), Companies Act 1994 (Bangladesh)",
                            detail={
                                "charge_id": charge.charge_id,
                                "creation_date": charge.creation_date.isoformat(),
                                "deadline_anchor_event": deadline_anchor_event,
                                "deadline_anchor_date": deadline_anchor_date.isoformat(),
                                "constructive_receipt_date": (
                                    charge.constructive_receipt_date.isoformat()
                                    if charge.constructive_receipt_date else None
                                ),
                                "statutory_deadline": registration_deadline.isoformat(),
                                "statutory_period_days": (registration_deadline - deadline_anchor_date).days,
                                "days_overdue": days_overdue,
                                "form": "Form XVIII",
                                "amount": charge.amount_bdt,
                                "creation_date_evidence_ref": charge.creation_date_evidence_ref,
                                "registrability_evidence_ref": charge.registrability_evidence_ref,
                                "form_xviii_filing_evidence_ref": charge.form_xviii_filing_evidence_ref,
                            },
                            state=RuleState.NON_COMPLIANT,
                            eval_state="VIOLATION",
                        ))
                elif (
                    charge.form_xviii_filed is True
                    and charge.form_xviii_filed_date is not None
                    and registration_deadline is not None
                    and registration_status == DeadlineStatus.VIOLATION
                ):
                    days_late = (charge.form_xviii_filed_date - registration_deadline).days
                    self._add_flag(ComplianceFlag(
                        rule_id="CAP-002",
                        flag_code="CHARGE_REGISTERED_LATE_REQUIRES_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description="Form XVIII filing is evidenced after the source-linked Section 159(1) period. Review any Registrar extension and the statutory consequence, which is voidness against a liquidator and creditor; do not describe this as a fine or infer automatic cure.",
                        statutory_basis="Section 159(1), Companies Act 1994 (Bangladesh)",
                        detail={
                            "charge_id": charge.charge_id,
                            "creation_date": charge.creation_date.isoformat(),
                            "deadline_anchor_event": deadline_anchor_event,
                            "deadline_anchor_date": deadline_anchor_date.isoformat(),
                            "constructive_receipt_date": (
                                charge.constructive_receipt_date.isoformat()
                                if charge.constructive_receipt_date else None
                            ),
                            "statutory_deadline": registration_deadline.isoformat(),
                            "filed_date": charge.form_xviii_filed_date.isoformat(),
                            "days_late": days_late,
                            "form": "Form XVIII",
                            "registrar_extension_evidence_required": True,
                        },
                        state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                        eval_state="UNKNOWN",
                    ))

            if charge.satisfied is None or charge.satisfied is True:
                unknown_reasons = []
                if charge.satisfied is None:
                    unknown_reasons.append("SATISFACTION_STATUS_UNKNOWN")
                if not charge.satisfaction_verified or not charge.satisfaction_evidence_ref:
                    unknown_reasons.append("SATISFACTION_NOT_AUTHENTICATED")
                if charge.satisfaction_date is None:
                    unknown_reasons.append("SATISFACTION_DATE_UNKNOWN")
                if (
                    charge.registrable_under_s159 is None
                    or not charge.registrability_verified
                    or not charge.registrability_evidence_ref
                ):
                    unknown_reasons.append("SECTION_159_REGISTRABILITY_UNKNOWN")
                elif charge.registrable_under_s159 is False:
                    # Section 172 does not apply to a charge outside s.159.
                    continue
                if (
                    charge.satisfaction_filed is None
                    or not charge.satisfaction_filing_status_verified
                    or not charge.satisfaction_filing_evidence_ref
                ):
                    unknown_reasons.append("RJSC_FILING_STATUS_UNVERIFIED")
                if charge.satisfaction_filed is True and charge.satisfaction_filed_date is None:
                    unknown_reasons.append("SATISFACTION_FILING_DATE_UNKNOWN")
                if charge.satisfaction_filed is False and charge.satisfaction_filed_date is not None:
                    unknown_reasons.append("SATISFACTION_FILING_STATUS_DATE_CONFLICT")
                if unknown_reasons:
                    self._add_flag(ComplianceFlag(
                        rule_id="CHG-001",
                        flag_code="CHARGE_SATISFACTION_REQUIRES_EVIDENCE_REVIEW",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "Charge satisfaction is reported, but Section 172 applicability, "
                            "satisfaction date, or RJSC filing status is not independently "
                            "verified. This is a review prompt, not a finding of default."
                        ),
                        statutory_basis="Section 172(1), read with Section 159, Companies Act 1994 (Bangladesh)",
                        detail={"charge_id": charge.charge_id, "unknown_reasons": unknown_reasons},
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                    ))
                elif (
                    charge.satisfaction_filed is True
                    and charge.satisfaction_date is not None
                    and charge.satisfaction_filed_date is not None
                ):
                    satisfaction_deadline = deadline_due_date_for_rule(
                        "CHG-001", charge.satisfaction_date
                    )
                    satisfaction_status = evaluate_deadline(
                        "CHG-001",
                        charge.satisfaction_date,
                        (
                            charge.satisfaction_filed_date
                            if charge.satisfaction_filing_status_verified
                            and charge.satisfaction_filing_evidence_ref
                            else None
                        ),
                        evaluation_timestamp=self.today,
                    )
                    if (
                        satisfaction_deadline is not None
                        and satisfaction_status == DeadlineStatus.VIOLATION
                    ):
                        days_late = (charge.satisfaction_filed_date - satisfaction_deadline).days
                        self._add_flag(ComplianceFlag(
                            rule_id="CHG-001",
                            flag_code="CHARGE_SATISFACTION_FILED_LATE_REQUIRES_REVIEW",
                            severity=Severity.NOT_EVALUATED,
                            score_impact=0,
                            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                            description="Form XXVIII filing is evidenced after the source-linked Section 172(1) period. Review any Registrar extension and the legal effect of late filing; do not infer cure or voidness automatically.",
                            statutory_basis="Section 172(1), read with Section 159, Companies Act 1994 (Bangladesh)",
                            detail={
                                "charge_id": charge.charge_id,
                                "satisfaction_date": charge.satisfaction_date.isoformat(),
                                "statutory_deadline": satisfaction_deadline.isoformat(),
                                "filed_date": charge.satisfaction_filed_date.isoformat(),
                                "days_late": days_late,
                                "form": "Form XXVIII",
                                "registrar_extension_evidence_required": True,
                            },
                            state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                            eval_state="UNKNOWN",
                        ))
                elif (
                    charge.satisfaction_filed is False
                    and charge.satisfaction_date is not None
                ):
                    satisfaction_deadline = deadline_due_date_for_rule(
                        "CHG-001", charge.satisfaction_date
                    )
                    satisfaction_delay = (self.today - charge.satisfaction_date).days
                    days_overdue = (
                        (self.today - satisfaction_deadline).days
                        if satisfaction_deadline is not None else 0
                    )
                    satisfaction_status = evaluate_deadline(
                        "CHG-001",
                        charge.satisfaction_date,
                        None,
                        evaluation_timestamp=self.today,
                        filing_absence_verified=(
                            charge.satisfaction_filing_status_verified
                            and bool(charge.satisfaction_filing_evidence_ref)
                        ),
                    )
                    if (
                        satisfaction_deadline is not None
                        and satisfaction_status == DeadlineStatus.VIOLATION
                    ):
                        self._add_flag(ComplianceFlag(
                            rule_id="CHG-001",
                            flag_code="CHARGE_SATISFACTION_NOT_FILED",
                            severity=Severity.YELLOW,
                            score_impact=3,
                            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                            description=f"Verified s.159-registrable charge satisfaction was not notified to RJSC by the source-linked Section 172(1) deadline. Form XXVIII is the satisfaction filing. Overdue by {days_overdue} days.",
                            statutory_basis="Section 172(1), read with Section 159, Companies Act 1994 (Bangladesh)",
                            detail={
                                "charge_id": charge.charge_id,
                                "charge_type": charge.charge_type,
                                "satisfaction_date": charge.satisfaction_date.isoformat(),
                                "statutory_deadline": satisfaction_deadline.isoformat(),
                                "statutory_period_days": (satisfaction_deadline - charge.satisfaction_date).days,
                                "elapsed_days": satisfaction_delay,
                                "delay_days": satisfaction_delay,
                                "days_overdue": days_overdue,
                                "form": "Form XXVIII",
                                "statutory_basis": "Section 172(1), read with Section 159",
                                "satisfaction_evidence_ref": charge.satisfaction_evidence_ref,
                                "satisfaction_filing_evidence_ref": charge.satisfaction_filing_evidence_ref,
                                "registrability_evidence_ref": charge.registrability_evidence_ref,
                            },
                            state=RuleState.NON_COMPLIANT,
                            eval_state="VIOLATION",
                        ))

        if c.capital_reduction_pending and c.capital_reduction_court_order_obtained is False:
            self._add_flag(ComplianceFlag(
                rule_id="CAP-003",
                flag_code="CAPITAL_REDUCTION_REQUIRES_LEGAL_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="A capital-reduction workflow is marked pending without a verified court-confirmation and registration record. A pending workflow alone does not prove an unlawful completed reduction; review the resolution, court process, creditor notices and registration evidence under Sections 59-60.",
                statutory_basis="Sections 59-60, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
            ))

        if c.special_resolution_date and c.special_resolution_filed is False:
            verified = set(getattr(c, "verified_fact_keys", ()) or ())
            resolution_facts_verified = (
                {
                    "special_resolution_date",
                    "special_resolution_filed",
                }.issubset(verified)
                and self._facts_share_evidence_context(
                    c, "special_resolution_date", "special_resolution_filed"
                )
            )
            deadline = deadline_due_date_for_rule(
                "CAP-004", c.special_resolution_date
            )
            resolution_definition = get_deadline_definition("CAP-004")
            if deadline is None:
                self._add_flag(ComplianceFlag(
                    rule_id="CAP-004",
                    flag_code="SPECIAL_RESOLUTION_DEADLINE_UNRESOLVED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description="The source-linked special-resolution filing deadline is unavailable or not enabled; no late-filing conclusion is determined.",
                    statutory_basis="Section 88(1), Companies Act 1994 (Bangladesh)",
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                ))
            elif self.today > deadline:
                delay = (self.today - deadline).days
                if resolution_facts_verified:
                    self._add_flag(ComplianceFlag(
                        rule_id="CAP-004",
                        flag_code="SPECIAL_RESOLUTION_VERIFIED_NOT_FILED",
                        severity=Severity.YELLOW if delay < 90 else Severity.RED,
                        score_impact=8,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "A document-backed special-resolution date and RJSC filing "
                            "status verify that the resolution copy was not filed by "
                            "the source-linked Section 88(1) deadline."
                        ),
                        statutory_basis="Section 88(1), Companies Act 1994 (Bangladesh)",
                        state=RuleState.VERIFIED_ABSENT,
                        eval_state="VIOLATION",
                        detail={
                            "delay_days": delay,
                            "deadline": deadline.isoformat(),
                            "form": "Form VIII",
                            "deadline_period_value": (
                                resolution_definition.deadline_value
                                if resolution_definition and resolution_definition.deadline_value is not None
                                else resolution_definition.deadline_days if resolution_definition else None
                            ),
                            "anchor_event": resolution_definition.anchor_event if resolution_definition else None,
                            "verified_fact_keys": ["special_resolution_date", "special_resolution_filed"],
                        },
                    ))
                else:
                    self._add_flag(ComplianceFlag(
                        rule_id="CAP-004",
                        flag_code="SPECIAL_RESOLUTION_FILING_REQUIRES_VERIFICATION",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "The profile reports a special-resolution filing delay, but "
                            "the resolution date and/or RJSC filing status is not verified "
                            "and linked to the same resolution. Do not treat this as a breach."
                        ),
                        statutory_basis="Section 88(1), Companies Act 1994 (Bangladesh)",
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                        detail={"delay_days_reported": delay, "deadline": deadline.isoformat()},
                    ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 10: TAX COMPLIANCE
    # ───────────────────────────────────────────────────────────────────
    def _run_tax_rules(self, c: CompanyProfile) -> None:
        if c.tin_obtained is False:
            # A profile boolean is not authenticated evidence of TIN absence or
            # proof that the company falls within a specific return/proof duty.
            # Keep this as a non-scoring review prompt until identity, s.166
            # filing duty, s.261 registration and s.264 proof requirements are
            # independently verified for this company and assessment period.
            self._add_flag(ComplianceFlag(
                rule_id="TAX-001",
                flag_code="TIN_STATUS_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="The company profile records no TIN. Verify the legal entity and taxpayer identity, return-filing duty under section 166, registration under section 261, and any proof-of-return requirement under section 264. A profile entry alone is not a finding of breach.",
                statutory_basis="Income Tax Act 2023, sections 166, 261 and 264; company-specific duty and evidence require verification",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"profile_tin_status": "reported_absent", "identity_verified": False, "statutory_duty_verified": False},
            ))

        if c.vat_registered is False and c.annual_turnover_bdt > _VAT_TURNOVER_TAX_ENLISTMENT_THRESHOLD_BDT:
            self._add_flag(ComplianceFlag(
                rule_id="TAX-002",
                flag_code="VAT_REGISTRATION_OR_ENLISTMENT_STATUS_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Reported turnover exceeds the BDT 30 lakh turnover-tax enlistment threshold. This is only a review prompt: determine whether the verified rolling 12-month taxable turnover exceeds BDT 30 lakh but does not exceed the BDT 50 lakh registration threshold (enlistment), or exceeds BDT 50 lakh (registration), and check mandatory-registration categories under section 4(2), taxpayer activity, effective date and current status before finding a breach.",
                statutory_basis="Value Added Tax and Supplementary Duty Act 2012, sections 2(48), 2(57), 4 and 10, as amended by Act No. 77 of 2026 and Finance Act No. 96 of 2026; exact current section and taxpayer-specific instruments require counsel verification",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"reported_annual_turnover_bdt": c.annual_turnover_bdt, "registration_threshold_bdt": _VAT_REGISTRATION_THRESHOLD_BDT, "turnover_tax_enlistment_threshold_bdt": _VAT_TURNOVER_TAX_ENLISTMENT_THRESHOLD_BDT, "rolling_12_month_turnover_verified": False, "mandatory_category_verified": False, "turnover_tax_enlistment_application_window_days": 30}
            ))

        if c.tin_obtained and c.tax_return_filed_for_current_fy is False and c.financial_year_end:
            # VERIFY against ITA 2023: company return due 15th day of 7th month after FY end (30 Jun -> 15 Jan)
            fy_end = c.financial_year_end
            # Finance Act 2026 (Act 96/2026) substituted Income Tax Act
            # s.170. For non-individuals, use the 15th day of the ninth
            # month after income-year end, but not earlier than the following
            # 15 September. Section 171 now cross-refers to s.170.
            ninth_month = fy_end.month + 9
            ninth_year = fy_end.year
            if ninth_month > 12:
                ninth_month -= 12
                ninth_year += 1
            ninth_month_date = date(ninth_year, ninth_month, 15)
            september_floor = date(fy_end.year + (1 if fy_end.month >= 9 else 0), 9, 15)
            deadline = max(ninth_month_date, september_floor)
            # Public-holiday roll-forward, taxpayer-specific extension,
            # applicable income-year classification and later notices are
            # not yet verified; keep this as a non-scoring review prompt.
            if self.today > deadline:
                delay = (self.today - deadline).days
                self._add_flag(ComplianceFlag(
                    rule_id="TAX-003",
                    flag_code="ANNUAL_TAX_RETURN_OVERDUE",
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=f"Potential company return delay of {delay} days using the provisional section 170(2) formula. Verify the applicable income year, taxpayer category, holiday roll-forward, written extension and subsequent amendments before determining default.",
                    statutory_basis="Income Tax Act 2023, Sections 170(2) and 171, as amended by Finance Act 2026 (Act No. 96 of 2026); taxpayer-specific and holiday verification required",
                    detail={"delay_days": delay, "fy_year": fy_end.year, "ninth_month_date": ninth_month_date.isoformat(), "september_15_floor": september_floor.isoformat(), "provisional_deadline": deadline.isoformat(), "holiday_adjustment_verified": False, "extension_verified": False},
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                    score_impact=0,
                    severity=Severity.NOT_EVALUATED,
                ))

        if c.tin_obtained:
            missed = []
            t = self.today
            # Income Tax Act 2023 s.155(2): four 25% instalments on
            # 15 September, 15 December, 15 March and 15 June. If a date is
            # a public holiday, payment is due on the next working day under
            # s.155(3); holiday adjustment must be confirmed before a breach.
            if t.month >= 7:
                q1_deadline = date(t.year, 9, 15)
                q2_deadline = date(t.year, 12, 15)
                q3_deadline = date(t.year + 1, 3, 15)
                q4_deadline = date(t.year + 1, 6, 15)
            else:
                q1_deadline = date(t.year - 1, 9, 15)
                q2_deadline = date(t.year - 1, 12, 15)
                q3_deadline = date(t.year, 3, 15)
                q4_deadline = date(t.year, 6, 15)
                
            if t > q1_deadline and c.advance_tax_q1_paid is False:
                missed.append("Q1")
            if t > q2_deadline and c.advance_tax_q2_paid is False:
                missed.append("Q2")
            if t > q3_deadline and c.advance_tax_q3_paid is False:
                missed.append("Q3")
            if t > q4_deadline and c.advance_tax_q4_paid is False:
                missed.append("Q4")
            
            if missed:
                self._add_flag(ComplianceFlag(
                    rule_id="TAX-004",
                    flag_code="ADVANCE_TAX_MISSED",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=f"Potential advance-tax instalment delay requiring review: {', '.join(missed)}. Finance Act 2026 (Act 96/2026), sections 87-88, raises the section 154(1) threshold to BDT 10 lakh and amends section 155(2) and (5). Verify section 156 new-assessee treatment (separate BDT 6 lakh threshold), A-B liability after source deductions, estimate, exclusions, holiday roll-forward and payment evidence.",
                    statutory_basis="Income Tax Act 2023, sections 154-157, as amended by Finance Act 2026 (Act 96/2026), sections 87-88; NOT_EVALUATED pending taxpayer-specific verification",
                    detail={"quarters": missed},
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                    eval_state="UNKNOWN",
                ))

        if c.vat_registered is True:
            # Registration alone does not establish the taxpayer's filing
            # cadence, special 20-day category, current s.64 period, holiday,
            # extension or actual filing evidence. This is a review prompt only.
            self._add_flag(ComplianceFlag(
                rule_id="VAT-002",
                flag_code="VAT_RETURN_OBLIGATION_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="VAT return obligation and filing status require verification. Determine the applicable version of section 64, tax period, taxpayer category, holiday rule, extension/order and return evidence. This is not a finding of default.",
                statutory_basis="Value Added Tax and Supplementary Duty Act 2012, section 64 as amended by Finance Act 2026 and VAT Amendment Ordinance 2026, with applicable VAT Rules/SROs",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"last_vat_return_filed": c.last_vat_return_filed.isoformat() if c.last_vat_return_filed else None, "tax_period_verified": False, "applicable_due_date_verified": False, "extension_status_verified": False},
            ))

        # VAT-003 is explicitly OUT_OF_SCOPE for this RJSC-only product.
        # Do not emit an annual VAT-return finding from the Companies Act engine.


        unresolved = (c.penalty_notices_received or 0) - (c.penalty_notices_resolved or 0)  # type: ignore
        if unresolved > 0:
            self._add_flag(ComplianceFlag(
                rule_id="DEF-002",
                flag_code="PENALTY_NOTICE_REQUIRES_CASE_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=f"{unresolved} penalty/prosecution notice item(s) are unresolved. Each notice must be matched to its alleged offence, enabling section, issuing authority, response deadline, appeal/stay and current disposition; no universal Companies Act penalty provision applies.",
                statutory_basis="Case-specific enabling provision required; not a universal section",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"unresolved": unresolved}
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 11: STRUCTURAL CHANGE
    # ───────────────────────────────────────────────────────────────────
    def _run_structural_change_rules(self, c: CompanyProfile) -> None:
        """Report structural-change workflows without inferring an overdue filing.

        The legacy profile has dates and pending flags but no authoritative
        filing-receipt fields for each change type. Section 88(1) filing status
        is evaluated separately by CAP-004 when both date and RJSC status are
        verified. These aggregate workflow flags remain review-only.
        """
        verified = set(getattr(c, "verified_fact_keys", ()) or ())

        if (
            c.name_change_pending
            and c.name_change_date
            and {"name_change_pending", "name_change_date"}.issubset(verified)
        ):
            self._add_flag(ComplianceFlag(
                rule_id="STR-001",
                flag_code="NAME_CHANGE_WORKFLOW_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Name-change workflow reported. Verify the special resolution, "
                    "Registrar approval, certificate of incorporation and Section 88 "
                    "filing receipt; pending status alone does not establish default."
                ),
                statutory_basis="Sections 11 and 88(1), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "event_date": c.name_change_date.isoformat(),
                    "verified_fact_keys": ["name_change_pending", "name_change_date"],
                    "special_resolution_filing_checked_by": "CAP-004",
                },
            ))

        if (
            c.object_clause_change_pending
            and c.object_clause_change_date
            and {"object_clause_change_pending", "object_clause_change_date"}.issubset(verified)
        ):
            self._add_flag(ComplianceFlag(
                rule_id="STR-002",
                flag_code="OBJECT_CLAUSE_WORKFLOW_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Object-clause alteration reported. Verify the special resolution, "
                    "court confirmation where required, registration and filing receipts; "
                    "a workflow date alone does not establish default."
                ),
                statutory_basis="Sections 12, 15-16 and 88(1), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "event_date": c.object_clause_change_date.isoformat(),
                    "verified_fact_keys": ["object_clause_change_pending", "object_clause_change_date"],
                    "special_resolution_filing_checked_by": "CAP-004",
                },
            ))

        if (
            c.aoa_alteration_pending
            and c.aoa_alteration_date
            and {"aoa_alteration_pending", "aoa_alteration_date"}.issubset(verified)
        ):
            self._add_flag(ComplianceFlag(
                rule_id="STR-003",
                flag_code="AOA_ALTERATION_WORKFLOW_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Articles alteration reported. Verify the special resolution, "
                    "Registrar filing and any registration requirements; a workflow "
                    "date alone does not establish default."
                ),
                statutory_basis="Sections 20 and 88(1), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "event_date": c.aoa_alteration_date.isoformat(),
                    "verified_fact_keys": ["aoa_alteration_pending", "aoa_alteration_date"],
                    "special_resolution_filing_checked_by": "CAP-004",
                },
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE 12: ESCALATION
    # ───────────────────────────────────────────────────────────────────
    # MODULE 12: COMPANY WINDING-UP PROCEEDINGS (Companies Act 1994).
    # Do not conflate corporate winding-up with personal bankruptcy.
    # These booleans are reported facts only; each requires authenticated
    # court/RJSC records and route-specific counsel classification.
    def _run_insolvency_rules(self, c: CompanyProfile) -> None:
        if c.winding_up_petition_filed:
            self._add_flag(ComplianceFlag(
                rule_id="BNK-001",
                flag_code="WINDING_UP_PETITION_REQUIRES_CASE_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.CORPORATE_RESCUE,
                description=(
                    "Reported company winding-up petition. Verify the Companies Act "
                    "1994 petition, grounds, court, case number, service, current status, "
                    "withdrawal/dismissal/stay and authenticated court record. "
                    "This is not a Bankruptcy Act finding or an automatic liability conclusion."
                ),
                statutory_basis="Companies Act 1994 (Bangladesh), Part V, including sections 241–244; exact petition provision requires case review",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"petition_filed": True},
            ))

        if c.liquidator_appointed:
            self._add_flag(ComplianceFlag(
                rule_id="BNK-002",
                flag_code="LIQUIDATOR_APPOINTMENT_REQUIRES_ROUTE_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.CORPORATE_RESCUE,
                description=(
                    "Reported liquidator appointment. Verify whether the appointment "
                    "arises from a court winding-up order, voluntary winding-up or "
                    "another statutory route; obtain the appointment instrument and "
                    "confirm the appointee's authority and current status."
                ),
                statutory_basis="Companies Act 1994 (Bangladesh), Part V; section 255 applies to court-appointed Official Liquidators; route-specific provision requires review",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"liquidator_appointed": True},
            ))

        if c.court_ordered_winding_up:
            self._add_flag(ComplianceFlag(
                rule_id="BNK-003",
                flag_code="COURT_WINDING_UP_ORDER_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.CORPORATE_RESCUE,
                description=(
                    "Reported court winding-up order. Verify the authenticated order, "
                    "operative date, court jurisdiction, appeal/stay, correction, "
                    "suspension or discharge, and current liquidation status."
                ),
                statutory_basis="Companies Act 1994 (Bangladesh), Part V, including sections 241–246; exact order provision requires case review",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"court_ordered": True},
            ))

    # MODULE 13: LABOUR COMPLIANCE (Labour Act 2006)
    @staticmethod
    def _manufacturing_applicability(c: CompanyProfile) -> ApplicabilityDecision:
        """Resolve factory-license applicability without treating missing facts as false."""
        if c.is_manufacturing is True:
            return ApplicabilityDecision(
                ApplicabilityState.APPLICABLE,
                "Manufacturing activity is affirmatively established.",
            )
        if c.is_manufacturing is False:
            return ApplicabilityDecision(
                ApplicabilityState.NOT_APPLICABLE,
                "Company is affirmatively recorded as non-manufacturing.",
            )
        return ApplicabilityDecision(
            ApplicabilityState.UNKNOWN,
            "Manufacturing status has not been established.",
        )

    def _run_labour_rules(self, c: CompanyProfile) -> None:
        # LBR-003 is not gated by manufacturing status: applicability of an
        # existing labour-court order depends on the order's parties and scope.
        if c.labour_court_order_pending:
            # The profile stores only a Boolean, not the order, parties,
            # service, operative status, appeal or stay. Do not infer a breach.
            self._add_flag(ComplianceFlag(
                rule_id="LBR-003",
                flag_code="LABOUR_COURT_ORDER_STATUS_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The profile reports a pending Labour Court order. Verify the "
                    "certified order, parties and company identity, service, operative "
                    "directions, appeal/revision and any stay before determining "
                    "applicability or non-compliance."
                ),
                statutory_basis=(
                    "Bangladesh Labour Act 2006 and the specific Labour Court order; "
                    "enabling provision and operative status require case-specific verification"
                ),
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "profile_order_status": "reported_pending",
                    "order_evidence_verified": False,
                    "stay_or_appeal_checked": False,
                },
            ))

        required_evidence = [
            "ACTUAL_ESTABLISHMENT_CATEGORY_AND_WORKPLACE",
            "RULE_354_CATEGORY_MAPPING",
            "APPLICABLE_GOVERNMENT_DIRECTION_OR_NOTIFICATION",
            "CURRENT_LABOUR_RULES_AND_GAZETTE_AMENDMENTS",
            "DIFE_REGISTRATION_AND_LICENCE_SEARCH",
            "ISSUED_LICENCE_AND_PRINTED_EXPIRY_DATE",
            "CONTRACTOR_AGENCY_STATUS_IF_APPLICABLE",
        ]
        scope_verified = (
            c.labour_license_scope_verified is True
            and bool(c.labour_license_scope_evidence_ref)
            and c.labour_license_scope_verified_at is not None
            and bool(c.labour_license_scope_verified_by)
            and bool(c.labour_establishment_category)
        )
        status_verified = (
            c.labour_license_status_verified is True
            and bool(c.labour_license_status_evidence_ref)
            and c.labour_license_status_verified_at is not None
            and bool(c.labour_license_status_verified_by)
        )

        # Section 326(1)(b), as amended in 2026, is not limited to
        # manufacturing factories. Rule 354 also identifies industrial and
        # commercial establishments, banks, insurers, shops and contractor
        # establishments. Never infer non-applicability from is_manufacturing.
        if not scope_verified:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-001",
                flag_code="LABOUR_LICENSE_SCOPE_NOT_VERIFIED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Labour licensing applicability is not established. "
                    "Section 326(1)(b) is not confined to manufacturing factories; "
                    "verify the actual establishment category, Rule 354 scope and "
                    "any applicable Government direction before deciding whether "
                    "a licence is required. This is not a breach finding."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "is_manufacturing_is_not_the_licensing_test": True,
                    "establishment_category": c.labour_establishment_category,
                    "scope_evidence_ref": c.labour_license_scope_evidence_ref,
                    "required_evidence": required_evidence,
                },
            ))
            return

        if c.factory_license_required_by_direction is None:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-001",
                flag_code="LABOUR_LICENSE_REQUIREMENT_UNKNOWN",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The establishment category has been reviewed, but the "
                    "applicable s.326(1)(b)/Rule 354 licensing requirement has not "
                    "been resolved. Obtain the operative direction and legal scope "
                    "review; do not infer a default from manufacturing status."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "establishment_category": c.labour_establishment_category,
                    "scope_evidence_ref": c.labour_license_scope_evidence_ref,
                    "required_evidence": required_evidence,
                },
            ))
            return

        if c.factory_license_required_by_direction is False:
            return

        if not status_verified:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-001",
                flag_code="LABOUR_LICENSE_STATUS_NOT_VERIFIED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "A licence requirement is recorded for this establishment, "
                    "but the actual DIFE licence status has not been independently "
                    "verified. Obtain the licence or a dated registry/inspection "
                    "record before making a finding."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "establishment_category": c.labour_establishment_category,
                    "required_evidence": required_evidence,
                },
            ))
            return

        if c.factory_license_obtained is False:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-001",
                flag_code="LABOUR_LICENSE_NOT_OBTAINED_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "A reviewed licensing requirement and a verified absence of "
                    "licence are recorded. This candidate requires Bangladesh "
                    "qualified legal review of the operative direction, establishment "
                    "category, commencement date and any exception; no score or "
                    "statutory breach is asserted by this engine."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "establishment_category": c.labour_establishment_category,
                    "scope_evidence_ref": c.labour_license_scope_evidence_ref,
                    "status_evidence_ref": c.labour_license_status_evidence_ref,
                    "candidate_state": RuleState.REQUIRES_LAWYER_JUDGMENT.value,
                    "required_evidence": required_evidence,
                },
            ))
            return

        if c.factory_license_obtained is not True:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-001",
                flag_code="LABOUR_LICENSE_STATUS_UNKNOWN",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The licence is required, but the current licence status is "
                    "unknown. Verify the issued licence and its operative dates."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={"required_evidence": required_evidence},
            ))
            return

        # Use the expiry date printed on the verified licence. Do not calculate
        # an expiry from issue date: Labour Rules 2015 r.355(2) contains an older
        # 30-June validity formulation while amended Act s.326(1)(b) now states
        # five-year renewal (one year for contractor agencies). Counsel must
        # resolve transitional/precedence questions before an automatic term.
        if c.factory_license_expiry is None:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-002",
                flag_code="LABOUR_LICENSE_EXPIRY_NOT_VERIFIED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The establishment's licence is recorded as obtained, but "
                    "its printed expiry date is not available. Do not calculate "
                    "a renewal deadline from issue date until the amended Act "
                    "and Labour Rules transition are reconciled."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "status_evidence_ref": c.labour_license_status_evidence_ref,
                    "required_evidence": ["COMPLETE_LICENCE_COPY_WITH_EXPIRY_DATE"],
                },
            ))
        elif c.factory_license_expiry < self.today:
            self._add_flag(ComplianceFlag(
                rule_id="LBR-002",
                flag_code="LABOUR_LICENSE_EXPIRED_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    f"The verified licence copy records expiry on "
                    f"{c.factory_license_expiry.isoformat()}. Verify renewal, "
                    "continued operation, transitional treatment and the "
                    "applicable contractor/non-contractor term with counsel."
                ),
                statutory_basis="Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "printed_expiry_date": c.factory_license_expiry.isoformat(),
                    "status_evidence_ref": c.labour_license_status_evidence_ref,
                    "candidate_state": RuleState.REQUIRES_LAWYER_JUDGMENT.value,
                    "renewal_term_calculated_automatically": False,
                },
            ))



    def _run_companies_act_extended_rules(self, c: CompanyProfile) -> None:
        if c.agm_adjourned_without_notice:
            self._add_flag(ComplianceFlag(
                rule_id="AGM-007", flag_code="AGM_ADJOURNMENT_NOTICE_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED, score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="An adjourned-AGM notice issue is reported. The applicable Articles, meeting resolution, adjournment terms, notice method and exact statutory consequence must be reviewed before classifying a breach.",
                statutory_basis="Companies Act 1994, Section 85 and the company Articles; exact adjournment provision requires counsel verification",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                detail={"legal_review_required": True, "source_evidence_required": True}))
        covered_s130_transaction = (
            c.s130_1_covered_transaction_verified is True
            and bool(c.s130_1_covered_transaction_evidence_ref)
        verified_keys = set(getattr(c, "verified_fact_keys", ()) or ())
        covered_transaction_key = "s130_1_covered_transaction"
        covered_transaction_context = (
            (getattr(c, "verified_fact_context", {}) or {}).get(covered_transaction_key) or {}
        )
        covered_s130_transaction = (
            covered_transaction_key in verified_keys
            and self._fact_has_evidence_context(c, covered_transaction_key)
        )
        covered_transaction_evidence_ref = (
            covered_transaction_context.get("document_id")
            or covered_transaction_context.get("source_reference")
        )
        if covered_s130_transaction and c.register_of_directors_interests is False:
            self._add_flag(ComplianceFlag(
                rule_id="DIR-005", flag_code="DIRECTOR_INTEREST_REGISTER_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED, score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="A verified Section 130(1) covered contract/arrangement is reported. Review the director-interest disclosure and applicable separate register evidence; no breach is inferred from the profile alone.",
                statutory_basis="Sections 130(1), 130(3) and 130(4), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                detail={"covered_transaction_evidence_ref": c.s130_1_covered_transaction_evidence_ref}))
                description="A covered Section 130(1) contract/arrangement is verified. Review the director-interest disclosure and any applicable separate register evidence; no breach is inferred from the profile alone.",
                statutory_basis="Companies Act 1994, Section 130 (director-interest disclosure); generic register duty/title requires legal reconciliation",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                detail={"covered_transaction_evidence_ref": covered_transaction_evidence_ref}))
        if covered_s130_transaction and c.register_of_contracts is False:
            self._add_flag(ComplianceFlag(
                rule_id="DIR-006", flag_code="REGISTER_OF_CONTRACTS_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED, score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="A verified Section 130(1) covered contract/arrangement is reported. Review the separate Section 130(3) register and inspection evidence; no breach is inferred from the profile alone.",
                statutory_basis="Sections 130(1) and 130(3), Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                detail={"covered_transaction_evidence_ref": c.s130_1_covered_transaction_evidence_ref}))
                description="A covered Section 130(1) contract/arrangement is verified. Review the separate register and inspection evidence; no breach is inferred from the profile alone.",
                statutory_basis="Companies Act 1994 and applicable Articles; exact register obligation requires counsel verification",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                detail={"covered_transaction_evidence_ref": covered_transaction_evidence_ref}))
        if c.voluntary_winding_up:
            self._add_flag(ComplianceFlag(
                rule_id="ESC-004", flag_code="VOLUNTARY_WINDING_UP_REQUIRES_STATUS_VERIFICATION",
                severity=Severity.NOT_EVALUATED, score_impact=0,
                revenue_tier=RevenueTier.CORPORATE_RESCUE,
                description=(
                    "Reported voluntary winding-up resolution. Verify the statutory "
                    "ground, special/extraordinary resolution, solvency declaration "
                    "where applicable, liquidator appointment, creditor process and "
                    "current status under Part V. No automatic BLACK classification."
                ),
                statutory_basis="Section 286 and following provisions, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN"))
        if c.investigation_order:
            self._add_flag(ComplianceFlag(
                rule_id="ESC-005", flag_code="INVESTIGATION_APPOINTMENT_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED, score_impact=0,
                revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                description=(
                    "Reported company investigation. Verify the Government inspector "
                    "appointment under section 195 or 197, the scope of any section 199 "
                    "related-entity investigation, authenticated order, parties, status "
                    "and any resulting proceedings. A report or inquiry is not itself a finding of liability."
                ),
                statutory_basis="Sections 195 and 197; section 199 where related entities are included, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN"))

        # DIR-008: Section 104 contains role-specific exclusions. A bare
        # profile boolean does not establish the office category or absence of
        # general-meeting consent, so this remains a review prompt.
        if c.director_office_of_profit:
            self._add_flag(ComplianceFlag(
                rule_id="DIR-008", flag_code="DIRECTOR_OFFICE_OF_PROFIT_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED, score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Verify the exact office held, whether it falls within a statutory exception, the relevant company relationship and whether general-meeting consent was obtained. A profile boolean alone cannot establish a Section 104 breach.",
                statutory_basis="Section 104, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN"))
        # DIR-010: Section 110 limits appointment for more than five years
        # at a time; an old start date alone does not establish the current
        # appointment term or absence of a valid subsequent appointment.
        if c.managing_director_appointment_date:
            md_years = (self.today - c.managing_director_appointment_date).days // 365
            if md_years > 5:
                self._add_flag(ComplianceFlag(
                    rule_id="DIR-010", flag_code="MD_TERM_REQUIRES_REVIEW",
                    severity=Severity.NOT_EVALUATED, score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=f"Managing director appointment record is {md_years} years old. Verify the current appointment instrument, term, reappointment, approval and continuity before assessing Section 110.",
                    statutory_basis="Section 110, Companies Act 1994 (Bangladesh)",
                    state=RuleState.REQUIRES_LAWYER_JUDGMENT, eval_state="UNKNOWN",
                    detail={"years_since_recorded_appointment": md_years}))

    # MODULE 15: BSEC CG CODE 2023
    def _run_bsec_rules(self, c: CompanyProfile) -> None:
        verified = set(getattr(c, "verified_fact_keys", ()) or ())
        if "company_type" not in verified:
            return
        company_type = str(getattr(c.company_type, "value", c.company_type)).upper()
        # The Corporate Governance Code is not a default private-company
        # obligation. A contradictory positive listing flag on a private or
        # otherwise unsupported legal form is not silently ignored: preserve
        # it as an applicability conflict requiring source verification.
        if company_type != "PUBLIC_LIMITED":
            if c.bsec_listed is True:
                for rule_id in ("BSEC-001", "BSEC-002", "BSEC-003", "BSEC-004"):
                    self._add_flag(ComplianceFlag(
                        rule_id=rule_id,
                        flag_code="BSEC_LISTING_FLAG_CONFLICTS_WITH_COMPANY_TYPE",
                        severity=Severity.NOT_EVALUATED,
                        score_impact=0,
                        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                        description=(
                            "The profile reports BSEC-listed status for a company "
                            "whose verified legal form is not PUBLIC_LIMITED. "
                            "Resolve issuer identity, legal form and listing evidence "
                            "before applying the Code."
                        ),
                        statutory_basis=(
                            "BSEC Corporate Governance Code 2018, Conditions 1, 2 and 5; "
                            "issuer scope requires verification"
                        ),
                        state=RuleState.UNKNOWN,
                        eval_state="UNKNOWN",
                        detail={
                            "applicability_state": "CONFLICT",
                            "company_type": company_type,
                            "bsec_listed": True,
                        },
                    ))
            return

        candidates = (
            ("BSEC-001", "QUARTERLY_REPORT_STATUS_REQUIRES_SOURCE_VERIFICATION",
             c.bsec_quarterly_report_filed,
             "Quarterly-report status requires the exact applicable BSEC financial-reporting instrument, issuer class, reporting period and due date; it is not Condition 8 of the Corporate Governance Code."),
            ("BSEC-002", "CG_CERTIFICATE_STATUS_REQUIRES_VERIFICATION",
             c.cg_certificate_obtained,
             "Corporate-governance compliance certification is associated with Condition 9; verify listed-issuer scope, certifier eligibility, reporting year and filing evidence."),
            ("BSEC-003", "BOARD_COMPOSITION_STATUS_REQUIRES_VERIFICATION",
             c.board_independent_director,
             "Board composition is governed by Condition 1 as amended; verify board size, independent-director ratio, female independent-director requirement, eligibility and effective date."),
            ("BSEC-004", "AUDIT_COMMITTEE_STATUS_REQUIRES_VERIFICATION",
             c.audit_committee_established,
             "Audit Committee is addressed by Condition 5; verify committee composition, terms, meetings, independence and issuer applicability."),
        )

        if c.bsec_listed is None:
            for rule_id, _flag_code, _status, description in candidates:
                self._add_flag(ComplianceFlag(
                    rule_id=rule_id,
                    flag_code="BSEC_LISTED_ISSUER_APPLICABILITY_UNKNOWN",
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=(
                        "Public-company status alone does not establish that the issuer "
                        "is listed. Verify the issuer's current BSEC/DSE/CSE listing "
                        f"status before evaluating this condition. {description}"
                    ),
                    statutory_basis=(
                        "BSEC Corporate Governance Code 2018 and applicable "
                        "amendments/notifications; issuer scope requires verification"
                    ),
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                    detail={"applicability_state": "UNKNOWN", "bsec_listed": None},
                ))
            return

        if c.bsec_listed is False:
            return

        for rule_id, flag_code, supplied_status, description in candidates:
            if supplied_status is not True:
                basis = (
                    "Applicable BSEC financial-reporting instrument; exact notification, issuer class, reporting period and due date require verification"
                    if rule_id == "BSEC-001"
                    else "BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification"
                )
                self._add_flag(ComplianceFlag(
                    rule_id=rule_id,
                    flag_code=flag_code,
                    severity=Severity.NOT_EVALUATED,
                    score_impact=0,
                    revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                    description=description,
                    statutory_basis=basis,
                    state=RuleState.UNKNOWN,
                    eval_state="UNKNOWN",
                    detail={
                        "applicability_state": "APPLICABLE_PENDING_SOURCE_VERIFICATION",
                        "reported_status": supplied_status,
                    },
                ))

    # MODULE 16: FOREIGN EXCHANGE
    def _run_fx_rules(self, c: CompanyProfile) -> None:
        # A profile boolean does not identify the transaction, applicable
        # Bangladesh Bank permission/circular, statutory subsection, actor,
        # date, exemption or documentary evidence. Never convert it directly
        # into a confirmed foreign-exchange violation or score deduction.
        if c.foreign_exchange_violation is True:
            self._add_flag(ComplianceFlag(
                rule_id="FX-001",
                flag_code="FOREIGN_EXCHANGE_TRANSACTION_REQUIRES_LEGAL_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The company profile reports a possible foreign-exchange issue. "
                    "Identify the exact transaction, parties, currency, date, authorised "
                    "dealer bank, applicable Bangladesh Bank circular/permission, "
                    "statutory subsection, exemption and source documents before making "
                    "any finding. A profile boolean is not proof of a violation."
                ),
                statutory_basis=(
                    "Foreign Exchange Regulation Act 1947 (Bangladesh) and the "
                    "transaction-specific Bangladesh Bank instruments; exact provision "
                    "and operative circular require verification"
                ),
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={
                    "candidate_state": RuleState.REQUIRES_LAWYER_JUDGMENT.value,
                    "reported_foreign_exchange_issue": True,
                    "verification_status": "UNVERIFIED_PROFILE_ASSERTION",
                    "required_evidence": [
                        "UNDERLYING_TRANSACTION_DOCUMENTS",
                        "AUTHORISED_DEALER_BANK_RECORDS",
                        "APPLICABLE_BANGLADESH_BANK_PERMISSION_OR_CIRCULAR",
                        "PARTY_AND_RESIDENCY_CLASSIFICATION",
                        "EXEMPTION_OR_APPROVAL_RECORDS",
                    ],
                },
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE: BOARD MEETINGS (Section 95, 96, 89)
    # ───────────────────────────────────────────────────────────────────
    def _run_board_meeting_rules(self, c: CompanyProfile) -> None:
        # Section 96 ordinarily requires one Board meeting every three months
        # and at least four in each year. One-person companies have a distinct
        # half-yearly cadence under section 392চ (2020 Second Amendment).
        # This profile currently lacks a complete, verified meeting-history
        # ledger, so it cannot prove either compliance or breach. Keep the rule
        # visible as NOT_EVALUATED rather than infer a violation from a single
        # date or from an unverified profile boolean.
        verified_keys = set(getattr(c, "verified_fact_keys", ()) or ())
        type_context = (getattr(c, "verified_fact_context", {}) or {}).get("company_type") or {}
        company_type_verified = (
            "company_type" in verified_keys
            and bool(type_context.get("document_id") or type_context.get("source_reference"))
        )
        opc_context = (getattr(c, "verified_fact_context", {}) or {}).get("one_person_company") or {}
        opc_status_verified = (
            c.one_person_company is True
            and "one_person_company" in verified_keys
            and bool(opc_context.get("document_id") or opc_context.get("source_reference"))
        )
        if company_type_verified and opc_status_verified:
            # Section 392চ supplies a distinct OPC cadence; do not emit the
            # ordinary section 96 prompt for a verified OPC. The base company
            # classification remains PRIVATE_LIMITED and is not rewritten.
            return
        days_since = (
            (self.today - c.last_board_meeting_date).days
            if c.last_board_meeting_date is not None
            else None
        )
        self._add_flag(ComplianceFlag(
            rule_id="BOD-001",
            flag_code="BOARD_MEETING_HISTORY_REQUIRES_VERIFICATION",
            severity=Severity.NOT_EVALUATED,
            score_impact=0,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
            description=(
                "Section 96 ordinarily requires at least one Board meeting every "
                "three months and at least four meetings per year. One-person companies "
                "have a separate half-yearly cadence under section 392চ. Company type "
                "and complete verified meeting history are unavailable; no breach or "
                "compliance conclusion can be made."
            ),
            statutory_basis="Section 96, Companies Act 1994 (Bangladesh)",
            state=RuleState.REQUIRES_LAWYER_JUDGMENT,
            eval_state="UNKNOWN",
            detail={
                "last_board_meeting_date": c.last_board_meeting_date.isoformat()
                if c.last_board_meeting_date else None,
                "days_since_last_meeting": days_since,
                "complete_verified_history_required": True,
                "OPC_section_392_ch_applicability_must_be_checked": True,
            },
        ))

        # Section 95 requires written notice to every director then in Bangladesh.
        # The current boolean has no service/evidence binding, so retain a review
        # prompt rather than issue a confirmed breach.
        if c.last_board_meeting_date and c.board_meeting_notice_given is False:
            self._add_flag(ComplianceFlag(
                rule_id="BOD-002",
                flag_code="BOARD_NOTICE_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="The profile reports that Board notice was not given. Verify the meeting notice, service to each director then in Bangladesh, address, dispatch/receipt evidence and any applicable Articles before classifying a breach.",
                statutory_basis="Section 95, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
            ))

        # Section 89 requires minutes, but absence of an uploaded record is not
        # proof that minutes were never prepared. Require documentary review.
        if c.last_board_meeting_date and c.board_minutes_prepared is False:
            self._add_flag(ComplianceFlag(
                rule_id="BOD-003",
                flag_code="BOARD_MINUTES_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="The profile reports that Board minutes were not prepared. Verify the minute book, subsequent approval/signature, custody and inspection records; missing upload alone does not establish non-creation.",
                statutory_basis="Section 89, Companies Act 1994 (Bangladesh)",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
            ))

    # ───────────────────────────────────────────────────────────────────
    # MODULE: ACCOUNTS & AUDIT FILING (Section 181, 183, 190)
    # ───────────────────────────────────────────────────────────────────
    def _run_accounts_rules(self, c: CompanyProfile) -> None:
        """Emit review-only findings until each accounting fact has authenticated provenance.

        The current CompanyProfile exposes plain booleans for presentation,
        filing and books status, but no reviewer, evidence reference or
        verification timestamp for those facts. A false profile value is
        therefore an assertion/data point, not proof of a statutory default.
        Keep each rule visible without converting an unverified assertion into
        a red finding or score deduction.
        """
        if c.agm_held_this_cycle is True and c.financial_statements_presented is False:
            self._add_flag(ComplianceFlag(
                rule_id="ACC-001",
                flag_code="FINANCIAL_STATEMENTS_PRESENTATION_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The company profile reports that financial statements were not "
                    "presented at the AGM. The current profile has no authenticated "
                    "AGM-minute or accounts-presentation verification fields. Check "
                    "the signed AGM minutes, audited statements and any corrected or "
                    "adjourned meeting record before determining a Section 183 default."
                ),
                statutory_basis="Section 183, Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "reported_agm_held": True,
                    "reported_financial_statements_presented": False,
                    "verification_status": "UNVERIFIED_PROFILE_ASSERTION",
                    "required_evidence": [
                        "AUTHENTICATED_AGM_MINUTES",
                        "AUDITED_FINANCIAL_STATEMENTS",
                        "MEETING_ADJOURNMENT_OR_CORRECTION_RECORD_IF_ANY",
                    ],
                },
            ))

        # Section 190(1) has two alternative anchors: the actual AGM date,
        # or (if no AGM was held) the latest date on which the AGM ought to
        # have been held. A missing RJSC filing receipt still prevents a breach
        # finding, but expose the verified deadline candidate for review.
        section190_agm_anchor = None
        section190_anchor_basis = "UNKNOWN"
        if self._agm_history_is_verified(c):
            if c.agm_count and c.last_agm_date is not None:
                section190_agm_anchor = c.last_agm_date
                section190_anchor_basis = "ACTUAL_AGM_DATE"
            elif c.agm_count == 0 and c.incorporation_date is not None:
                section190_agm_anchor = deadline_due_date_for_rule(
                    "AGM-001", c.incorporation_date,
                    event_type=CalendarEventType.FIRST_AGM,
                )
                section190_anchor_basis = "LATEST_DATE_FIRST_AGM_OUGHT_TO_HAVE_BEEN_HELD"
            elif c.agm_count and c.agm_held_this_cycle is False:
                section190_agm_anchor = self._subsequent_agm_deadline(c)
                section190_anchor_basis = "LATEST_DATE_SUBSEQUENT_AGM_OUGHT_TO_HAVE_BEEN_HELD"
        section190_filing_deadline = (
            section190_agm_anchor + timedelta(days=30)
            if section190_agm_anchor is not None else None
        )
        if c.financial_statements_filed is False:
            self._add_flag(ComplianceFlag(
                rule_id="ACC-002",
                flag_code="FINANCIAL_STATEMENTS_FILING_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The company profile reports that financial statements were not "
                    "filed. Section 190(1) runs 30 days from AGM presentation, or, "
                    "where no AGM is held, from the latest date by which the AGM "
                    "should have been held. Section 190(2) also requires the relevant "
                    "statement where the balance sheet is not approved or the AGM "
                    "is not held. No authenticated RJSC filing search, receipt or "
                    "statutory due-date evidence is bound to this profile field; "
                    "therefore this remains an evidence-review prompt, not a breach."
                    "filed. No authenticated RJSC filing search, filing receipt or "
                    "registry-unavailability record is bound to this field. Verify "
                    "the Section 190(1) filing obligation, the applicable AGM date "
                    "or (if no AGM was held) the latest date on which the AGM ought "
                    "to have been held, the filing receipt and any correction or "
                    "extension before determining a default. Three copies are required; "
                    "a private company's balance sheet and profit-and-loss account "
                    "are filed separately. Section 190(1A) is PIE-only."
                ),
                statutory_basis="Section 190(1), Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "reported_financial_statements_filed": False,
                    "agm_history_verified": self._agm_history_is_verified(c),
                    "section190_anchor_date": (
                        section190_agm_anchor.isoformat()
                        if section190_agm_anchor else None
                    ),
                    "section190_anchor_basis": section190_anchor_basis,
                    "section190_filing_deadline_candidate": (
                        section190_filing_deadline.isoformat()
                        if section190_filing_deadline else None
                    ),
                    "copies_required": 3,
                    "private_company_balance_sheet_and_profit_loss_filed_separately": True,
                    "section190_1A_applied_to_ordinary_private_company": False,
                    "verification_status": "UNVERIFIED_PROFILE_ASSERTION",
                    "required_evidence": [
                        "AUTHENTICATED_RJSC_FILING_SEARCH_OR_RESPONSE",
                        "FILING_RECEIPT_OR_ACKNOWLEDGEMENT",
                        "AGM_PRESENTATION_DATE_OR_LATEST_LAWFUL_AGM_DUE_DATE_IF_NO_AGM",
                        "SECTION_190_2_NON_APPROVAL_OR_NO_AGM_STATEMENT_IF_APPLICABLE",
                        "EXTENSION_OR_COURT_ORDER_IF_ANY",
                    ],
                },
            ))

        if c.books_of_account_kept is False:
            self._add_flag(ComplianceFlag(
                rule_id="ACC-003",
                flag_code="BOOKS_OF_ACCOUNT_STATUS_REQUIRES_VERIFICATION",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "The company profile reports that proper books of account are "
                    "not kept. The current profile does not bind a reviewer-verified "
                    "inspection, record inventory, accounting period or branch-office "
                    "records. Inspect the books, vouchers, branch summaries, location "
                    "notice and retention period before determining a Section 181 default."
                ),
                statutory_basis="Section 181, Companies Act 1994 (Bangladesh)",
                state=RuleState.UNKNOWN,
                eval_state="UNKNOWN",
                detail={
                    "reported_books_of_account_kept": False,
                    "verification_status": "UNVERIFIED_PROFILE_ASSERTION",
                    "required_evidence": [
                        "INSPECTION_RECORD_AND_SCOPE",
                        "BOOKS_AND_VOUCHER_INVENTORY",
                        "REGISTERED_OFFICE_OR_APPROVED_ALTERNATE_LOCATION_NOTICE",
                        "BRANCH_ACCOUNT_SUMMARIES_IF_APPLICABLE",
                        "TWELVE_YEAR_RETENTION_REVIEW",
                    ],
                },
            ))

    # ───────────────────────────────────────────────────────────────────
    # SCORING ENGINE
    # ───────────────────────────────────────────────────────────────────
    def _run_escalation_rules(self, c: CompanyProfile) -> None:
        agm_years = self._calculate_agm_default_years(c)
        ar_years = c.unfiled_returns_count or 0  # defensive: None → 0

        # ═════════════════════════════════════════════════════════════════
        # P0 LEGAL FIX: DEF-001 — Director Disqualified (Section 94)
        # ═════════════════════════════════════════════════════════════════
        # Section 94 of the Companies Act 1994 (Bangladesh) lists these
        # disqualification grounds:
        #   (a) Declared of unsound mind by competent court (while in force)
        #   (b) Undischarged insolvent
        #   (c) Applied to be adjudicated insolvent & application pending
        #   (d) Unpaid call on shares 6+ months after deadline
        #   (e) Minor (under 18)
        # Section 94(2): AoA may prescribe additional grounds.
        #
        # CRITICAL: Section 94 does NOT specify a "5-year" disqualification
        # period. The previous description claiming "Cannot act as director
        # for 5 years" was legally unsupported and has been removed.
        #
        # Evidence gating: Section 94 findings require structured grounds,
        # director identity, authoritative evidence, effective date and current
        # status. DEF-001 remains in the product scoring catalogue, but an
        # individual finding remains NOT_EVALUATED until its required facts and
        # evidence are present. The unpaid-call threshold is DISPUTED across
        # official Bengali and English/case materials.
        # ═════════════════════════════════════════════════════════════════

        VALID_GROUNDS = {
            "UNSOUND_MIND", "UNDISCHARGED_INSOLVENT", "PENDING_INSOLVENCY",
            "UNPAID_CALL", "MINOR", "AOA_PRESCRIBED",
        }

        # Check for verified, structured disqualification grounds
        verified_grounds = []
        unverified_allegations: list[dict[str, Any] | str] = []
        disputed_grounds = []

        if c.disqualification_grounds:
            for g in c.disqualification_grounds:
                ground_type = g.get("ground_type", "")
                evidence_ref = g.get("evidence_ref")
                authority = g.get("authority")
                director_name = g.get("director_name")
                effective_date = g.get("effective_date")
                continuing = g.get("continuing_status")
                base_evidence_complete = (
                    isinstance(director_name, str) and director_name.strip()
                    and isinstance(evidence_ref, str) and evidence_ref.strip()
                    and isinstance(authority, str) and authority.strip()
                    and bool(effective_date)
                    and continuing is True
                )
                if ground_type == "UNPAID_CALL" and base_evidence_complete:
                    # BDLaws Bengali text states 180 days; English materials and
                    # some case materials describe six months. Keep this disputed
                    # until a Bangladesh company-law reviewer resolves the text.
                    disputed_grounds.append(g)
                elif (
                    ground_type in VALID_GROUNDS
                    and base_evidence_complete
                    and (
                        ground_type != "AOA_PRESCRIBED"
                        or bool(g.get("aoa_provision_ref"))
                    )
                ):
                    verified_grounds.append(g)
                else:
                    unverified_allegations.append(g)

        # Legacy path: disqualification_details (free-text) without structured grounds
        # → treat as unverified allegations, NOT as BLACK override
        if not c.disqualification_grounds and c.disqualification_details:
            unverified_allegations.extend(c.disqualification_details)

        if disputed_grounds:
            self._add_flag(ComplianceFlag(
                rule_id="DEF-001",
                flag_code="DIRECTOR_DISQUALIFICATION_GROUND_DISPUTED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Unpaid-call disqualification evidence is recorded, but statutory materials differ on the threshold (180 days versus six months). Legal review is required before classifying this as a confirmed disqualification.",
                statutory_basis="Section 94(1)(d), Companies Act 1994 (Bangladesh)",
                state=RuleState.DISPUTED,
                eval_state="UNKNOWN",
                detail={"disputed_grounds": disputed_grounds, "legal_review_required": True},
            ))

        if verified_grounds:
            disq_count = len(verified_grounds)
            # Disqualification is a statutory finding; automatic BLACK is an
            # NLC risk-policy choice, not a consequence prescribed by Section 94.
            impact = 10
            ground_summary = "; ".join(
                f"{g.get('director_name', 'Director')}: {g.get('ground_type', 'unknown')}"
                for g in verified_grounds
            )
            self._add_flag(ComplianceFlag(
                rule_id="DEF-001",
                flag_code="DIRECTOR_DISQUALIFIED",
                severity=Severity.RED,
                score_impact=impact,
                revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
                description=(
                    f"{disq_count} director(s) disqualified under Section 94 "
                    f"({ground_summary}). Verified evidence on file. "
                    f"Director(s) cannot act until disqualification ceases per S94."
                ),
                statutory_basis="Section 94, Companies Act 1994 (Bangladesh)",
                detail={
                    "disqualifications": verified_grounds,
                    "count": disq_count,
                    "evidence_verified": True,
                },
                is_black_override=False,
            ))
        elif unverified_allegations:
            # P0 EVIDENCE SEMANTICS: Unverified disqualification allegations
            # must NOT trigger BLACK override. Emit as NOT_EVALUATED to
            # signal that legal verification is required before any
            # compliance determination can be made.
            self._add_flag(ComplianceFlag(
                rule_id="DEF-001",
                flag_code="DIRECTOR_DISQUALIFICATION_UNVERIFIED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description=(
                    "Disqualification allegation(s) received for director(s) "
                    "but evidence NOT verified. Section 94 requires a "
                    "competent court declaration, insolvency certificate, "
                    "or other authoritative determination. Cannot determine "
                    "compliance status until evidence is reviewed."
                ),
                statutory_basis="Section 94, Companies Act 1994 (Bangladesh)",
                detail={
                    "allegations": unverified_allegations,
                    "evidence_verified": False,
                    "action_required": "Obtain court order or authoritative evidence per S94 ground",
                },
                state=RuleState.UNKNOWN,
            ))

        if agm_years >= 2 and ar_years >= 2:  # type: ignore
            self._add_flag(ComplianceFlag(
                rule_id="ESC-001",
                flag_code="STRIKE_OFF_STATUS_REQUIRES_REVIEW",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="A multi-year AGM/annual-return backlog is an internal escalation indicator only. It does not establish that RJSC has commenced strike-off. Verify the Section 346 grounds, Registrar notice, service, procedural stage, appeal, restoration and current company status.",
                statutory_basis="Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required",
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                detail={"agm_years": agm_years, "ar_years": ar_years, "official_notice_required": True}
            ))

        if (
            agm_years >= 3
            or ar_years >= 3
            or c.rjsc_strike_off_notice_date is not None
            or c.on_rjsc_strike_off_list
        ):
            # Suppress ESC-001 if ESC-002 is firing
            self._flags = [f for f in self._flags if f.rule_id != "ESC-001"]
            self._add_flag(ComplianceFlag(
                rule_id="ESC-002",
                flag_code="STRIKE_OFF_RISK_REVIEW_REQUIRED",
                severity=Severity.NOT_EVALUATED,
                score_impact=0,
                revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
                description="Three or more years of apparent filing default or an RJSC strike-off-list indicator requires case-specific lawyer review. This is not a finding that strike-off is imminent or that dissolution has occurred.",
                statutory_basis="Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required",
                detail={"agm_years": agm_years, "ar_years": ar_years, "notice_date": c.rjsc_strike_off_notice_date, "on_list": c.on_rjsc_strike_off_list},
                state=RuleState.REQUIRES_LAWYER_JUDGMENT,
                eval_state="UNKNOWN",
                is_black_override=False,
                escalation_pending=True,
            ))

        pre_score = self._calculate_raw_score(self._flags)
        has_black_override = any(
            f.rule_id in PRODUCT_SCORING_RULE_IDS
            and f.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
            and f.is_black_override
            and f.severity == Severity.BLACK
            and f.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT)
            and f.eval_state == "VIOLATION"
            for f in self._flags if not f.resolved and f.conditional_applies
        )

        if legal_score_is_released(company) and (pre_score <= 29 or has_black_override):
            black_count = len([
                f for f in self._flags
                if f.rule_id in PRODUCT_SCORING_RULE_IDS
                and f.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
                and f.is_black_override
                and f.severity == Severity.BLACK
                and f.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT)
                and f.eval_state == "VIOLATION"
                and not f.resolved and f.conditional_applies
                and f.rule_id not in self._ESC_RULE_IDS
            ])
            esc003_impact = 10 if black_count <= 2 else (25 if black_count == 3 else 35)
            self._add_flag(ComplianceFlag(
                rule_id="ESC-003",
                flag_code="RESCUE_REQUIRED_MANDATORY",
                severity=Severity.BLACK,
                score_impact=esc003_impact,
                revenue_tier=RevenueTier.CORPORATE_RESCUE,
                description="NLC risk policy: rescue workflow recommended. Systemic failure detected.",
                statutory_basis="NLC internal risk policy; not a statutory risk band under the Companies Act 1994.",
                detail={"black_count": black_count, "pre_score": pre_score},
                is_black_override=True,
                state=RuleState.NON_COMPLIANT
            ))

    # ───────────────────────────────────────────────────────────────────
    # SCORING ENGINE
    # ───────────────────────────────────────────────────────────────────
    def _score_to_band(self, raw: int, *, force_black: bool = False, coverage: float = 1.0) -> str:
        """Map a raw score to a risk band string.
        coverage is weighted company-profile input completeness (0.0 to 1.0),
        not statutory-rule coverage or legal verification completeness.
        Below 0.5 → NOT_EVALUATED — UNLESS force_black is set, in which case
        we have confirmed BLACK findings and the company is definitively in
        trouble, not 'unknown'. Prevents the rescue_sequence generator from
        skipping BLACK-override companies with sparse profile data."""
        if force_black:
            return "BLACK"
        if coverage < 0.5:
            return "NOT_EVALUATED"
        if raw <= 29:
            return "BLACK"
        if raw <= 49:
            return "RED"
        if raw <= 69:
            return "YELLOW"
        return "GREEN"


    def _eligible_scoring_flags(
        self, flags: List[ComplianceFlag]
    ) -> List[ComplianceFlag]:
        """Return active, confirmed findings admitted by product release and evidence rules."""
        return [
            flag for flag in flags
            if is_rjsc_rule_in_scope(flag.rule_id)
            and not flag.resolved
            and flag.conditional_applies
            and flag.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT)
            and flag.eval_state == "VIOLATION"
            and isinstance(flag.detail, dict)
            and flag.detail.get("statutory_finding_authorized") is True
            and legal_score_is_released(company)
            and flag.rule_id in SCORE_DEDUCTION_RULE_IDS
            and not (
                flag.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
                and flag.is_black_override
                and flag.severity == Severity.BLACK
            )
        ]

    @staticmethod
    def _category_deductions(
        scored: List[ComplianceFlag],
    ) -> Dict[str, int]:
        """Apply one authoritative prefix map and per-category cap."""
        return category_deductions_from_flags(
            (
                flag.rule_id,
                flag.score_impact,
                (
                    flag.detail.get("scoring_event_key")
                    if isinstance(flag.detail, dict) else None
                ),
            )
            for flag in scored
        )

    @staticmethod
    def _score_from_deductions(deductions: Dict[str, int]) -> int:
        return score_from_category_deductions(deductions)

    def _calculate_raw_score(self, flags: List[ComplianceFlag]) -> int:
        """Calculate the pre-escalation score using the authoritative formula."""
        scored = self._eligible_scoring_flags(flags)
        return self._score_from_deductions(self._category_deductions(scored))

    def _calculate_score(self, flags: List[ComplianceFlag], company: CompanyProfile) -> ScoreBreakdown:
        flags = filter_rjsc_items(flags)
        active = [f for f in flags if not f.resolved and f.conditional_applies]

        # Every in-scope product scoring rule needs a current persisted
        # approval before even internal score deductions are calculated.
        # This gate is independent of whether a rule emitted an adverse finding.
        approval_snapshot_complete = persisted_scoring_approval_snapshot_complete(
            company
        )
        # One eligibility filter and one category-cap implementation are
        # shared with the pre-escalation score to prevent calculation drift.
        scored = (
            self._eligible_scoring_flags(flags)
            if approval_snapshot_complete
            else []
        )
        deductions = self._category_deductions(scored)
        tax_ded = deductions["TAX"]
        agm_ded = deductions["AGM"]
        aud_ded = deductions["AUD"]
        ret_ded = deductions["RET"]
        dir_ded = deductions["DIR"]
        shr_ded = deductions["SHR"]
        cap_ded = deductions["CAP"]
        off_ded = deductions["OFF"]
        reg_ded = deductions["REG"]
        bnk_ded = deductions["BNK"]
        lbr_ded = deductions["LBR"]
        bsec_ded = deductions["BSEC"]
        fx_ded = deductions["FX"]
        esc_ded = deductions["ESC"]
        raw = self._score_from_deductions(deductions)
        
        # A current persisted legal approval is required for EVERY in-scope
        # product scoring rule, not only rules that happen to produce an adverse
        # finding in this evaluation. This prevents an unapproved/expired rule
        # from being silently omitted when its facts are currently uneventful.
        release_authorized = bool(
            legal_score_is_released(company)
            and approval_snapshot_complete
            and not getattr(company, "legal_proposition_load_failed", False)
        )
        override = False
        reason = (
            None
            if release_authorized
            else "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"
            if legal_score_is_released(company)
            else "LEGAL_SCORE_RELEASE_GATE_CLOSED"
        )
        final: int | None = raw if release_authorized else None
        authorized_product_flags = [
            f for f in active
            if is_rjsc_rule_in_scope(f.rule_id)
            and f.rule_id in PRODUCT_SCORING_RULE_IDS
            and f.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT)
            and f.eval_state == "VIOLATION"
            and isinstance(f.detail, dict)
            and f.detail.get("statutory_finding_authorized") is True
        ]
        critical = [
            f for f in authorized_product_flags
            if release_authorized
            and f.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
            and f.is_black_override
            and f.severity == Severity.BLACK
            and f.eval_state == "VIOLATION"
        ]
        if critical:
            override = True
            reason = f"BLACK: {', '.join(f.rule_id for f in critical)}"
            final = 0

        coverage = _input_coverage(company)
        # A 100-point arithmetic placeholder is not a compliance certification.
        # Derive the numeric-score band from profile coverage. Confirmed adverse
        # product-allowlisted findings may still elevate the final risk band below.
        score_band = (
            Severity(self._score_to_band(final, force_black=bool(critical), coverage=coverage))
            if release_authorized and final is not None
            else Severity.NOT_EVALUATED
        )

        court_order_review_pending = any(
            f.rule_id in {"AGM-001", "AGM-002"}
            and f.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
            and bool(
                (f.detail or {})
                .get("publication_hold")
            )
            for f in active
        )

        # Band = worst of (score-based band, highest active flag severity)
        # Prevents false GREEN when a RED-severity rule fires (BLACK handled above)'t override
        if release_authorized and not critical:
            severity_rank = {Severity.GREEN: 0, Severity.YELLOW: 1, Severity.RED: 2, Severity.BLACK: 3}
            max_flag_severity = Severity.GREEN
            for f in authorized_product_flags:
                if (
                    f.eval_state == "VIOLATION"
                    and (
                        f.severity == Severity.RED
                        or (
                            f.severity == Severity.BLACK
                            and f.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
                            and f.is_black_override
                        )
                    )
                ):
                    if severity_rank[f.severity] > severity_rank.get(max_flag_severity, 0):
                        max_flag_severity = f.severity
            band_rank = severity_rank.get(score_band, 0)
            flag_rank = severity_rank.get(max_flag_severity, 0)
            band = max_flag_severity if flag_rank > band_rank else score_band
        else:
            band = score_band

        # A verified order with unresolved legal effect blocks publication of
        # the overall score. Do not turn an UNKNOWN rule into an apparent GREEN.
        if court_order_review_pending:
            final = None
            band = Severity.NOT_EVALUATED

        if court_order_review_pending:
            # A publication hold must never be presented as LOW exposure.
            exposure = ExposureBand.SEVERE
        elif band == Severity.NOT_EVALUATED:
            exposure = None
        elif band in (Severity.GREEN, Severity.YELLOW):
            exposure = ExposureBand.LOW
        elif band == Severity.RED:
            exposure = ExposureBand.HIGH
        else:
            exposure = ExposureBand.SEVERE

        flag_signatures = sorted(
            f"{f.rule_id}:{f.state!s}:{f.eval_state}:{f.severity!s}:{f.score_impact}:{f.rule_version}"
            for f in active
        )
        hash_payload = {
            "company_profile": _rjsc_score_profile_inputs(company),
            # Bind the exact verified AGM event dates used by deadline logic;
            # equal flag outcomes must not conceal different statutory anchors.
            "verified_agm_event_inputs": {
                "agm_count": company.agm_count if self._agm_history_is_verified(company) else None,
                "first_agm_date": (
                    company.first_agm_date.isoformat()
                    if self._first_agm_date_is_verified(company) and company.first_agm_date is not None
                    else None
                ),
                "last_agm_date": (
                    company.last_agm_date.isoformat()
                    if self._agm_history_is_verified(company) and company.last_agm_date
                    else None
                ),
            },
            "evaluation_date": self.today.isoformat(),
            "engine_version": RULE_ENGINE_VERSION,
            "ilrmf_version": ILRMF_VERSION,
            "scoring_spec_version": SCORING_SPEC_VERSION,
            "rjsc_scope": rjsc_scope_identity(),
            "verified_rule_ids": sorted(
                rule_id for rule_id in VERIFIED_RULE_IDS
                if is_rjsc_rule_in_scope(rule_id)
            ),
            "product_scoring_rule_ids": sorted(
                rule_id for rule_id in PRODUCT_SCORING_RULE_IDS
                if is_rjsc_rule_in_scope(rule_id)
            ),
            "score_deduction_rule_ids": sorted(
                rule_id for rule_id in SCORE_DEDUCTION_RULE_IDS
                if is_rjsc_rule_in_scope(rule_id)
            ),
            "authorized_black_override_rule_ids": sorted(
                rule_id for rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
                if is_rjsc_rule_in_scope(rule_id)
            ),
            "category_caps": {
                key: {"max_deduction": cap, "prefixes": list(prefixes)}
                for key, (cap, prefixes) in sorted(CATEGORY_CAPS.items())
                if key in _rjsc_scoring_categories()
            },
            "profile_coverage_weights": dict(sorted(_COVERAGE_FIELDS.items())),
            "coverage_basis": "WEIGHTED_PROFILE_INPUT_COMPLETENESS",
            "category_deductions": {
                key: value
                for key, value in deductions.items()
                if key in _rjsc_scoring_categories()
            },
            "legal_score_release_force_off": LEGAL_SCORE_RELEASE_FORCE_OFF,
            "legal_score_released": legal_score_is_released(company),
            "flags": flag_signatures,
            "final_score": final,
        }
        hash_str = json.dumps(
            hash_payload, sort_keys=True, separators=(",", ":"),
            default=lambda value: value.value if isinstance(value, Enum) else value.isoformat() if isinstance(value, date) else str(value),
        )
        score_hash = hashlib.sha256(hash_str.encode("utf-8")).hexdigest()

        return ScoreBreakdown(
            agm_score=max(0, 20 - agm_ded) if release_authorized else None,
            audit_score=max(0, 20 - aud_ded) if release_authorized else None,
            return_score=max(0, 20 - ret_ded) if release_authorized else None,
            director_score=max(0, 10 - dir_ded) if release_authorized else None,
            shareholding_score=max(0, 10 - shr_ded) if release_authorized else None,
            capital_score=max(0, 5 - cap_ded) if release_authorized else None,
            office_score=max(0, 5 - off_ded) if release_authorized else None,
            register_score=max(0, 5 - reg_ded) if release_authorized else None,
            tax_score=max(0, 5 - tax_ded) if release_authorized else None,
            raw_total=raw if release_authorized else None,
            final_score=final,
            override_applied=override,
            override_reason=reason,
            risk_band=band,
            exposure_band=exposure,
            revenue_tier=REVENUE_TIER_MAP[band],
            active_flag_count=len(active),
            coverage=coverage,
            black_flag_count=len([f for f in authorized_product_flags if release_authorized and f.severity == Severity.BLACK and f.eval_state == "VIOLATION"]),
            red_flag_count=len([f for f in authorized_product_flags if release_authorized and f.severity == Severity.RED and f.eval_state == "VIOLATION"]),
            yellow_flag_count=len([f for f in authorized_product_flags if release_authorized and f.severity == Severity.YELLOW and f.eval_state == "VIOLATION"]),
            green_flag_count=len([f for f in authorized_product_flags if release_authorized and f.severity == Severity.GREEN and f.eval_state == "VIOLATION"]),
            bankruptcy_score=max(0, 5 - bnk_ded) if release_authorized else None,
            labour_score=max(0, 5 - lbr_ded) if release_authorized else None,
            bsec_score=max(0, 5 - bsec_ded) if release_authorized else None,
            fx_score=max(0, 5 - fx_ded) if release_authorized else None,
            escalation_score=max(0, 5 - esc_ded) if release_authorized else None,
            score_hash=score_hash,
            category_deductions=deductions,
            coverage_basis="WEIGHTED_PROFILE_INPUT_COMPLETENESS",
            scoring_spec_version=SCORING_SPEC_VERSION,
        )

    # ───────────────────────────────────────────────────────────────────
    # RESCUE & LIFECYCLE SEQUENCING
    # ───────────────────────────────────────────────────────────────────
    @staticmethod
    def _build_rescue_dispositions(
        flags: List[ComplianceFlag],
        score: ScoreBreakdown,
        rescue_sequence: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Produce one auditable disposition per in-scope RJSC finding.

        Authorization fails closed when production registry integrity cannot
        be established; that integrity failure is distinct from a paused
        release switch, which keeps confirmed-step authorization.
        """
        flags = filter_rjsc_items(flags)
        step_by_rule: Dict[str, Dict[str, Any]] = {}
        for rescue_step in rescue_sequence:
            for rule_id in rescue_step.get("related_rules", []):
                step_by_rule[rule_id] = rescue_step

        score_band = getattr(score.risk_band, "value", score.risk_band)
        # Every rule id this workflow references must be a valid production
        # registry id. Integrity is checked once and blocks authorization
        # independently of the paused release switch.
        registry_integrity_failure = rescue_registry_integrity_failure(
            set(step_by_rule) | {flag.rule_id for flag in flags}
        )
        dispositions: List[Dict[str, Any]] = []
        for flag in flags:
            state = getattr(getattr(flag, "state", None), "value", getattr(flag, "state", None))
            eval_state = getattr(flag, "eval_state", None)
            severity = getattr(getattr(flag, "severity", None), "value", getattr(flag, "severity", None))
            step = step_by_rule.get(flag.rule_id)

            detail = getattr(flag, "detail", None)
            binding_reason = (
                detail.get("rule_catalogue_binding")
                if isinstance(detail, dict) else None
            )
            if getattr(flag, "resolved", False):
                disposition, reason = "NO_ACTION", "FINDING_RESOLVED"
            elif binding_reason in {
                "CATALOGUE_ENTRY_MISSING",
                "RULE_INACTIVE",
                "STATUTORY_BASIS_MISMATCH",
            }:
                disposition, reason = "BLOCKED", "CATALOGUE_IDENTITY_CONFLICT"
            elif (
                not getattr(flag, "conditional_applies", True)
                or state == RuleState.NOT_APPLICABLE.value
            ):
                disposition, reason = "NO_ACTION", "RULE_NOT_APPLICABLE"
            elif state == RuleState.COMPLIANT.value or eval_state == "COMPLIANT":
                disposition, reason = "NO_ACTION", "FINDING_COMPLIANT"
            elif (
                state in (
                    RuleState.UNKNOWN.value,
                    RuleState.CONDITIONAL.value,
                    RuleState.CONTRADICTORY.value,
                    RuleState.DISPUTED.value,
                    RuleState.REQUIRES_LAWYER_JUDGMENT.value,
                )
                or eval_state == "UNKNOWN"
            ):
                disposition, reason = "WAITING_EVIDENCE", f"FINDING_STATE_{state}"
            elif state not in (
                RuleState.NON_COMPLIANT.value,
                RuleState.VERIFIED_ABSENT.value,
            ) or eval_state != "VIOLATION":
                disposition, reason = "WAITING_EVIDENCE", "NO_CONFIRMED_VIOLATION"
            elif flag.rule_id not in PRODUCT_SCORING_RULE_IDS:
                disposition, reason = "BLOCKED", "RULE_NOT_IN_PRODUCT_SCORING_ALLOWLIST"
            elif severity not in (Severity.RED.value, Severity.BLACK.value):
                disposition, reason = "NO_ACTION", "FINDING_SEVERITY_BELOW_RESCUE_THRESHOLD"
            elif (
                legal_score_is_released(company)
                and score_band not in (Severity.RED.value, Severity.BLACK.value)
            ):
                disposition, reason = "NO_ACTION", "RISK_BAND_BELOW_RESCUE_THRESHOLD"
            elif registry_integrity_failure:
                # Fail closed: production registry integrity is broken, so no
                # referenced rule id can be proven a valid production id.
                # This is distinct from a paused release switch, which keeps
                # confirmed-step authorization below.
                disposition, reason = "BLOCKED", "REGISTRY_INTEGRITY_FAILURE"
            elif step is not None:
                # Statutory action is authorized from a confirmed violation
                # with a generated step, independently of product score
                # publication and of counsel verification, while production
                # registry integrity holds. A released score below the rescue
                # threshold was already rejected above.
                disposition, reason = "ACTION_REQUIRED", "CONFIRMED_RESCUE_STEP"
            elif step is None and flag.rule_id != "TAX-004":
                disposition, reason = "BLOCKED", "RESCUE_STEP_NOT_GENERATED"
            elif score_band not in (Severity.RED.value, Severity.BLACK.value):
                disposition, reason = "NO_ACTION", "RISK_BAND_BELOW_RESCUE_THRESHOLD"
            elif not legal_score_is_released(company):
                disposition, reason = "BLOCKED", "LEGAL_SCORE_NOT_RELEASED"
            elif flag.rule_id == "TAX-004":
                disposition, reason = "WAITING_EVIDENCE", "MISSED_TAX_QUARTERS_NOT_ESTABLISHED"
            else:
                disposition, reason = "BLOCKED", "RESCUE_STEP_NOT_GENERATED"

            dispositions.append({
                "rule_id": flag.rule_id,
                "flag_code": getattr(flag, "flag_code", None),
                "state": state,
                "eval_state": eval_state,
                "severity": severity,
                "disposition": disposition,
                "reason": reason,
                "rescue_id": step.get("rescue_id") if step is not None else None,
            })

        return dispositions

    def _generate_rescue_sequence(self, c: CompanyProfile, flags: List[ComplianceFlag], score: ScoreBreakdown) -> List[Dict[str, Any]]:
        """R-014: Generate rescue-step candidates from confirmed, applicable findings.

        Generation proceeds while product score release is paused and does not
        require counsel verification. Whether a candidate is actionable is
        decided separately by the disposition gate, which authorizes a
        confirmed violation with a generated step as ACTION_REQUIRED
        independently of score release and counsel verification while
        production registry integrity holds; an integrity failure blocks
        action as BLOCKED/REGISTRY_INTEGRITY_FAILURE. Only
        confirmed RED/BLACK violations generate steps; UNKNOWN and
        unresolved evidence states do not.
        TAX-004 is aggregated because missed-quarter details describe one item.
        Missing quarter evidence does not itself establish a missed payment.
        """
        # A released company risk band below RED cannot start a rescue plan.
        # While release is paused, deterministic candidates are still
        # generated from confirmed violations; the disposition gate
        # authorizes them independently of the withheld score.
        score_band = getattr(score.risk_band, "value", score.risk_band)
        if legal_score_is_released(company) and score_band not in (
            Severity.RED.value, Severity.BLACK.value
        ):
            return []

        flags = filter_rjsc_items(flags)
        flags = [
            f for f in flags
            if getattr(f, "eval_state", "VIOLATION") != "UNKNOWN"
        ]
        active = [
            f for f in flags
            if not f.resolved and f.conditional_applies
        ]
        # Rescue planning is a separate evidence-review workflow; it must
        # remain deterministic while statutory score publication is paused.
        # Only confirmed RED/BLACK findings below may create proposed steps.
        # YELLOW findings remain visible in compliance reporting and do not
        # receive a rescue workflow under the current policy.
        released_risk_band = getattr(
            getattr(score, "risk_band", None), "value", getattr(score, "risk_band", None)
        )
        if legal_score_is_released(company) and released_risk_band not in (
            Severity.RED.value, Severity.BLACK.value
        ):
            return []

        actionable = [
            f for f in active
            if f.rule_id in PRODUCT_SCORING_RULE_IDS
            and f.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT)
            and f.eval_state == "VIOLATION"
            and f.severity in (Severity.RED, Severity.BLACK)
            and isinstance(f.detail, dict)
            and f.detail.get("statutory_finding_authorized") is True
        ]
        if not actionable:
            return []

        try:
            from canonical_architecture.statutory_rescue import (
                STATUTORY_RESCUE_REGISTRY,
            )
        except ImportError as e:
            import logging
            logging.getLogger(__name__).error(
                f"Failed to import STATUTORY_RESCUE_REGISTRY: {e}"
            )
            return []

        steps = []
        tax004_processed = False

        for flag in actionable:
            if flag.rule_id == "TAX-004":
                if tax004_processed:
                    continue
                tax004_processed = True

                tax_flags = [
                    f for f in actionable if f.rule_id == "TAX-004"
                ]
                missed_quarters = []
                seen_quarters = set()

                for tax_flag in tax_flags:
                    detail = tax_flag.detail or {}
                    quarters = detail.get("quarters", [])
                    if not isinstance(quarters, (list, tuple, set)):
                        continue
                    for quarter in quarters:
                        if quarter is None:
                            continue
                        quarter_label = str(quarter).strip()
                        if quarter_label and quarter_label not in seen_quarters:
                            seen_quarters.add(quarter_label)
                            missed_quarters.append(quarter_label)

                # No documented missed quarter means no TAX-004 rescue step.
                if not missed_quarters:
                    continue

                rescue = STATUTORY_RESCUE_REGISTRY.get("TAX-004")
                if not rescue:
                    raise ValueError(
                        "Missing statutory rescue mapping for actionable "
                        "finding: TAX-004"
                    )

                priority = (
                    "CRITICAL"
                    if any(f.severity == Severity.BLACK for f in tax_flags)
                    else "HIGH"
                )
                actions = rescue.get("statutory_actions", [])
                desc = "; ".join(actions) if actions else rescue.get(
                    "objective", "Remediate TAX-004"
                )
                desc = f"Missed quarters: {', '.join(missed_quarters)}. {desc}"

                steps.append({
                    "title": rescue.get("objective", "Remediate TAX-004"),
                    "description": desc,
                    "related_rules": ["TAX-004"],
                    "priority": priority,
                    "min_days": 7,
                    "max_days": 30,
                    "rescue_id": rescue.get("rescue_id", ""),
                    "authority": rescue.get("authority", ""),
                    "closure_condition": rescue.get("closure_condition", ""),
                    "statutory_basis": rescue.get("statutory_basis") or getattr(tax_flags[0], "statutory_basis", "") if tax_flags else "",
                    "complexity": rescue.get("complexity"),
                    "estimated_days_min": rescue.get("estimated_days_min"),
                    "estimated_days_max": rescue.get("estimated_days_max"),
                })
                continue

            rescue = STATUTORY_RESCUE_REGISTRY.get(flag.rule_id)
            if not rescue:
                raise ValueError(
                    "Missing statutory rescue mapping for actionable finding: "
                    f"{flag.rule_id}"
                )

            priority = (
                "CRITICAL" if flag.severity == Severity.BLACK else "HIGH"
            )
            actions = rescue.get("statutory_actions", [])
            desc = "; ".join(actions) if actions else rescue.get(
                "objective", f"Remediate {flag.rule_id}"
            )

            steps.append({
                "title": rescue.get("objective", f"Remediate: {flag.rule_id}"),
                "description": desc,
                "related_rules": [flag.rule_id],
                "priority": priority,
                "min_days": 7,
                "max_days": 30,
                "rescue_id": rescue.get("rescue_id", ""),
                "authority": rescue.get("authority", ""),
                "closure_condition": rescue.get("closure_condition", ""),
                "statutory_basis": rescue.get("statutory_basis") or getattr(flag, "statutory_basis", ""),
                "complexity": rescue.get("complexity"),
                "estimated_days_min": rescue.get("estimated_days_min"),
                "estimated_days_max": rescue.get("estimated_days_max"),
            })

        priority_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        steps.sort(key=lambda step: (
            priority_order.get(step["priority"], 9),
            step["min_days"],
        ))
        return steps

    def _determine_lifecycle_stage(self, c: CompanyProfile) -> LifecycleStage:
        if c.on_rjsc_strike_off_list or c.is_dormant:
            return LifecycleStage.DORMANT_STRIKE_OFF
        confirmed_flags = [
            f for f in self._flags
            if is_rjsc_rule_in_scope(f.rule_id)
            and f.rule_id in PRODUCT_SCORING_RULE_IDS
            and not f.resolved
            and f.conditional_applies
            and f.state in (RuleState.NON_COMPLIANT, RuleState.VERIFIED_ABSENT)
            and f.eval_state == "VIOLATION"
            and isinstance(f.detail, dict)
            and f.detail.get("statutory_finding_authorized") is True
        ]
        has_black = any(
            f.severity == Severity.BLACK
            and f.is_black_override
            and f.rule_id in AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
            for f in confirmed_flags
        )
        has_red = any(f.severity == Severity.RED for f in confirmed_flags)

        if has_black:
            return LifecycleStage.STATUTORY_DEFAULT
        if c.agm_count == 0:
            return LifecycleStage.PRE_FIRST_AGM
        if has_red:
            return LifecycleStage.IRREGULAR_STATUS
            
        return LifecycleStage.ANNUAL_COMPLIANCE_CYCLE

    # ───────────────────────────────────────────────────────────────────
    # HELPERS
    # ───────────────────────────────────────────────────────────────────
    def _fiscal_quarter(self) -> int:
        """Return current fiscal quarter (1-4) for Bangladesh FY (Jul-Jun)."""
        m = self.today.month
        if m <= 3:
            return 3  # Jan-Mar = Q3
        if m <= 6:
            return 4  # Apr-Jun = Q4
        if m <= 9:
            return 1  # Jul-Sep = Q1
        return 2              # Oct-Dec = Q2

    def _add_flag(self, flag: ComplianceFlag) -> None:
        """Bind findings to the active catalogue and attach rule-specific evidence requirements."""
        try:
            from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
            statutory_rule = STATUTORY_RULE_REGISTRY.get(flag.rule_id)
            required_evidence = list(statutory_rule.evidence_required) if statutory_rule else []
        except Exception as exc:
            # A finding without its canonical evidence contract must not be
            # published. Surface the registry failure so the caller fails closed.
            raise RuntimeError(
                f"Unable to resolve statutory evidence contract for {flag.rule_id}"
            ) from exc
        if not required_evidence:
            raise RuntimeError(
                f"Missing statutory evidence contract for {flag.rule_id}"
            )
        if required_evidence:
            detail = dict(flag.detail or {})
            detail.setdefault("required_evidence", required_evidence)
            flag.detail = detail
        """Bind findings to the active catalogue and fail closed on identity drift."""
        try:
            from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
            statutory_rule = STATUTORY_RULE_REGISTRY.get(flag.rule_id)
            required_evidence = (
                list(statutory_rule.evidence_required) if statutory_rule is not None else []
            )
        except Exception as exc:
            raise RuntimeError(
                f"Unable to resolve statutory evidence contract for {flag.rule_id}"
            ) from exc
        if not required_evidence:
            raise RuntimeError(
                f"Missing statutory evidence contract for {flag.rule_id}"
            )
        detail = dict(flag.detail or {})
        detail.setdefault("required_evidence", required_evidence)
        flag.detail = detail
        # ComplianceFlag's default factory uses the wall-clock date. Bind only
        # that implicit default to the injected evaluation date; preserve an
        # explicitly supplied event/finding date.
        if flag.triggered_date == date.today():
            flag.triggered_date = self.today
        if self._catalogue_binding_required:
            version = self._rule_versions.get(flag.rule_id)
            active = self._rule_active.get(flag.rule_id)
            catalogue_basis = self._rule_bases.get(flag.rule_id)
            basis_translation = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
            flag_basis = " ".join(
                str(flag.statutory_basis or "").translate(basis_translation).split()
            ).casefold()
            catalogue_basis_normalized = " ".join(
                str(catalogue_basis or "").translate(basis_translation).split()
            ).casefold()
            identity_matches = bool(
                flag_basis
                and catalogue_basis_normalized
                and flag_basis == catalogue_basis_normalized
            )
            if version is not None:
                flag.rule_version = str(version)
            if version is None or active is not True or not identity_matches:
                detail = dict(flag.detail or {})
                detail["rule_catalogue_binding"] = (
                    "CATALOGUE_ENTRY_MISSING"
                    if version is None
                    else "RULE_INACTIVE"
                    if active is not True
                    else "STATUTORY_BASIS_MISMATCH"
                )
                detail["engine_evaluator_version"] = RULE_ENGINE_VERSION
                detail["engine_flag_statutory_basis"] = flag.statutory_basis
                detail["catalogue_rule_statutory_basis"] = catalogue_basis
                flag.detail = detail
                flag.severity = Severity.NOT_EVALUATED
                flag.score_impact = 0
                flag.state = RuleState.UNKNOWN
                flag.eval_state = "UNKNOWN"
                flag.is_black_override = False
                flag.conditional_applies = False
                flag.applicability_state = "UNKNOWN"
                flag.applicability_reason = (
                    "Rule is inactive or missing from the active database catalogue; "
                    "applicability cannot be established."
                    if version is None or active is not True
                    else "Engine finding statutory basis does not match the database catalogue identity; "
                    "the finding is quarantined and must not be attributed by rule_id alone."
                )
        self._flags.append(flag)

    def _graduated_agm_deduction(self, delay: int) -> int:
        if delay <= 90:
            return 5
        if delay <= 180:
            return 10
        if delay <= 365:
            return 15
        return 20

    def _graduated_ar_deduction(self, delay: int) -> int:
        if delay <= 60:
            return 3
        if delay <= 180:
            return 5
        return 10

    def _get_fy_end_deadline(self, c: CompanyProfile) -> date:
        # FIX Defect 20: Use company's actual financial_year_end instead of hardcoded 30 June.
        fy_end = c.financial_year_end
        if fy_end is None:
            # Fallback: use 6 months after incorporation, or today if no incorporation date
            base = c.incorporation_date or self.today
            fy_end = date(base.year, base.month, base.day)
        while c.last_agm_date and c.last_agm_date > fy_end:
            fy_end = date(fy_end.year + 1, fy_end.month, fy_end.day)
        return fy_end + timedelta(days=FY_END_AGM_DEADLINE_DAYS)

    def _calculate_agm_default_years(self, c: CompanyProfile) -> int:
        if not self._agm_history_is_verified(c) or c.agm_count is None:
            return 0
        if c.agm_count == 0:
            if c.incorporation_date is None:
                return 0
            deadline: date | None = deadline_due_date_for_rule(
                "AGM-001", c.incorporation_date, event_type=CalendarEventType.FIRST_AGM
            )
        else:
            if c.last_agm_date is None:
                return 0
            deadline = self._subsequent_agm_deadline(c)
        if deadline is None:
            return 0
        if self.today > deadline:
            return (self.today - deadline).days // 365
        return 0
