"""
NLC Rule Applicability & Exception Model

Maps each verified rule to:
- Applicability conditions (which companies the rule applies to)
- Exceptions (conditions that make the rule NOT_APPLICABLE)
- Scope limitations (company type, lifecycle stage, etc.)

These are product-scope predicates, not a certification of legal correctness or a global scoring gate.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

@dataclass(frozen=True)
class ApplicabilityRule:
    """Defines when a rule applies and when it doesn't."""
    rule_id: str
    applies_to: Tuple[str, ...]  # company types: ALL, PRIVATE, PUBLIC, etc.
    conditions: Tuple[str, ...]  # facts that must be True for the rule to apply
    exceptions: Tuple[str, ...]  # facts that, if True, make the rule NOT_APPLICABLE
    notes: str = ""
    applicability_unresolved: bool = False
    required_facts: Tuple[str, ...] = ()
    evidence_requirements: Tuple[str, ...] = ()

# ═════════════════════════════════════════════════════════════════════
# APPLICABILITY MODEL — 85 explicit rule identities; candidate mappings remain unverified
# 41 candidate predicate mappings + 44 explicit unresolved policies
# ═════════════════════════════════════════════════════════════════════

APPLICABILITY_REGISTRY: dict[str, ApplicabilityRule] = {
    # ── AGM Module (Section 81) ──────────────────────────────────────
    "AGM-001": ApplicabilityRule(
        "AGM-001", ("ALL",), ("is_active",), (),
        "S81: No exception for private companies. First AGM within 18 months."
    ),
    "AGM-002": ApplicabilityRule(
        "AGM-002", ("ALL",), ("is_active", "has_held_first_agm"), (),
        "S81: Subsequent AGMs within 15 months. No size/dormancy exception."
    ),
    "AGM-003": ApplicabilityRule(
        "AGM-003", ("ALL",), ("agm_scheduled",), (),
        "S85: 21 clear days notice required. Shorter notice OK if all members agree in writing."
    ),
    "AGM-004": ApplicabilityRule(
        "AGM-004", ("ALL",), ("agm_scheduled",), (),
        "S85: Written notice with date/time/place/business required."
    ),
    "AGM-005": ApplicabilityRule(
        "AGM-005",
        ("PRIVATE_LIMITED", "PUBLIC_LIMITED"),
        (
            "company_type",
            "agm_held_this_cycle",
            "member_count",
            "members_present_at_agm",
            "agm_attendance_verified",
            "agm_attendance_evidence_ref",
            "agm_quorum_basis_verified",
            "agm_quorum_evidence_ref",
            "agm_quorum_required",
        ),
        (),
        "Companies Act 1994, s.85(2)(b): the default quorum is 2 for a private "
        "company with not more than 6 members, 3 for a private company with more "
        "than 6 members, and 5 for other companies. The operative Articles may "
        "prescribe otherwise. The current profile has no independently verified "
        "member-count evidence field; therefore the stored member_count is not "
        "sufficient to evaluate quorum. Require hard-copy Articles review and "
        "independent evidence before any finding."
    ),
    "AGM-006": ApplicabilityRule(
        "AGM-006", ("ALL",), ("agm_held",), (),
        "S89: Minutes must be entered in books, signed by chairman."
    ),
    "AGM-007": ApplicabilityRule(
        "AGM-007", ("ALL",), ("agm_adjourned_without_notice",), ("articles_version_at_meeting",),
        "Companies Act 1994, s.85 and the operative Articles: adjournment/notice "
        "consequence is fact-specific and requires lawyer review; not an automatic breach."
    ),

    # ── Registers Module (Sections 34-36, 89, 115, 159, 174) ────────
    "REG-001": ApplicabilityRule(
        "REG-001", ("ALL",), ("is_active",), (),
        "S34: Every company must maintain register of members."
    ),
    "REG-002": ApplicabilityRule(
        "REG-002", ("ALL",), ("is_active",), (),
        "S34-36, 89, 115, 159, 174: Core registers: members, directors, "
        "charges, minutes. No exceptions for company type."
    ),
    "REG-003": ApplicabilityRule(
        "REG-003", ("ALL",), ("is_active",), ("register_at_approved_location",),
        "S34(2): Registers at registered office. Alternative location OK "
        "if Board-approved and in Bangladesh."
    ),

    # ── Office Module (Section 77) ───────────────────────────────────
    "OFF-001": ApplicabilityRule(
        "OFF-001", ("ALL",), ("registered_office_changed",), (),
        "S77: 28-day filing requirement. No exceptions. Annual return "
        "inclusion does NOT satisfy this obligation."
    ),

    # ── Directors Module (Sections 92, 93, 94, 104, 110, 115) ──────
    "DIR-001": ApplicabilityRule(
        "DIR-001", ("ALL",), ("director_appointed", "directors_verified"), (),
        "S92: 14-day filing of director appointment via Form XII. "
        "NOT 30 days — the 14-day deadline is statutory."
    ),
    "DIR-002": ApplicabilityRule(
        "DIR-002", ("ALL",), ("director_departed",), (),
        "S92: 14-day filing of director departure. Same deadline as appointment."
    ),
    "DIR-003": ApplicabilityRule(
        "DIR-003", ("ALL",), ("director_change_unfiled_over_1_year",), (),
        "S92: Continuing offence. Each day of default adds to fine."
    ),
    "DIR-004": ApplicabilityRule(
        "DIR-004", ("ALL",), ("departed_director_on_register",), (),
        "S115: Register of directors must be updated. Departed director "
        "remains liable until Form XII filed."
    ),
    "DIR-007": ApplicabilityRule(
        "DIR-007",
        ("UNCONFIRMED_REQUIRES_COUNSEL_MAPPING",),
        ("director_appointed",),
        (),
        "UNRESOLVED — director_appointed is only a candidate event input, not a "
        "validated applicability or deadline rule. The statutory s.92 / s.93(2) "
        "mapping and RJSC Form IX instructions require independent reconciliation. "
        "Do not infer a filing breach, universal company scope or a 30-day deadline "
        "from this entry. Keep the finding NOT_EVALUATED pending source and counsel review."
    ),
    "DIR-008": ApplicabilityRule(
        "DIR-008", ("ALL",), ("director_holds_office_of_profit",), ("company_consent_given",),
        "S104: Office of profit requires company consent in general meeting. "
        "Exception: managing director, manager, legal/technical adviser, banker."
    ),
    "DIR-010": ApplicabilityRule(
        "DIR-010", ("ALL",), ("managing_director_appointed",), (),
        "S110: MD term cannot exceed 5 years at a time. Reappointment "
        "requires general meeting consent."
    ),

    # ── Capital & Charges (Sections 53, 59, 87, 159) ────────────────
    "CAP-001": ApplicabilityRule(
        "CAP-001", ("ALL",), ("capital_increase",), (),
        "S53: Capital alteration requires special resolution. "
        "S54: Notice to Registrar within 15 days."
    ),
    "CAP-002": ApplicabilityRule(
        "CAP-002", ("ALL",), ("charge_created",), (),
        "S159: Charge registration within 21 days. Unregistered charge "
        "void against liquidator and creditors."
    ),
    "CAP-003": ApplicabilityRule(
        "CAP-003", ("ALL",), ("capital_reduction",), ("capital_reduction_court_order_obtained",),
        "S59: Capital reduction requires Court confirmation. "
        "Exception: Court order obtained."
    ),
    "CHG-001": ApplicabilityRule(
        "CHG-001", ("ALL",), ("charges",), (),
        "Companies Act 1994, s.172(1): notice of payment/satisfaction within 21 "
        "days applies only to a charge whose registration is required by s.159. "
        "The current ChargeEvent model does not record verified s.159 "
        "registrability or authoritative evidence of satisfaction/filing status. "
        "Until those facts are separately evidenced, this rule must remain "
        "UNKNOWN / NOT_EVALUATED and must not infer non-filing from a default False."
    ),

    # ── Structural (Sections 11, 17, 18) ────────────────────────────
    "STR-001": ApplicabilityRule(
        "STR-001", ("ALL",), ("name_change",), (),
        "S11: Name change requires special resolution + Registrar approval. "
        "Filing within 30 days."
    ),
    "STR-002": ApplicabilityRule(
        "STR-002", ("ALL",), ("object_clause_change",), (),
        "S17: AoA alteration filing. MoA object clause requires Court confirmation (S12)."
    ),
    "STR-003": ApplicabilityRule(
        "STR-003", ("ALL",), ("aoa_alteration",), (),
        "S18: Schedule I application. AoA alteration by special resolution."
    ),

    # ── Accounts (Sections 181, 183, 190) ───────────────────────────
    "ACC-001": ApplicabilityRule(
        "ACC-001", ("ALL",), ("agm_held",), (),
        "S183: Annual balance sheet must be presented at AGM."
    ),
    "ACC-002": ApplicabilityRule(
        "ACC-002", ("ALL",), ("agm_held",), (),
        "S190: Balance sheet filed with Registrar within 30 days of AGM."
    ),
    "ACC-003": ApplicabilityRule(
        "ACC-003", ("ALL",), ("is_active",), (),
        "S181: Books of account must be maintained at registered office."
    ),

    # ── Board (Sections 89, 95, 96) ─────────────────────────────────
    "BOD-001": ApplicabilityRule(
        "BOD-001", ("ALL",), ("is_active",), (),
        "S96: Board meeting at least once every 3 months. "
        "Minimum 4 meetings per year."
    ),
    "BOD-002": ApplicabilityRule(
        "BOD-002", ("ALL",), ("board_meeting_held",), (),
        "S95: Written notice to all directors in Bangladesh."
    ),
    "BOD-003": ApplicabilityRule(
        "BOD-003", ("ALL",), ("board_meeting_held",), (),
        "S89: Minutes of all proceedings must be entered."
    ),

    # ── Incorporation (Sections 23, 90, 53, 150) ────────────────────
    "INC-001": ApplicabilityRule(
        "INC-001", ("ALL",), ("is_active",), ("moa_aoa_filed",),
        "S23: MoA and AoA must be filed with Registrar within 30 days."
    ),
    "INC-003": ApplicabilityRule(
        "INC-003", ("PRIVATE",), ("directors_verified",), (),
        "S90(2): Private company minimum 2 directors. "
        "Public company minimum 3 (S90(1))."
    ),
    "INC-004": ApplicabilityRule(
        "INC-004", ("ALL",), ("shares_allotted",), (),
        "S53: Paid-up capital cannot exceed authorized capital."
    ),
    "INC-007": ApplicabilityRule(
        "INC-007", ("PUBLIC_LIMITED",), ("section150_prospectus_issued", "section150_applicability_verified"), (),
        "Section 150(1) is a candidate requirement only for a verified public limited company "
        "where prospectus issue and every statutory condition are established. The private-company "
        "exclusion is described in s.150(6), but the provision remains RECONCILE; this policy "
        "does not authorize a breach finding or scoring. Require source-linked facts and counsel review."
    ),

    # ── Membership (Section 222) ────────────────────────────────────
    "MEM-001": ApplicabilityRule(
        "MEM-001", ("ALL",), ("is_active",), (),
        "S222: Private company <2 members, public <7. "
        "Liability after 6 months of reduced membership."
    ),

    # ── Transfers (Section 38) ──────────────────────────────────────
    "TR-001": ApplicabilityRule(
        "TR-001", ("ALL",), ("share_transfer",), (),
        "S38: Transfer requires proper instrument, duly stamped, "
        "executed by both parties."
    ),

    # ── Escalation (Section 346; review only) ────────────────────────
    "ESC-001": ApplicabilityRule(
        "ESC-001", ("ALL",), ("last_agm_date", "unfiled_returns_count"), (),
        "Companies Act 1994, s.346: filing backlog is only an internal risk/review "
        "trigger; it does not itself prove that the Registrar commenced the "
        "statutory notice sequence or that the company is defunct or dissolved."
    ),
    "ESC-002": ApplicabilityRule(
        "ESC-002",
        ("ALL",),
        (
            "rjsc_strike_off_notice_date",
            "on_rjsc_strike_off_list",
            "rjsc_status",
            "last_rjsc_compliance_date",
        ),
        (),
        "Companies Act 1994, s.346: review the Registrar's actual notice sequence "
        "and current register status. Filing backlog or an unverified list indicator "
        "does not establish strike-off or dissolution."
    ),

    # ── Default (Sections 94, 397) ──────────────────────────────────
    "DEF-001": ApplicabilityRule(
        "DEF-001", ("ALL",), ("any_director_disqualified",), (),
        "S94: Disqualification grounds: unsound mind, undischarged insolvent, "
        "pending insolvency application, unpaid calls >6 months, minor."
    ),
    "DEF-002": ApplicabilityRule(
        "DEF-002", ("ALL",), ("penalty_notices_received",), ("penalty_notices_resolved",),
        "S397: Penalty for false statement. Fine up to Tk 10,000."
    ),
    "AR-001": ApplicabilityRule(
        "AR-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["agm_count","agm_history_verified","incorporation_date","is_active"],
        evidence_requirements=["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
    ),
    "AR-002": ApplicabilityRule(
        "AR-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["last_return_filed_year","unfiled_returns_count"],
        evidence_requirements=["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
    ),
    "AR-003": ApplicabilityRule(
        "AR-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["last_return_filed_year","unfiled_returns_count"],
        evidence_requirements=["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
    ),
    "AR-004": ApplicabilityRule(
        "AR-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["annual_return_content_complete","annual_return_filed"],
        evidence_requirements=["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
    ),
    "AUD-001": ApplicabilityRule(
        "AUD-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["first_auditor_appointed","incorporation_date"],
        evidence_requirements=["FIRST_AUDITOR_BOARD_RESOLUTION_AND_AUDITOR_WRITTEN_CONSENT","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
    ),
    "AUD-002": ApplicabilityRule(
        "AUD-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["agm_held","audit_complete","last_agm_date","last_audit_signed_date"],
        evidence_requirements=["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
    ),
    "AUD-003": ApplicabilityRule(
        "AUD-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["agm_held","audit_complete","audit_completion_evidence_ref","audit_completion_verified"],
        evidence_requirements=["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
    ),
    "AUD-004": ApplicabilityRule(
        "AUD-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["agm_held","auditor_reappointed_at_agm"],
        evidence_requirements=["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
    ),
    "AUD-005": ApplicabilityRule(
        "AUD-005", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["agm_held_this_cycle","auditor_reappointed_at_agm"],
        evidence_requirements=["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
    ),
    "BNK-001": ApplicabilityRule(
        "BNK-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["winding_up_petition_filed"],
        evidence_requirements=["CERTIFIED_COURT_OR_REGULATOR_ORDER"],
    ),
    "BNK-002": ApplicabilityRule(
        "BNK-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["liquidator_appointed"],
        evidence_requirements=["WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"],
    ),
    "BNK-003": ApplicabilityRule(
        "BNK-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["court_ordered_winding_up"],
        evidence_requirements=["CERTIFIED_COURT_OR_REGULATOR_ORDER"],
    ),
    "BSEC-001": ApplicabilityRule(
        "BSEC-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["bsec_listed","bsec_quarterly_report_filed"],
        evidence_requirements=["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
    ),
    "BSEC-002": ApplicabilityRule(
        "BSEC-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["bsec_listed","cg_certificate_obtained"],
        evidence_requirements=["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
    ),
    "BSEC-003": ApplicabilityRule(
        "BSEC-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["board_independent_director","bsec_listed"],
        evidence_requirements=["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
    ),
    "BSEC-004": ApplicabilityRule(
        "BSEC-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["audit_committee_established","bsec_listed"],
        evidence_requirements=["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
    ),
    "CAP-004": ApplicabilityRule(
        "CAP-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["form_viii_filed","special_resolution_date"],
        evidence_requirements=["FORM_VIII","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK","SPECIAL_RESOLUTION_NOT_FILED","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
    ),
    "DIR-005": ApplicabilityRule(
        "DIR-005", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["register_of_directors_interests"],
        evidence_requirements=["BOARD_MEETING_MINUTES","COMPANY_STATUTORY_REGISTER_OR_BOOK","CONTRACT_OR_ARRANGEMENT","DIRECTOR_INTEREST_DISCLOSURE","DIRECTOR_INTEREST_NOT_DISCLOSED"],
    ),
    "DIR-006": ApplicabilityRule(
        "DIR-006", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["register_of_contracts"],
        evidence_requirements=["COMPANY_STATUTORY_REGISTER_OR_BOOK"],
    ),
    "ESC-003": ApplicabilityRule(
        "ESC-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["active_black_flags","active_red_flags","has_black_override","pre_override_score"],
        evidence_requirements=["NLC_ENGINE_AUDIT_TRACE"],
    ),
    "ESC-004": ApplicabilityRule(
        "ESC-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["voluntary_winding_up"],
        evidence_requirements=["WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"],
    ),
    "ESC-005": ApplicabilityRule(
        "ESC-005", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["investigation_order"],
        evidence_requirements=["CERTIFIED_COURT_OR_REGULATOR_ORDER"],
    ),
    "FX-001": ApplicabilityRule(
        "FX-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["foreign_exchange_violation"],
        evidence_requirements=["AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"],
    ),
    "INC-005": ApplicabilityRule(
        "INC-005", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["encashment_certificate_uploaded","has_foreign_shareholder"],
        evidence_requirements=["AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"],
    ),
    "INC-006": ApplicabilityRule(
        "INC-006", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["bida_registered","remittance_amount_usd"],
        evidence_requirements=["AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"],
    ),
    "LBR-001": ApplicabilityRule(
        "LBR-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["factory_license_obtained","factory_license_required_by_direction","labour_establishment_category","labour_license_scope_evidence_ref","labour_license_scope_verified","labour_license_scope_verified_at","labour_license_scope_verified_by","labour_license_status_evidence_ref","labour_license_status_verified","labour_license_status_verified_at","labour_license_status_verified_by"],
        evidence_requirements=["DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"],
    ),
    "LBR-002": ApplicabilityRule(
        "LBR-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["factory_license_expiry","factory_license_obtained","factory_license_required_by_direction","labour_license_scope_evidence_ref","labour_license_scope_verified","labour_license_scope_verified_at","labour_license_scope_verified_by","labour_license_status_evidence_ref","labour_license_status_verified","labour_license_status_verified_at","labour_license_status_verified_by"],
        evidence_requirements=["DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"],
    ),
    "LBR-003": ApplicabilityRule(
        "LBR-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["labour_court_order_pending"],
        evidence_requirements=["DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"],
    ),
    "SH-001": ApplicabilityRule(
        "SH-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["form_xv_filed","last_allotment_date"],
        evidence_requirements=["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
    ),
    "SH-002": ApplicabilityRule(
        "SH-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["last_allotment_date","share_certificates_issued"],
        evidence_requirements=["SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
    ),
    "SH-003": ApplicabilityRule(
        "SH-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["capital_increase_date","form_iv_filed"],
        evidence_requirements=["CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
    ),
    "TAX-001": ApplicabilityRule(
        "TAX-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["tin_number","tin_obtained"],
        evidence_requirements=["NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"],
    ),
    "TAX-002": ApplicabilityRule(
        "TAX-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["annual_turnover_bdt","vat_registered"],
        evidence_requirements=["NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN","ROLLING_12_MONTH_TURNOVER_LEDGER_AUDITED_ACCOUNTS_AND_NBR_VAT_RETURNS","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
    ),
    "TAX-003": ApplicabilityRule(
        "TAX-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["last_tax_return_filed","tax_return_filed_for_current_fy"],
        evidence_requirements=["NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"],
    ),
    "TAX-004": ApplicabilityRule(
        "TAX-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["advance_tax_q1_paid","advance_tax_q2_paid","advance_tax_q3_paid","advance_tax_q4_paid"],
        evidence_requirements=["NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"],
    ),
    "TL-001": ApplicabilityRule(
        "TL-001", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["trade_license_obtained"],
        evidence_requirements=["TRADE_LICENCE"],
    ),
    "TL-002": ApplicabilityRule(
        "TL-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["trade_license_expiry"],
        evidence_requirements=["TRADE_LICENCE"],
    ),
    "TR-002": ApplicabilityRule(
        "TR-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["instrument_category","share_transfers","stamp_duty_applicability_verified","stamp_duty_evidence_ref","stamp_duty_paid"],
        evidence_requirements=["SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
    ),
    "TR-003": ApplicabilityRule(
        "TR-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["aoa_transfer_restriction","articles_clause_evidence_ref","board_approved","share_transfers"],
        evidence_requirements=["BOARD_RESOLUTION_APPROVING_SHARE_TRANSFER","RJSC_CERTIFIED_ARTICLES_CLAUSE_AND_FILED_AMENDMENT_CHAIN","RJSC_CERTIFIED_ARTICLES_TRANSFER_RESTRICTION_CLAUSE","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
    ),
    "TR-004": ApplicabilityRule(
        "TR-004", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["instrument_lodged_date","refusal_notice_evidence_ref","refusal_notice_sent","registration_refused","share_transfers"],
        evidence_requirements=["OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
    ),
    "TR-005": ApplicabilityRule(
        "TR-005", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["aoa_transfer_restriction","articles_clause_evidence_ref","board_approved","share_transfers","transfer_registered"],
        evidence_requirements=["BOARD_RESOLUTION_APPROVING_SHARE_TRANSFER","RJSC_CERTIFIED_ARTICLES_CLAUSE_AND_FILED_AMENDMENT_CHAIN","RJSC_CERTIFIED_ARTICLES_TRANSFER_RESTRICTION_CLAUSE","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
    ),
    "TR-006": ApplicabilityRule(
        "TR-006", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["is_irregular","share_transfers"],
        evidence_requirements=["OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
    ),
    "VAT-002": ApplicabilityRule(
        "VAT-002", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["last_vat_return_filed","vat_registered"],
        evidence_requirements=["NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN"],
    ),
    "VAT-003": ApplicabilityRule(
        "VAT-003", ("PRIVATE_LIMITED",), (), (),
        "Rule-specific applicability has not been reconciled. Keep UNKNOWN and "
        "non-scoring; candidate evidence is in the 85-rule workpack.",
        applicability_unresolved=True,
        required_facts=["vat_annual_return_filed_for_fy","vat_registered"],
        evidence_requirements=["NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN"],
    ),
}