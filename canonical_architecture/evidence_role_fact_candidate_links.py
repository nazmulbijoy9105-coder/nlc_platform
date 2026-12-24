"""Rule-specific evidence-role to fact candidate links.

These links close structural mapping gaps only. They are not rule-owner approvals,
legal conclusions, or permission to score. Every entry retains a rationale and
must remain pending review until its exact statutory proof purpose is checked.
"""
from __future__ import annotations

from typing import Any

# Key: (canonical rule ID, evidence role). Values are candidate fact keys and
# an explanation of the intended information relationship.
EVIDENCE_ROLE_FACT_CANDIDATE_LINKS: dict[tuple[str, str], dict[str, Any]] = {
    ("AGM-007", "ARTICLES_OF_ASSOCIATION"): {
        "fact_keys": ["articles_version_at_meeting"],
        "rationale": "Candidate evidence for the Articles version operative at the adjourned meeting; confirm the version and any notice/adjournment clause before legal reliance.",
    },
    ("CAP-003", "COURT_ORDER"): {
        "fact_keys": ["capital_reduction_court_order_obtained"],
        "rationale": "Candidate evidence for whether a court order was obtained in the capital-reduction process; authenticate the order and its operative terms.",
    },
    ("DIR-008", "GENERAL_MEETING_CONSENT"): {
        "fact_keys": ["company_consent_given"],
        "rationale": "Candidate evidence for the recorded consent fact; verify the consenting body, resolution, date, scope and legal sufficiency before reliance.",
    },
    ("INC-007", "COMMENCEMENT_DECLARATION"): {
        "fact_keys": ["declaration_filed"],
        "rationale": "Candidate evidence for the declaration-filing fact; verify issuer, filing identity, acceptance status and operative date.",
    },
    ("REG-003", "REGISTER_ENTRY"): {
        "fact_keys": ["register_at_approved_location"],
        "rationale": "Candidate evidence for the location-status fact; reconcile the register, registered office and any valid notification or approval.",
    },
    ("ACC-002", "RJSC_FILING_ACK"): {
        "fact_keys": ["financial_statements_filed", "agm_held"],
        "rationale": "Filing status is the assessed fact; AGM occurrence supplies the reporting-period trigger. Verify filing acceptance and statutory timing separately.",
    },
    ("ACC-002", "BALANCE_SHEET_NOT_FILED"): {
        "fact_keys": ["financial_statements_filed"],
        "rationale": "Negative filing status maps to the structured financial-statements filing fact; non-production is not verified absence.",
    },
    ("AGM-003", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["agm_scheduled", "notice_sent_date", "agm_date", "short_notice_consent_obtained", "short_notice_consent_verified", "short_notice_consent_evidence_ref"],
        "rationale": "Notice-period assessment depends on scheduled/actual meeting dates, service date and any verified short-notice consent.",
    },
    ("AGM-004", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["agm_scheduled", "agm_scheduled_date", "notice_sent_date", "short_notice_consent_obtained", "short_notice_consent_verified", "short_notice_consent_evidence_ref"],
        "rationale": "Notice existence and timing are represented by meeting schedule, notice service date and any verified short-notice consent.",
    },
    ("AR-004", "SCHEDULE_X_FILED_COPY"): {
        "fact_keys": [
            "annual_return_filed",
            "annual_return_content_complete",
            "annual_return_signatory_certification_present",
            "private_company_public_invitation_certificate_attached",
            "annual_return_disclosed_member_count",
            "private_company_excess_members_exclusion_certificate_attached",
        ],
        "rationale": "All Schedule X content assertions must be extracted from the same filed-return copy and tied to the same RJSC filing reference. The excess-member certificate is required only where the return discloses more than fifty members. These are candidate fact links, not legal approval.",
    },
    ("AUD-001", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["first_auditor_appointed", "incorporation_date"],
        "rationale": "First auditor appointment status and incorporation date establish the event and one-calendar-month timing inputs; appointment date must be captured in the typed workflow where applicable.",
    },
    ("BOD-002", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["board_meeting_held", "board_meeting_notice_given"],
        "rationale": "Board meeting occurrence and notice-given status are the core facts for the notice assessment.",
    },
    ("BOD-003", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["board_meeting_held", "board_minutes_prepared"],
        "rationale": "The record-keeping assessment depends on meeting occurrence and minutes preparation status.",
    },
    ("CAP-001", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["capital_increase", "capital_increase_event_verified", "capital_increase_date", "capital_increase_resolution", "articles_authority_evidence_ref", "shareholder_resolution_evidence_ref"],
        "rationale": "Authority review needs the capital event, event date, resolution status and Articles/shareholder authority references.",
    },
    ("CAP-002", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["charge_created", "charge_creation_date", "creation_date_evidence_ref", "registrability_evidence_ref", "form_xviii_filing_evidence_ref", "form_xviii_filed_date", "registrar_extension_evidence_ref"],
        "rationale": "Charge filing timing depends on creation date, registrability, Form XVIII filing and any Registrar extension reference.",
    },
    ("CHG-001", "FORM_XXVIII"): {
        "fact_keys": ["charges", "satisfaction_evidence_ref", "satisfaction_filing_evidence_ref", "satisfaction_filed_date"],
        "rationale": "Form XXVIII status is a charge-level satisfaction filing fact; link to the typed charge event and satisfaction filing details.",
    },
    ("CHG-001", "S159_REGISTRABILITY_EVIDENCE"): {
        "fact_keys": ["charges", "registrability_evidence_ref"],
        "rationale": "Section 159 registrability is a charge-event attribute and must be established before applying the satisfaction filing rule.",
    },
    ("CHG-001", "SATISFACTION_EVIDENCE"): {
        "fact_keys": ["charges", "satisfaction_evidence_ref", "satisfaction_filing_evidence_ref", "satisfaction_filed_date"],
        "rationale": "Satisfaction status, date and filing reference belong to the typed charge-event record.",
    },
    ("CHG-001", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["charges", "registrability_evidence_ref", "satisfaction_evidence_ref", "satisfaction_filing_evidence_ref", "satisfaction_filed_date", "registrar_extension_evidence_ref"],
        "rationale": "Composite charge assessment requires the event, registrability, satisfaction, filing and extension information; each element remains separately verifiable.",
    },
    ("DEF-001", "INSOLVENCY_ORDER"): {
        "fact_keys": ["disqualification_grounds", "director_name", "authority", "effective_date", "continuing_status"],
        "rationale": "An insolvency-based disqualification requires a director-specific ground, issuing authority, operative date and current status.",
    },
    ("DEF-001", "COURT_FINDING_OF_UNSOUND_MIND"): {
        "fact_keys": ["disqualification_grounds", "director_name", "evidence_ref", "authority", "effective_date", "continuing_status"],
        "rationale": "A court finding must be bound to the affected director, order reference, issuing court, effective date and continuing status.",
    },
    ("DEF-001", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["any_director_disqualified", "disqualification_grounds", "director_name", "evidence_ref", "authority", "effective_date", "continuing_status"],
        "rationale": "The structured disqualification-ground record is the source of individual ground, person, authority, effective date and current status.",
    },
    ("DIR-001", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["director_appointed", "directors_verified", "director_changes", "appointment_date", "appointment_delay_days"],
        "rationale": "Appointment filing assessment requires the appointment event, verified director register, appointment date and elapsed filing period.",
    },
    ("DIR-002", "RJSC_FILING_ACK"): {
        "fact_keys": ["director_departed", "director_changes", "departure_date", "departure_delay_days"],
        "rationale": "Departure filing status must be tied to the departure event, date and elapsed filing period; the RJSC acknowledgement verifies receipt/status.",
    },
    ("DIR-002", "DEPARTURE_NOT_FILED"): {
        "fact_keys": ["director_departed", "director_changes", "departure_date", "departure_delay_days"],
        "rationale": "The negative filing candidate maps to the departure event and date; only an authenticated RJSC status can establish filing absence.",
    },
    ("DIR-003", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["director_change_unfiled_over_1_year", "director_changes", "form_xii_filed", "form_xii_status_verified", "form_xii_evidence_ref", "form_xii_verified_at", "form_xii_verified_by", "appointment_delay_days", "departure_delay_days"],
        "rationale": "The internal 365-day escalation uses director-change events and Form XII status; it is not itself a statutory deadline or legal conclusion.",
    },
    ("DIR-005", "DIRECTOR_INTEREST_DISCLOSURE"): {
        "fact_keys": ["register_of_directors_interests"],
        "rationale": "Disclosure evidence is recorded against the structured register of directors' interests; contract-level details remain a domain extension if required.",
    },
    ("DIR-005", "BOARD_MEETING_MINUTES"): {
        "fact_keys": ["register_of_directors_interests"],
        "rationale": "Board minute information is a candidate corroborating source for the register entry and must be matched to the relevant director/transaction.",
    },
    ("DIR-005", "CONTRACT_OR_ARRANGEMENT"): {
        "fact_keys": ["register_of_directors_interests"],
        "rationale": "The register entry is the current fact inventory anchor; transaction-level contract identity and interest details remain a specific schema gap.",
    },
    ("DIR-005", "DIRECTOR_INTEREST_NOT_DISCLOSED"): {
        "fact_keys": ["register_of_directors_interests"],
        "rationale": "The negative disclosure candidate maps to the register fact but cannot establish absence without a verified completeness/search basis.",
    },
    ("DIR-010", "MD_TERM_REQUIRES_REVIEW"): {
        "fact_keys": ["managing_director_appointed", "managing_director_appointment_date"],
        "rationale": "The five-year management appointment review requires appointment status and commencement date; legal exceptions remain unresolved.",
    },
    ("ESC-001", "FILING_HISTORY"): {
        "fact_keys": ["last_agm_date", "unfiled_returns_count", "active_red_flags", "active_yellow_flags"],
        "rationale": "The strike-off process review uses filing history and existing risk flags as triage inputs, not proof of a Registrar action.",
    },
    ("ESC-001", "STRIKE_OFF_STATUS_REQUIRES_REVIEW"): {
        "fact_keys": ["last_agm_date", "unfiled_returns_count", "active_red_flags", "active_yellow_flags"],
        "rationale": "This role is a review trigger only; actual strike-off status requires a separately authenticated Registrar notice/status source.",
    },
    ("ESC-002", "FILING_HISTORY"): {
        "fact_keys": ["rjsc_strike_off_notice_date", "on_rjsc_strike_off_list", "rjsc_status", "last_rjsc_compliance_date", "unfiled_returns_count"],
        "rationale": "The filing history role maps to the existing RJSC status, notice, list and compliance-date fields.",
    },
    ("ESC-002", "STRIKE_OFF_IMMINENT_REQUIRES_REVIEW"): {
        "fact_keys": ["rjsc_strike_off_notice_date", "on_rjsc_strike_off_list", "rjsc_status", "last_rjsc_compliance_date", "unfiled_returns_count"],
        "rationale": "The status review must be bound to Registrar notice, list status and current RJSC status, with authenticated source provenance.",
    },
    ("INC-003", "MINIMUM_DIRECTORS_NOT_MET"): {
        "fact_keys": ["directors_verified", "company_type", "current_director_count", "is_private_subsidiary_of_public_company"],
        "rationale": "Minimum director count depends on verified company classification, subsidiary status and current verified director count.",
    },
    ("INC-004", "FORM_IV"): {
        "fact_keys": ["shares_allotted", "paid_up_capital_bdt", "authorized_capital_bdt"],
        "rationale": "Form IV and capital comparison are tied to allotment status and paid-up/authorised capital facts; filing status must be independently verified.",
    },
    ("MEM-001", "MEMBERSHIP_BELOW_MINIMUM"): {
        "fact_keys": ["is_active", "member_count"],
        "rationale": "The member-count assessment requires current membership and company active status; the applicable statutory minimum/company type still needs validation.",
    },
    ("REG-003", "BOARD_RESOLUTION_ON_LOCATION"): {
        "fact_keys": ["is_active", "register_location", "alternative_location_notified"],
        "rationale": "Alternative register location assessment requires the current location and whether the prescribed notice/approval process was completed.",
    },
    ("STR-001", "BOARD_RESOLUTION"): {
        "fact_keys": ["name_change", "name_change_pending", "name_change_date"],
        "rationale": "Name-change approval information is represented by the change status, pending status and event date.",
    },
    ("STR-002", "BOARD_RESOLUTION"): {
        "fact_keys": ["object_clause_change", "object_clause_change_pending", "object_clause_change_date"],
        "rationale": "Object-clause change review requires the event, pending status and date; court/Registrar steps are separate.",
    },
    ("STR-002", "COURT_ORDER"): {
        "fact_keys": ["object_clause_change", "object_clause_change_pending", "object_clause_change_date"],
        "rationale": "The current fact inventory does not have a dedicated order field; this is only a candidate link and requires adding order identity, operative terms and appeal/stay status.",
    },
    ("STR-003", "BOARD_RESOLUTION"): {
        "fact_keys": ["aoa_alteration", "aoa_alteration_pending", "aoa_alteration_date"],
        "rationale": "Articles alteration review requires the alteration event, pending status and date; resolution and filing details need separate validation.",
    },
    ("TAX-002", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["vat_registered", "annual_turnover_bdt"],
        "rationale": "VAT/turnover-tax status screening uses VAT registration and turnover facts; threshold, period, exclusions and current amendments require rule-specific legal validation.",
    },
    ("TR-001", "FORM_XVII"): {
        "fact_keys": ["share_transfer", "share_transfers", "instrument_recorded", "form_117_filed", "instrument_evidence_ref"],
        "rationale": "Form XVII is a candidate transfer registration/record fact and is tied to the transfer event and instrument status; confirm current form identity and legal requirement.",
    },
    ("TR-003", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["share_transfers", "board_approved", "aoa_transfer_restriction", "articles_clause_evidence_ref"],
        "rationale": "Transfer restriction assessment requires the transfer event, board approval, applicable Articles restriction and source reference to the operative clause.",
    },
    ("TR-005", "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"): {
        "fact_keys": ["share_transfers", "transfer_registered", "aoa_transfer_restriction", "board_approved", "articles_clause_evidence_ref"],
        "rationale": "Potential registration contrary to an Articles restriction requires the transfer, registration status, restriction and approval facts; legal consequence remains review-only.",
    },
}
