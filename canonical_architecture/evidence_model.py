"""
NLC Evidence Type Mapping

Maps each verified rule to specific evidence types required to prove
compliance or non-compliance. Replaces generic DOCUMENTARY_EVIDENCE
with specific, auditable evidence categories.

Evidence types are derived from the Companies Act 1994 (Bangladesh)
section text — specifically the evidentiary provisions (S31, S45, S89,
S150, S165, S208, S337) that specify what records are conclusive or
prima facie evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Tuple

@dataclass(frozen=True)
class EvidenceMapping:
    """Maps a rule to the specific evidence required to evaluate it."""
    rule_id: str
    primary_evidence: Tuple[str, ...]      # documents that prove compliance
    non_compliance_evidence: Tuple[str, ...]  # documents that prove breach
    evidentiary_standard: str               # "conclusive", "prima_facie", "documentary"
    source_section: str                     # Act section that defines the evidence

# Complete 85-rule candidate prerequisite inventory. This is deliberately
# separate from EVIDENCE_REGISTRY: it records candidate fact/evidence links
# without asserting that a document is legally sufficient, authentic, or
# capable of proving compliance/non-compliance.
RULE_EVIDENCE_PREREQUISITES: dict[str, dict[str, Any]] = {
    "ACC-001": {
        "required_facts": ["agm_held","financial_statements_presented"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITED_ACCOUNTS","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS","FINANCIAL_STATEMENTS_NOT_PRESENTED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ACC-002": {
        "required_facts": ["agm_held","financial_statements_filed"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITED_ACCOUNTS","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS","BALANCE_SHEET_NOT_FILED","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ACC-003": {
        "required_facts": ["books_of_account_kept","is_active"],
        "evidence_types": ["AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS","BOOKS_NOT_MAINTAINED","BOOKS_OF_ACCOUNT","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-001": {
        "required_facts": ["agm_count","agm_history_verified","incorporation_date","is_active"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-002": {
        "required_facts": ["agm_count","agm_extension_application_date","agm_extension_evidence_ref","agm_extension_granted_until","agm_held_this_cycle","agm_history_verified","has_held_first_agm","incorporation_date","is_active","last_agm_date"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-003": {
        "required_facts": ["agm_date","agm_scheduled","notice_sent_date","short_notice_consent_evidence_ref","short_notice_consent_obtained","short_notice_consent_verified"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","NOTICE_DEFECTIVE","NOTICE_SENT_PROOF","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP","WRITTEN_SHORT_NOTICE_CONSENT_AND_AGM_NOTICE_SERVICE_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-004": {
        "required_facts": ["agm_scheduled","agm_scheduled_date","notice_sent_date","short_notice_consent_evidence_ref","short_notice_consent_obtained","short_notice_consent_verified"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","NOTICE_SENT_PROOF","NO_NOTICE_SENT","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP","WRITTEN_SHORT_NOTICE_CONSENT_AND_AGM_NOTICE_SERVICE_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-005": {
        "required_facts": ["agm_attendance_evidence_ref","agm_attendance_verified","agm_held","agm_held_this_cycle","agm_quorum_basis_verified","agm_quorum_evidence_ref","agm_quorum_required","company_type","member_count","members_present_at_agm","quorum_required"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","ATTENDANCE_REGISTER","INSUFFICIENT_QUORUM","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-006": {
        "required_facts": ["agm_held","agm_minutes_prepared"],
        "evidence_types": ["AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","MINUTES_MISSING"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AGM-007": {
        "required_facts": ["agm_adjourned_without_notice"],
        "evidence_types": ["ADJOURNMENT_NOTICE","ADJOURNMENT_NOTICE_REQUIRES_REVIEW","AGM_MINUTES","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","ARTICLES_OF_ASSOCIATION"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AR-001": {
        "required_facts": ["annual_return_filed","last_agm_date","unfiled_returns_count"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AR-002": {
        "required_facts": ["last_return_filed_year","unfiled_returns_count"],
        "evidence_types": ["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AR-003": {
        "required_facts": ["last_return_filed_year","unfiled_returns_count"],
        "evidence_types": ["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AR-004": {
        "required_facts": ["annual_return_content_complete","annual_return_filed"],
        "evidence_types": ["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AUD-001": {
        "required_facts": ["first_auditor_appointed","incorporation_date"],
        "evidence_types": ["FIRST_AUDITOR_BOARD_RESOLUTION_AND_AUDITOR_WRITTEN_CONSENT","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AUD-002": {
        "required_facts": ["agm_held","audit_complete","last_agm_date","last_audit_signed_date"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AUD-003": {
        "required_facts": ["agm_held","audit_complete","audit_completion_evidence_ref","audit_completion_verified"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AUD-004": {
        "required_facts": ["agm_held","auditor_reappointed_at_agm"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "AUD-005": {
        "required_facts": ["agm_held_this_cycle","auditor_reappointed_at_agm"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BNK-001": {
        "required_facts": ["winding_up_petition_filed"],
        "evidence_types": ["CERTIFIED_COURT_OR_REGULATOR_ORDER"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BNK-002": {
        "required_facts": ["liquidator_appointed"],
        "evidence_types": ["WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BNK-003": {
        "required_facts": ["court_ordered_winding_up"],
        "evidence_types": ["CERTIFIED_COURT_OR_REGULATOR_ORDER"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BOD-001": {
        "required_facts": ["is_active","last_board_meeting_date"],
        "evidence_types": ["BOARD_MEETING_HISTORY","BOARD_MEETING_MINUTES","INCOMPLETE_BOARD_MEETING_HISTORY","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BOD-002": {
        "required_facts": ["board_meeting_held","board_meeting_notice_given"],
        "evidence_types": ["BOARD_MEETING_MINUTES_ATTENDANCE_AND_BOARD_CALENDAR","BOARD_MEETING_NOTICE","BOARD_MEETING_NOTICE_AND_DISPATCH_SERVICE_LOG","NOTICE_NOT_GIVEN","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BOD-003": {
        "required_facts": ["board_meeting_held","board_minutes_prepared"],
        "evidence_types": ["BOARD_MEETING_MINUTES","BOARD_MEETING_MINUTES_ATTENDANCE_AND_BOARD_CALENDAR","BOARD_MINUTE_BOOK_SIGNED_MINUTES","MINUTES_NOT_PREPARED","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BSEC-001": {
        "required_facts": ["bsec_listed","bsec_quarterly_report_filed"],
        "evidence_types": ["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BSEC-002": {
        "required_facts": ["bsec_listed","cg_certificate_obtained"],
        "evidence_types": ["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BSEC-003": {
        "required_facts": ["board_independent_director","bsec_listed"],
        "evidence_types": ["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "BSEC-004": {
        "required_facts": ["audit_committee_established","bsec_listed"],
        "evidence_types": ["BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "CAP-001": {
        "required_facts": ["articles_authority_evidence_ref","capital_increase","capital_increase_date","capital_increase_event_verified","capital_increase_resolution","shareholder_resolution_evidence_ref"],
        "evidence_types": ["BOARD_RESOLUTION","CAPITAL_CHANGE_WITHOUT_RESOLUTION","CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS","RJSC_CERTIFIED_MEMORANDUM_AND_ARTICLES_IN_FORCE_ON_CAPITAL_EVENT_DATE","RJSC_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","SHAREHOLDER_RESOLUTION_SIGNED_MINUTES_AND_FORM_VIII_RJSC_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "CAP-002": {
        "required_facts": ["charge_created","charge_creation_date","creation_date_evidence_ref","form_xviii_filed_date","form_xviii_filing_evidence_ref","registrability_evidence_ref","registrar_extension_evidence_ref"],
        "evidence_types": ["CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII","CHARGE_NOT_REGISTERED","COURT_ORDER_EXTENDING_CHARGE_REGISTRATION_PERIOD","FORM_XVIII","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "CAP-003": {
        "required_facts": ["capital_reduction","capital_reduction_court_order_obtained","capital_reduction_pending"],
        "evidence_types": ["BOARD_RESOLUTION","CAPITAL_REDUCTION_WITHOUT_COURT","CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS","CERTIFIED_COURT_OR_REGULATOR_ORDER","COURT_ORDER"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "CAP-004": {
        "required_facts": ["form_viii_filed","special_resolution_date"],
        "evidence_types": ["FORM_VIII","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK","SPECIAL_RESOLUTION_NOT_FILED","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "CHG-001": {
        "required_facts": ["charges","registrability_evidence_ref","registrar_extension_evidence_ref","satisfaction_evidence_ref","satisfaction_filed_date","satisfaction_filing_evidence_ref"],
        "evidence_types": ["CHARGE_INSTRUMENT","CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII","CHARGE_SATISFACTION_NOT_FILED","COURT_ORDER_EXTENDING_CHARGE_REGISTRATION_PERIOD","FORM_XXVIII","RJSC_FILING_ACK","RJSC_FILING_STATUS_EVIDENCE","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","S159_REGISTRABILITY_EVIDENCE","SATISFACTION_EVIDENCE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DEF-001": {
        "required_facts": ["any_director_disqualified","authority","continuing_status","director_name","disqualification_grounds","effective_date","evidence_ref"],
        "evidence_types": ["COURT_FINDING_OF_UNSOUND_MIND","DIRECTOR_DISQUALIFICATION_GROUND_SPECIFIC_PRIMARY_RECORD","DIRECTOR_DISQUALIFIED","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","INSOLVENCY_ORDER","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DEF-002": {
        "required_facts": ["penalty_notices_received","penalty_notices_resolved"],
        "evidence_types": ["PENALTY_NOTICE","PENALTY_NOTICES_UNRESOLVED","REGULATOR_NOTICE_ORDER_AND_PAYMENT_OR_DISPOSAL_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-001": {
        "required_facts": ["appointment_date","appointment_delay_days","director_appointed","director_changes","directors_verified"],
        "evidence_types": ["APPOINTMENT_NOT_FILED","DERIVED_STATUTORY_FILING_DELAY_FROM_APPOINTMENT_AND_RJSC_RECEIPT","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","FORM_XII","RJSC_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-002": {
        "required_facts": ["departure_date","departure_delay_days","director_changes","director_departed"],
        "evidence_types": ["DEPARTURE_NOT_FILED","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","FORM_XII","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-003": {
        "required_facts": ["appointment_delay_days","departure_delay_days","director_change_unfiled_over_1_year","director_changes","form_xii_evidence_ref","form_xii_filed","form_xii_status_verified","form_xii_verified_at","form_xii_verified_by"],
        "evidence_types": ["DERIVED_STATUTORY_FILING_DELAY_FROM_APPOINTMENT_AND_RJSC_RECEIPT","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","FILING_OVERDUE_1_YEAR","FORM_XII","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-004": {
        "required_facts": ["cessation_date","departed_director_on_register","director_changes","form_xii_filed","legal_review_required"],
        "evidence_types": ["COUNSEL_REVIEW_RECORD","DEPARTED_DIRECTOR_STILL_ACTIVE","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","FORM_XII","REGISTER_ENTRY","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-005": {
        "required_facts": ["register_of_directors_interests"],
        "evidence_types": ["BOARD_MEETING_MINUTES","COMPANY_STATUTORY_REGISTER_OR_BOOK","CONTRACT_OR_ARRANGEMENT","DIRECTOR_INTEREST_DISCLOSURE","DIRECTOR_INTEREST_NOT_DISCLOSED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-006": {
        "required_facts": ["register_of_contracts"],
        "evidence_types": ["COMPANY_STATUTORY_REGISTER_OR_BOOK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-007": {
        "required_facts": ["RJSC_form_version","appointment_date","consent_evidence_ref","consent_filed","consent_filed_date","consent_verified","consent_verified_at","consent_verified_by","director_appointed","director_changes"],
        "evidence_types": ["CONSENT_NOT_FILED","DIRECTOR_CONSENT","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-008": {
        "required_facts": ["director_holds_office_of_profit","director_office_of_profit"],
        "evidence_types": ["BOARD_RESOLUTION","DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","GENERAL_MEETING_CONSENT","OFFICE_OF_PROFIT_APPOINTMENT","OFFICE_OF_PROFIT_REQUIRES_REVIEW"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "DIR-010": {
        "required_facts": ["managing_director_appointed","managing_director_appointment_date"],
        "evidence_types": ["DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","MD_APPOINTMENT_LETTER","MD_REAPPOINTMENT_RESOLUTION","MD_TERM_REQUIRES_REVIEW"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ESC-001": {
        "required_facts": ["active_red_flags","active_yellow_flags","last_agm_date","unfiled_returns_count"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","FILING_HISTORY","NLC_ENGINE_AUDIT_TRACE","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK","RJSC_STATUS_CERTIFICATE","STRIKE_OFF_NOTICE","STRIKE_OFF_STATUS_REQUIRES_REVIEW"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ESC-002": {
        "required_facts": ["last_rjsc_compliance_date","on_rjsc_strike_off_list","rjsc_status","rjsc_strike_off_notice_date","unfiled_returns_count"],
        "evidence_types": ["FILING_HISTORY","NOTICE_SERVICE_PROOF","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_STATUS_CERTIFICATE","STRIKE_OFF_IMMINENT_REQUIRES_REVIEW","STRIKE_OFF_NOTICE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ESC-003": {
        "required_facts": ["active_black_flags","active_red_flags","has_black_override","pre_override_score"],
        "evidence_types": ["NLC_ENGINE_AUDIT_TRACE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ESC-004": {
        "required_facts": ["voluntary_winding_up"],
        "evidence_types": ["WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "ESC-005": {
        "required_facts": ["investigation_order"],
        "evidence_types": ["CERTIFIED_COURT_OR_REGULATOR_ORDER"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "FX-001": {
        "required_facts": ["foreign_exchange_violation"],
        "evidence_types": ["AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "INC-001": {
        "required_facts": ["is_active","moa_aoa_evidence_ref","moa_aoa_filed","moa_aoa_verified","rjsc_registry_search_result"],
        "evidence_types": ["MOA_AOA_NOT_FILED","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","RJSC_CERTIFICATE","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "INC-003": {
        "required_facts": ["company_type","current_director_count","directors_verified","is_private_subsidiary_of_public_company"],
        "evidence_types": ["DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION","FORM_XII","MINIMUM_DIRECTORS_NOT_MET","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","REGISTER_ENTRY","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "INC-004": {
        "required_facts": ["authorized_capital_bdt","paid_up_capital_bdt","shares_allotted"],
        "evidence_types": ["CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS","FORM_IV","PAID_UP_AUTHORIZED_CAPITAL_MISMATCH","REGISTER_ENTRY","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "INC-005": {
        "required_facts": ["encashment_certificate_uploaded","has_foreign_shareholder"],
        "evidence_types": ["AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "INC-006": {
        "required_facts": ["bida_registered","remittance_amount_usd"],
        "evidence_types": ["AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "INC-007": {
        "required_facts": ["business_commenced","business_commencement_declaration_evidence_ref","business_commencement_declaration_filed","business_commencement_declaration_verified","company_type","section150_applicability_evidence_ref","section150_applicability_verified","section150_prospectus_issued"],
        "evidence_types": ["BUSINESS_COMMENCEMENT_DECLARATION_AND_RJSC_FILING","BUSINESS_STARTED_WITHOUT_DECLARATION","COMMENCEMENT_DECLARATION","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "LBR-001": {
        "required_facts": ["factory_license_obtained","factory_license_required_by_direction","labour_establishment_category","labour_license_scope_evidence_ref","labour_license_scope_verified","labour_license_scope_verified_at","labour_license_scope_verified_by","labour_license_status_evidence_ref","labour_license_status_verified","labour_license_status_verified_at","labour_license_status_verified_by"],
        "evidence_types": ["DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "LBR-002": {
        "required_facts": ["factory_license_expiry","factory_license_obtained","factory_license_required_by_direction","labour_license_scope_evidence_ref","labour_license_scope_verified","labour_license_scope_verified_at","labour_license_scope_verified_by","labour_license_status_evidence_ref","labour_license_status_verified","labour_license_status_verified_at","labour_license_status_verified_by"],
        "evidence_types": ["DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "LBR-003": {
        "required_facts": ["labour_court_order_pending"],
        "evidence_types": ["DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "MEM-001": {
        "required_facts": ["is_active","member_count"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","MEMBERSHIP_BELOW_MINIMUM","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","REGISTER_ENTRY"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "OFF-001": {
        "required_facts": ["form_vi_filed","registered_office_change_date","registered_office_changed"],
        "evidence_types": ["FORM_VI","OFFICE_CHANGE_NOT_FILED","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "REG-001": {
        "required_facts": ["is_active","maintained_registers"],
        "evidence_types": ["COMPANY_STATUTORY_REGISTER_OR_BOOK","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","REGISTER_ENTRY","REGISTER_MISSING"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "REG-002": {
        "required_facts": ["is_active","minutes_book_agm_maintained","register_of_charges_maintained","register_of_members_maintained"],
        "evidence_types": ["AGM_MINUTES","AGM_MINUTES_VERIFIED_ABSENT","AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","CHARGES_REGISTER_VERIFIED_ABSENT","CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII","COMPANY_STATUTORY_REGISTER_OR_BOOK","MEMBERS_REGISTER_VERIFIED_ABSENT","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","REGISTER_OF_CHARGES_ENTRY","REGISTER_OF_MEMBERS_ENTRY"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "REG-003": {
        "required_facts": ["alternative_location_notified","is_active","register_location"],
        "evidence_types": ["AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES","BOARD_RESOLUTION_ON_LOCATION","COMPANY_STATUTORY_REGISTER_OR_BOOK","OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","REGISTER_ENTRY","REGISTER_NOT_AT_REGISTERED_OFFICE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "SH-001": {
        "required_facts": ["form_xv_filed","last_allotment_date"],
        "evidence_types": ["RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "SH-002": {
        "required_facts": ["last_allotment_date","share_certificates_issued"],
        "evidence_types": ["SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF","UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "SH-003": {
        "required_facts": ["capital_increase_date","form_iv_filed"],
        "evidence_types": ["CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "STR-001": {
        "required_facts": ["name_change","name_change_date","name_change_pending"],
        "evidence_types": ["BOARD_RESOLUTION","NAME_CHANGE_NOT_FILED","RJSC_CERTIFICATE","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "STR-002": {
        "required_facts": ["object_clause_change","object_clause_change_date","object_clause_change_pending"],
        "evidence_types": ["BOARD_RESOLUTION","COURT_ORDER","OBJECT_CHANGE_NOT_FILED","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "STR-003": {
        "required_facts": ["aoa_alteration","aoa_alteration_date","aoa_alteration_pending"],
        "evidence_types": ["AOA_ALTERATION_NOT_FILED","BOARD_RESOLUTION","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","RJSC_FILING_ACK"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TAX-001": {
        "required_facts": ["tin_number","tin_obtained"],
        "evidence_types": ["NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TAX-002": {
        "required_facts": ["annual_turnover_bdt","vat_registered"],
        "evidence_types": ["NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN","ROLLING_12_MONTH_TURNOVER_LEDGER_AUDITED_ACCOUNTS_AND_NBR_VAT_RETURNS","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TAX-003": {
        "required_facts": ["last_tax_return_filed","tax_return_filed_for_current_fy"],
        "evidence_types": ["NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TAX-004": {
        "required_facts": ["advance_tax_q1_paid","advance_tax_q2_paid","advance_tax_q3_paid","advance_tax_q4_paid"],
        "evidence_types": ["NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TL-001": {
        "required_facts": ["trade_license_obtained"],
        "evidence_types": ["TRADE_LICENCE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TL-002": {
        "required_facts": ["trade_license_expiry"],
        "evidence_types": ["TRADE_LICENCE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TR-001": {
        "required_facts": ["form_117_filed","instrument_evidence_ref","instrument_recorded","share_transfer","share_transfers"],
        "evidence_types": ["FORM_XVII","NO_TRANSFER_INSTRUMENT","RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF","STAMP_DUTY_CERTIFICATE"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TR-002": {
        "required_facts": ["instrument_category","share_transfers","stamp_duty_applicability_verified","stamp_duty_evidence_ref","stamp_duty_paid"],
        "evidence_types": ["SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TR-003": {
        "required_facts": ["aoa_transfer_restriction","articles_clause_evidence_ref","board_approved","share_transfers"],
        "evidence_types": ["BOARD_RESOLUTION_APPROVING_SHARE_TRANSFER","RJSC_CERTIFIED_ARTICLES_CLAUSE_AND_FILED_AMENDMENT_CHAIN","RJSC_CERTIFIED_ARTICLES_TRANSFER_RESTRICTION_CLAUSE","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TR-004": {
        "required_facts": ["instrument_lodged_date","refusal_notice_evidence_ref","refusal_notice_sent","registration_refused","share_transfers"],
        "evidence_types": ["OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TR-005": {
        "required_facts": ["aoa_transfer_restriction","articles_clause_evidence_ref","board_approved","share_transfers","transfer_registered"],
        "evidence_types": ["BOARD_RESOLUTION_APPROVING_SHARE_TRANSFER","RJSC_CERTIFIED_ARTICLES_CLAUSE_AND_FILED_AMENDMENT_CHAIN","RJSC_CERTIFIED_ARTICLES_TRANSFER_RESTRICTION_CLAUSE","RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "TR-006": {
        "required_facts": ["is_irregular","share_transfers"],
        "evidence_types": ["OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER","SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "VAT-002": {
        "required_facts": ["last_vat_return_filed","vat_registered"],
        "evidence_types": ["NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
    "VAT-003": {
        "required_facts": ["vat_annual_return_filed_for_fy","vat_registered"],
        "evidence_types": ["NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN"],
        "mapping_status": "CANDIDATE_ONLY_NOT_AUTHENTICATED",
        "legal_approval": False,
        "score_eligible": False,
    },
}


def candidate_evidence_prerequisites(rule_id: str) -> dict[str, object]:
    """Return unauthenticated candidate prerequisites; never legal proof."""
    row = RULE_EVIDENCE_PREREQUISITES.get(rule_id)
    if row is None:
        return {
            "required_facts": [],
            "evidence_types": [],
            "mapping_status": "NO_CANDIDATE_EVIDENCE_MAPPING",
            "legal_approval": False,
            "score_eligible": False,
        }
    return {
        **row,
        "required_facts": list(row["required_facts"]),
        "evidence_types": list(row["evidence_types"]),
    }


# ═════════════════════════════════════════════════════════════════════
# EVIDENCE TYPES
# ═════════════════════════════════════════════════════════════════════

RJSC_FILING_ACK = "RJSC_FILING_ACKNOWLEDGEMENT"
BOARD_RESOLUTION = "BOARD_RESOLUTION"
AGM_MINUTES = "AGM_MINUTES_SIGNED_BY_CHAIRMAN"
BOARD_MEETING_MINUTES = "BOARD_MEETING_MINUTES"
AUDITED_ACCOUNTS = "AUDITED_FINANCIAL_STATEMENTS"
COURT_ORDER = "COURT_ORDER"
REGISTER_ENTRY = "STATUTORY_REGISTER_ENTRY"
SHARE_CERTIFICATE = "SHARE_CERTIFICATE_UNDER_SEAL"
FORM_XII = "FORM_XII_DIRECTOR_CHANGE"
FORM_VI = "FORM_VI_OFFICE_CHANGE"
FORM_VIII = "FORM_VIII_SPECIAL_RESOLUTION"
FORM_XVIII = "FORM_XVIII_CHARGE_REGISTRATION"
FORM_XIX = "FORM_XIX_CHARGE_MODIFICATION"
FORM_XXVIII = "FORM_XXVIII_CHARGE_SATISFACTION"
FORM_IV = "FORM_IV_CAPITAL_INCREASE_NOTICE"
FORM_XV = "FORM_XV_ALLOTMENT_RETURN"
FORM_XVII = "FORM_XVII_TRANSFER_INSTRUMENT"
RJSC_CERTIFICATE = "RJSC_CERTIFICATE_OF_INCORPORATION"
DIRECTOR_CONSENT = "DIRECTOR_CONSENT_IN_WRITING"
INSOLVENCY_ORDER = "INSOLVENCY_COURT_ORDER"
PENALTY_NOTICE = "PENALTY_NOTICE_FROM_REGISTRAR"

# ═════════════════════════════════════════════════════════════════════
# EVIDENCE MAPPINGS — historical rule evidence map; all rules require current independent approval
# ═════════════════════════════════════════════════════════════════════

EVIDENCE_REGISTRY: dict[str, EvidenceMapping] = {
    "AGM-001": EvidenceMapping("AGM-001",
        (AGM_MINUTES, RJSC_FILING_ACK),
        (RJSC_FILING_ACK,),  # absence of AGM filing
        "prima_facie", "S89"),
    "AGM-002": EvidenceMapping("AGM-002",
        (AGM_MINUTES, RJSC_FILING_ACK),
        (RJSC_FILING_ACK,),
        "prima_facie", "S89"),
    "AGM-003": EvidenceMapping("AGM-003",
        (AGM_MINUTES, "NOTICE_SENT_PROOF"),
        ("NOTICE_DEFECTIVE",),
        "documentary", "S85"),
    "AGM-004": EvidenceMapping("AGM-004",
        ("NOTICE_SENT_PROOF", AGM_MINUTES),
        ("NO_NOTICE_SENT",),
        "documentary", "S85"),
    "AGM-005": EvidenceMapping("AGM-005",
        (AGM_MINUTES, "ATTENDANCE_REGISTER"),
        ("INSUFFICIENT_QUORUM",),
        "documentary", "S85(2)(b)"),
    "AGM-006": EvidenceMapping("AGM-006",
        (AGM_MINUTES,),
        ("MINUTES_MISSING",),
        "prima_facie", "S89"),
    "AGM-007": EvidenceMapping("AGM-007",
        (AGM_MINUTES, "ADJOURNMENT_NOTICE", "ARTICLES_OF_ASSOCIATION"),
        ("ADJOURNMENT_NOTICE_REQUIRES_REVIEW",),
        "documentary", "S85_AND_ARTICLES"),

    "REG-001": EvidenceMapping("REG-001",
        (REGISTER_ENTRY,),
        ("REGISTER_STATUS_REVIEW_REQUIRED",),
        "documentary", "UNRESOLVED"),
    "REG-002": EvidenceMapping("REG-002",
        ("REGISTER_OF_MEMBERS_ENTRY", "REGISTER_OF_CHARGES_ENTRY", AGM_MINUTES,
         "BOARD_MINUTES_SIGNED_BY_CHAIRMAN"),
        ("MEMBERS_REGISTER_VERIFIED_ABSENT", "CHARGES_REGISTER_VERIFIED_ABSENT",
         "AGM_MINUTES_VERIFIED_ABSENT", "BOARD_MINUTES_VERIFIED_ABSENT"),
        "documentary", "S34/S89/S174"),
    "REG-003": EvidenceMapping("REG-003",
        (REGISTER_ENTRY, "BOARD_RESOLUTION_ON_LOCATION", "RJSC_NOTICE_ACK"),
        ("REGISTER_LOCATION_REQUIRES_NOTICE_REVIEW",),
        "documentary", "UNRESOLVED"),

    "OFF-001": EvidenceMapping("OFF-001",
        (FORM_VI, RJSC_FILING_ACK),
        ("OFFICE_CHANGE_NOT_FILED",),
        "documentary", "S77"),

    "DIR-001": EvidenceMapping("DIR-001",
        (FORM_XII, RJSC_FILING_ACK),
        ("APPOINTMENT_NOT_FILED",),
        "documentary", "S115"),
    "DIR-002": EvidenceMapping("DIR-002",
        (FORM_XII, RJSC_FILING_ACK),
        ("DEPARTURE_NOT_FILED",),
        "documentary", "S115"),
    "DIR-003": EvidenceMapping("DIR-003",
        (FORM_XII, RJSC_FILING_ACK),
        ("FILING_OVERDUE_1_YEAR",),
        "documentary", "S115"),
    "DIR-004": EvidenceMapping("DIR-004",
        (FORM_XII, REGISTER_ENTRY),
        ("DEPARTED_DIRECTOR_STILL_ACTIVE",),
        "prima_facie", "S115"),
    "DIR-007": EvidenceMapping("DIR-007",
        (DIRECTOR_CONSENT, RJSC_FILING_ACK),
        ("CONSENT_NOT_FILED",),
        "documentary", "S92"),
    "DIR-005": EvidenceMapping("DIR-005",
        ("DIRECTOR_INTEREST_DISCLOSURE", BOARD_MEETING_MINUTES, "CONTRACT_OR_ARRANGEMENT"),
        ("DIRECTOR_INTEREST_NOT_DISCLOSED",),
        "documentary", "S130"),
    "DIR-008": EvidenceMapping("DIR-008",
        ("OFFICE_OF_PROFIT_APPOINTMENT", BOARD_RESOLUTION, "GENERAL_MEETING_CONSENT"),
        ("OFFICE_OF_PROFIT_REQUIRES_REVIEW",),
        "documentary", "S104"),
    "DIR-010": EvidenceMapping("DIR-010",
        ("MD_APPOINTMENT_LETTER", "MD_REAPPOINTMENT_RESOLUTION"),
        ("MD_TERM_REQUIRES_REVIEW",),
        "documentary", "S110"),

    "CAP-001": EvidenceMapping("CAP-001",
        (BOARD_RESOLUTION, RJSC_FILING_ACK),
        ("CAPITAL_CHANGE_WITHOUT_RESOLUTION",),
        "documentary", "S53"),
    "CAP-002": EvidenceMapping("CAP-002",
        (FORM_XVIII, RJSC_FILING_ACK),
        ("CHARGE_NOT_REGISTERED",),
        "conclusive", "S159"),
    "CAP-003": EvidenceMapping("CAP-003",
        (COURT_ORDER, BOARD_RESOLUTION),
        ("CAPITAL_REDUCTION_WITHOUT_COURT",),
        "conclusive", "S59"),
    "CHG-001": EvidenceMapping("CHG-001",
        (
            FORM_XXVIII,
            RJSC_FILING_ACK,
            "CHARGE_INSTRUMENT",
            "S159_REGISTRABILITY_EVIDENCE",
            "SATISFACTION_EVIDENCE",
            "RJSC_FILING_STATUS_EVIDENCE",
        ),
        ("CHARGE_SATISFACTION_NOT_FILED",),
        "documentary", "S172_READ_WITH_S159"),
    "CAP-004": EvidenceMapping("CAP-004",
        (FORM_VIII, RJSC_FILING_ACK),
        ("SPECIAL_RESOLUTION_NOT_FILED",),
        "documentary", "S88(1)"),

    "STR-001": EvidenceMapping("STR-001",
        (BOARD_RESOLUTION, RJSC_FILING_ACK, RJSC_CERTIFICATE),
        ("NAME_CHANGE_NOT_FILED",),
        "conclusive", "S11"),
    "STR-002": EvidenceMapping("STR-002",
        (BOARD_RESOLUTION, COURT_ORDER, RJSC_FILING_ACK),
        ("OBJECT_CHANGE_NOT_FILED",),
        "documentary", "S12"),
    "STR-003": EvidenceMapping("STR-003",
        (BOARD_RESOLUTION, RJSC_FILING_ACK),
        ("AOA_ALTERATION_NOT_FILED",),
        "documentary", "S20"),

    "ACC-001": EvidenceMapping("ACC-001",
        (AUDITED_ACCOUNTS, AGM_MINUTES),
        ("FINANCIAL_STATEMENTS_NOT_PRESENTED",),
        "documentary", "S183"),
    "ACC-002": EvidenceMapping("ACC-002",
        (AUDITED_ACCOUNTS, RJSC_FILING_ACK),
        ("BALANCE_SHEET_NOT_FILED",),
        "documentary", "S190"),
    "ACC-003": EvidenceMapping("ACC-003",
        ("BOOKS_OF_ACCOUNT",),
        ("BOOKS_NOT_MAINTAINED",),
        "documentary", "S181"),

    "BOD-001": EvidenceMapping("BOD-001",
        ("BOARD_MEETING_HISTORY", BOARD_MEETING_MINUTES),
        ("INCOMPLETE_BOARD_MEETING_HISTORY",),
        "documentary", "S96"),
    "BOD-002": EvidenceMapping("BOD-002",
        ("BOARD_MEETING_NOTICE",),
        ("NOTICE_NOT_GIVEN",),
        "documentary", "S95"),
    "BOD-003": EvidenceMapping("BOD-003",
        ("BOARD_MEETING_MINUTES",),
        ("MINUTES_NOT_PREPARED",),
        "prima_facie", "S89"),

    "INC-001": EvidenceMapping("INC-001",
        (RJSC_CERTIFICATE, RJSC_FILING_ACK),
        ("MOA_AOA_NOT_FILED",),
        "conclusive", "S23"),
    "INC-003": EvidenceMapping("INC-003",
        (REGISTER_ENTRY, FORM_XII),
        ("MINIMUM_DIRECTORS_NOT_MET",),
        "documentary", "S90(2)"),
    "INC-004": EvidenceMapping("INC-004",
        (REGISTER_ENTRY, FORM_IV),
        ("PAID_UP_AUTHORIZED_CAPITAL_MISMATCH",),
        "documentary", "S56"),
    "INC-007": EvidenceMapping("INC-007",
        ("VERIFIED_PUBLIC_COMPANY_TYPE_RECORD", "PROSPECTUS_COPY_AND_ISSUE_RECORD", "SECTION_150_APPLICABILITY_REVIEW", "COMMENCEMENT_DECLARATION", RJSC_FILING_ACK),
        ("RJSC_CERTIFIED_SEARCH_RESULT_FOR_SECTION_150_FILING",),
        "documentary", "S150"),

    "MEM-001": EvidenceMapping("MEM-001",
        (REGISTER_ENTRY, "BUSINESS_ACTIVITY_PROOF", "MEMBER_SPECIFIC_KNOWLEDGE_EVIDENCE"),
        ("MEMBERSHIP_BELOW_MINIMUM", "BUSINESS_OVER_SIX_MONTHS", "MEMBER_REMAINED_AND_KNEW"),
        "documentary", "S222"),

    "TR-001": EvidenceMapping("TR-001",
        (FORM_XVII, "STAMP_DUTY_CERTIFICATE"),
        ("NO_TRANSFER_INSTRUMENT",),
        "documentary", "S108"),

    "ESC-001": EvidenceMapping("ESC-001",
        ("STRIKE_OFF_NOTICE", RJSC_FILING_ACK, "FILING_HISTORY", "RJSC_STATUS_CERTIFICATE"),
        ("STRIKE_OFF_STATUS_REQUIRES_REVIEW",),
        "documentary", "S304"),
    "ESC-002": EvidenceMapping("ESC-002",
        ("STRIKE_OFF_NOTICE", "FILING_HISTORY", "NOTICE_SERVICE_PROOF", "RJSC_STATUS_CERTIFICATE"),
        ("STRIKE_OFF_IMMINENT_REQUIRES_REVIEW",),
        "documentary", "S304"),

    "DEF-001": EvidenceMapping("DEF-001",
        (INSOLVENCY_ORDER, "COURT_FINDING_OF_UNSOUND_MIND"),
        ("DIRECTOR_DISQUALIFIED",),
        "conclusive", "S94"),
    "DEF-002": EvidenceMapping("DEF-002",
        (PENALTY_NOTICE,),
        ("PENALTY_NOTICES_UNRESOLVED",),
        "documentary", "S397"),
}