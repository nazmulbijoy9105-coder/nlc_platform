"""Create authoritative 85-rule registry and persisted legal mapping contracts.

Revision ID: 0149_authoritative_rule_registry
Revises: 0149_sync_canonical_rule_definitions

The migration imports only already-recorded source hashes and candidate locators.
It does not authenticate source bytes, confirm a provision, set an operative
interval, approve a proposition, or authorize scoring.
"""
from __future__ import annotations

import hashlib
import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0149_authoritative_rule_registry"
down_revision = "0149_sync_canonical_rule_definitions"
branch_labels = None
depends_on = None

_EXPECTED_RULES = [
  {
    "rule_id": "ACC-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "183"
    ],
    "required_facts": [
      "agm_held",
      "financial_statements_presented"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "AUDITED_ACCOUNTS",
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS",
      "FINANCIAL_STATEMENTS_NOT_PRESENTED"
    ],
    "recorded_statutory_basis": "Section 183, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "ACC-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "190"
    ],
    "required_facts": [
      "agm_held",
      "financial_statements_filed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "AUDITED_ACCOUNTS",
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS",
      "BALANCE_SHEET_NOT_FILED",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 190, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "ACC-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "181"
    ],
    "required_facts": [
      "books_of_account_kept",
      "is_active"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS",
      "BOOKS_NOT_MAINTAINED",
      "BOOKS_OF_ACCOUNT",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER"
    ],
    "recorded_statutory_basis": "Section 181, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "81(1)"
    ],
    "required_facts": [
      "agm_count",
      "agm_history_verified",
      "incorporation_date",
      "is_active"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 81, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "81",
      "81(1)"
    ],
    "required_facts": [
      "agm_count",
      "agm_extension_application_date",
      "agm_extension_evidence_ref",
      "agm_extension_granted_until",
      "agm_held_this_cycle",
      "agm_history_verified",
      "has_held_first_agm",
      "incorporation_date",
      "is_active",
      "last_agm_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 81, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "85(1)(a)"
    ],
    "required_facts": [
      "agm_date",
      "agm_scheduled",
      "notice_sent_date",
      "short_notice_consent_evidence_ref",
      "short_notice_consent_obtained",
      "short_notice_consent_verified"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "NOTICE_DEFECTIVE",
      "NOTICE_SENT_PROOF",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP",
      "WRITTEN_SHORT_NOTICE_CONSENT_AND_AGM_NOTICE_SERVICE_PROOF"
    ],
    "recorded_statutory_basis": "Section 85, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "85(1)(a)"
    ],
    "required_facts": [
      "agm_scheduled",
      "agm_scheduled_date",
      "notice_sent_date",
      "short_notice_consent_evidence_ref",
      "short_notice_consent_obtained",
      "short_notice_consent_verified"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "NOTICE_SENT_PROOF",
      "NO_NOTICE_SENT",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP",
      "WRITTEN_SHORT_NOTICE_CONSENT_AND_AGM_NOTICE_SERVICE_PROOF"
    ],
    "recorded_statutory_basis": "Section 85, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-005",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "85(2)(b)"
    ],
    "required_facts": [
      "agm_attendance_evidence_ref",
      "agm_attendance_verified",
      "agm_held",
      "agm_held_this_cycle",
      "agm_quorum_basis_verified",
      "agm_quorum_evidence_ref",
      "agm_quorum_required",
      "company_type",
      "member_count",
      "members_present_at_agm",
      "quorum_required"
    ],
    "entity_types": [
      "PRIVATE_LIMITED",
      "PUBLIC_LIMITED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "ATTENDANCE_REGISTER",
      "INSUFFICIENT_QUORUM",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 89, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-006",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "89"
    ],
    "required_facts": [
      "agm_held",
      "agm_minutes_prepared"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "MINUTES_MISSING"
    ],
    "recorded_statutory_basis": "Section 89, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AGM-007",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "85(1)(a)"
    ],
    "required_facts": [
      "agm_adjourned_without_notice"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "ADJOURNMENT_NOTICE",
      "ADJOURNMENT_NOTICE_REQUIRES_REVIEW",
      "AGM_MINUTES",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "ARTICLES_OF_ASSOCIATION"
    ],
    "recorded_statutory_basis": "Section 130, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AR-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "36"
    ],
    "required_facts": [
      "annual_return_filed",
      "last_agm_date",
      "unfiled_returns_count"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 36 (Schedule X), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AR-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "36"
    ],
    "required_facts": [
      "last_return_filed_year",
      "unfiled_returns_count"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 36 and Schedule X (annual-return duty); Section 346 is a separate Registrar strike-off process"
  },
  {
    "rule_id": "AR-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "36"
    ],
    "required_facts": [
      "last_return_filed_year",
      "unfiled_returns_count"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 36 and Schedule X (annual-return duty); Section 346 requires separate Registrar grounds and notice steps"
  },
  {
    "rule_id": "AR-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "36"
    ],
    "required_facts": [
      "annual_return_content_complete",
      "annual_return_filed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 36, Schedule X, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AUD-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "210(6)"
    ],
    "required_facts": [
      "first_auditor_appointed",
      "incorporation_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "FIRST_AUDITOR_BOARD_RESOLUTION_AND_AUDITOR_WRITTEN_CONSENT",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
    ],
    "recorded_statutory_basis": "Section 210(6), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AUD-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "183"
    ],
    "required_facts": [
      "agm_held",
      "audit_complete",
      "last_agm_date",
      "last_audit_signed_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"
    ],
    "recorded_statutory_basis": "Section 183, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AUD-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "151",
      "210",
      "183"
    ],
    "required_facts": [
      "agm_held",
      "audit_complete",
      "audit_completion_evidence_ref",
      "audit_completion_verified"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"
    ],
    "recorded_statutory_basis": "Sections 151, 210, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AUD-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "210(2)",
      "210(3)"
    ],
    "required_facts": [
      "agm_held",
      "auditor_reappointed_at_agm"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"
    ],
    "recorded_statutory_basis": "Section 210(2), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "AUD-005",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "210(3)"
    ],
    "required_facts": [
      "agm_held_this_cycle",
      "auditor_reappointed_at_agm"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS"
    ],
    "recorded_statutory_basis": "Section 210(3), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "BNK-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "241",
      "244"
    ],
    "required_facts": [
      "winding_up_petition_filed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CERTIFIED_COURT_OR_REGULATOR_ORDER"
    ],
    "recorded_statutory_basis": "Companies Act 1994 (Bangladesh), Part V, sections 241–244"
  },
  {
    "rule_id": "BNK-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "255",
      "255(8A)"
    ],
    "required_facts": [
      "liquidator_appointed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"
    ],
    "recorded_statutory_basis": "Companies Act 1994 (Bangladesh), Part V; section 255 for court-appointed Official Liquidators; route-specific provision requires review"
  },
  {
    "rule_id": "BNK-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "241",
      "246"
    ],
    "required_facts": [
      "court_ordered_winding_up"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CERTIFIED_COURT_OR_REGULATOR_ORDER"
    ],
    "recorded_statutory_basis": "Companies Act 1994 (Bangladesh), Part V, sections 241–246"
  },
  {
    "rule_id": "BOD-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "96"
    ],
    "required_facts": [
      "is_active",
      "last_board_meeting_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_MEETING_HISTORY",
      "BOARD_MEETING_MINUTES",
      "INCOMPLETE_BOARD_MEETING_HISTORY",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 96, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "BOD-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "95"
    ],
    "required_facts": [
      "board_meeting_held",
      "board_meeting_notice_given"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_MEETING_MINUTES_ATTENDANCE_AND_BOARD_CALENDAR",
      "BOARD_MEETING_NOTICE",
      "BOARD_MEETING_NOTICE_AND_DISPATCH_SERVICE_LOG",
      "NOTICE_NOT_GIVEN",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
    ],
    "recorded_statutory_basis": "Section 95, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "BOD-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "89"
    ],
    "required_facts": [
      "board_meeting_held",
      "board_minutes_prepared"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_MEETING_MINUTES",
      "BOARD_MEETING_MINUTES_ATTENDANCE_AND_BOARD_CALENDAR",
      "BOARD_MINUTE_BOOK_SIGNED_MINUTES",
      "MINUTES_NOT_PREPARED",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
    ],
    "recorded_statutory_basis": "Section 89, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "BSEC-001",
    "source_reference": "https://sec.gov.bd/storage/laws/Gazette_Notification_on_Financial_Reporting_and_Disclosure_08.08.2018.pdf",
    "source_hash": "72ae5382fa965d5515a880727f56c9f06811bce8bebc30669cb8794abdf96ab9",
    "source_bytes": 193669,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "4(1)–(3)"
    ],
    "required_facts": [
      "bsec_listed",
      "bsec_quarterly_report_filed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"
    ],
    "recorded_statutory_basis": "BSEC Corporate Governance Code 2023, Para 8"
  },
  {
    "rule_id": "BSEC-002",
    "source_reference": "https://www.dpp.gov.bd/upload_file/gazettes/26317_79581.pdf",
    "source_hash": "d57cc282ab771c1caa34883a8ebe737ac98ff66c06608fd44a03c766a2ed5ed4",
    "source_bytes": 287607,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "9(1)–(3)",
      "1(5)(xxvii)"
    ],
    "required_facts": [
      "bsec_listed",
      "cg_certificate_obtained"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"
    ],
    "recorded_statutory_basis": "BSEC Corporate Governance Code 2023, Para 5"
  },
  {
    "rule_id": "BSEC-003",
    "source_reference": "https://www.dpp.gov.bd/upload_file/gazettes/26317_79581.pdf",
    "source_hash": "d57cc282ab771c1caa34883a8ebe737ac98ff66c06608fd44a03c766a2ed5ed4",
    "source_bytes": 287607,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "1(1)",
      "1(2)(a)–(e)"
    ],
    "required_facts": [
      "board_independent_director",
      "bsec_listed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"
    ],
    "recorded_statutory_basis": "BSEC Corporate Governance Code 2023, Para 5"
  },
  {
    "rule_id": "BSEC-004",
    "source_reference": "https://www.dpp.gov.bd/upload_file/gazettes/26317_79581.pdf",
    "source_hash": "d57cc282ab771c1caa34883a8ebe737ac98ff66c06608fd44a03c766a2ed5ed4",
    "source_bytes": 287607,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "4(i)",
      "5(1)(a)",
      "5(2)(a)–(f)"
    ],
    "required_facts": [
      "audit_committee_established",
      "bsec_listed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BSEC_FILING_CERTIFICATE_OR_GOVERNANCE_RECORD"
    ],
    "recorded_statutory_basis": "Foreign Exchange Regulation Act 1947 (Bangladesh)"
  },
  {
    "rule_id": "CAP-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "53",
      "54",
      "56"
    ],
    "required_facts": [
      "articles_authority_evidence_ref",
      "capital_increase",
      "capital_increase_date",
      "capital_increase_event_verified",
      "capital_increase_resolution",
      "shareholder_resolution_evidence_ref"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION",
      "CAPITAL_CHANGE_WITHOUT_RESOLUTION",
      "CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS",
      "RJSC_CERTIFIED_MEMORANDUM_AND_ARTICLES_IN_FORCE_ON_CAPITAL_EVENT_DATE",
      "RJSC_FILING_ACK",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "SHAREHOLDER_RESOLUTION_SIGNED_MINUTES_AND_FORM_VIII_RJSC_ACK"
    ],
    "recorded_statutory_basis": "Sections 53, 54 and 56, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "CAP-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "159(1)"
    ],
    "required_facts": [
      "charge_created",
      "charge_creation_date",
      "creation_date_evidence_ref",
      "form_xviii_filed_date",
      "form_xviii_filing_evidence_ref",
      "registrability_evidence_ref",
      "registrar_extension_evidence_ref"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII",
      "CHARGE_NOT_REGISTERED",
      "COURT_ORDER_EXTENDING_CHARGE_REGISTRATION_PERIOD",
      "FORM_XVIII",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
    ],
    "recorded_statutory_basis": "Section 159(1), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "CAP-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "59",
      "60"
    ],
    "required_facts": [
      "capital_reduction",
      "capital_reduction_court_order_obtained",
      "capital_reduction_pending"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION",
      "CAPITAL_REDUCTION_WITHOUT_COURT",
      "CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS",
      "CERTIFIED_COURT_OR_REGULATOR_ORDER",
      "COURT_ORDER"
    ],
    "recorded_statutory_basis": "Sections 59-60, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "CAP-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "88",
      "88(1)"
    ],
    "required_facts": [
      "form_viii_filed",
      "special_resolution_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "FORM_VIII",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK",
      "SPECIAL_RESOLUTION_NOT_FILED",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 88, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "CHG-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "172(1)",
      "159"
    ],
    "required_facts": [
      "charges",
      "registrability_evidence_ref",
      "registrar_extension_evidence_ref",
      "satisfaction_evidence_ref",
      "satisfaction_filed_date",
      "satisfaction_filing_evidence_ref"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CHARGE_INSTRUMENT",
      "CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII",
      "CHARGE_SATISFACTION_NOT_FILED",
      "COURT_ORDER_EXTENDING_CHARGE_REGISTRATION_PERIOD",
      "FORM_XXVIII",
      "RJSC_FILING_ACK",
      "RJSC_FILING_STATUS_EVIDENCE",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "S159_REGISTRABILITY_EVIDENCE",
      "SATISFACTION_EVIDENCE"
    ],
    "recorded_statutory_basis": "Section 172(1), read with Section 159, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DEF-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "94",
      "94(1)"
    ],
    "required_facts": [
      "any_director_disqualified",
      "authority",
      "continuing_status",
      "director_name",
      "disqualification_grounds",
      "effective_date",
      "evidence_ref"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "COURT_FINDING_OF_UNSOUND_MIND",
      "DIRECTOR_DISQUALIFICATION_GROUND_SPECIFIC_PRIMARY_RECORD",
      "DIRECTOR_DISQUALIFIED",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "INSOLVENCY_ORDER",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 94, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DEF-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "397"
    ],
    "required_facts": [
      "penalty_notices_received",
      "penalty_notices_resolved"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "PENALTY_NOTICE",
      "PENALTY_NOTICES_UNRESOLVED",
      "REGULATOR_NOTICE_ORDER_AND_PAYMENT_OR_DISPOSAL_PROOF"
    ],
    "recorded_statutory_basis": "Section 397, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "90",
      "115(2)"
    ],
    "required_facts": [
      "appointment_date",
      "appointment_delay_days",
      "director_appointed",
      "director_changes",
      "directors_verified"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "APPOINTMENT_NOT_FILED",
      "DERIVED_STATUTORY_FILING_DELAY_FROM_APPOINTMENT_AND_RJSC_RECEIPT",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "FORM_XII",
      "RJSC_FILING_ACK",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 90, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "93",
      "115(2)"
    ],
    "required_facts": [
      "departure_date",
      "departure_delay_days",
      "director_changes",
      "director_departed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "DEPARTURE_NOT_FILED",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "FORM_XII",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 93, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "115(2)"
    ],
    "required_facts": [
      "appointment_delay_days",
      "departure_delay_days",
      "director_change_unfiled_over_1_year",
      "director_changes",
      "form_xii_evidence_ref",
      "form_xii_filed",
      "form_xii_status_verified",
      "form_xii_verified_at",
      "form_xii_verified_by"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "DERIVED_STATUTORY_FILING_DELAY_FROM_APPOINTMENT_AND_RJSC_RECEIPT",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "FILING_OVERDUE_1_YEAR",
      "FORM_XII",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
    ],
    "recorded_statutory_basis": "Section 115(2), Companies Act 1994 (Bangladesh); 365-day threshold is NLC policy only"
  },
  {
    "rule_id": "DIR-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "109",
      "115"
    ],
    "required_facts": [
      "cessation_date",
      "departed_director_on_register",
      "director_changes",
      "form_xii_filed",
      "legal_review_required"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "COUNSEL_REVIEW_RECORD",
      "DEPARTED_DIRECTOR_STILL_ACTIVE",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "FORM_XII",
      "REGISTER_ENTRY",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"
    ],
    "recorded_statutory_basis": "Section 109, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-005",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "130"
    ],
    "required_facts": [
      "register_of_directors_interests"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_MEETING_MINUTES",
      "COMPANY_STATUTORY_REGISTER_OR_BOOK",
      "CONTRACT_OR_ARRANGEMENT",
      "DIRECTOR_INTEREST_DISCLOSURE",
      "DIRECTOR_INTEREST_NOT_DISCLOSED"
    ],
    "recorded_statutory_basis": "Section 130, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-006",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "130"
    ],
    "required_facts": [
      "register_of_contracts"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "COMPANY_STATUTORY_REGISTER_OR_BOOK"
    ],
    "recorded_statutory_basis": "Section 130, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-007",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "93(2)",
      "92"
    ],
    "required_facts": [
      "RJSC_form_version",
      "appointment_date",
      "consent_evidence_ref",
      "consent_filed",
      "consent_filed_date",
      "consent_verified",
      "consent_verified_at",
      "consent_verified_by",
      "director_appointed",
      "director_changes"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CONSENT_NOT_FILED",
      "DIRECTOR_CONSENT",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 93(2), Companies Act 1994 (Bangladesh); section 92/Form IX mapping requires review"
  },
  {
    "rule_id": "DIR-008",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "195",
      "197",
      "199",
      "104"
    ],
    "required_facts": [
      "director_holds_office_of_profit",
      "director_office_of_profit"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION",
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "GENERAL_MEETING_CONSENT",
      "OFFICE_OF_PROFIT_APPOINTMENT",
      "OFFICE_OF_PROFIT_REQUIRES_REVIEW"
    ],
    "recorded_statutory_basis": "Sections 195 and 197; section 199 where related entities are included, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "DIR-010",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "110"
    ],
    "required_facts": [
      "managing_director_appointed",
      "managing_director_appointment_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "MD_APPOINTMENT_LETTER",
      "MD_REAPPOINTMENT_RESOLUTION",
      "MD_TERM_REQUIRES_REVIEW"
    ],
    "recorded_statutory_basis": "Section 110, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "ESC-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "346"
    ],
    "required_facts": [
      "active_red_flags",
      "active_yellow_flags",
      "last_agm_date",
      "unfiled_returns_count"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "FILING_HISTORY",
      "NLC_ENGINE_AUDIT_TRACE",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK",
      "RJSC_STATUS_CERTIFICATE",
      "STRIKE_OFF_NOTICE",
      "STRIKE_OFF_STATUS_REQUIRES_REVIEW"
    ],
    "recorded_statutory_basis": "Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required"
  },
  {
    "rule_id": "ESC-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "346"
    ],
    "required_facts": [
      "last_rjsc_compliance_date",
      "on_rjsc_strike_off_list",
      "rjsc_status",
      "rjsc_strike_off_notice_date",
      "unfiled_returns_count"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "FILING_HISTORY",
      "NOTICE_SERVICE_PROOF",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_STATUS_CERTIFICATE",
      "STRIKE_OFF_IMMINENT_REQUIRES_REVIEW",
      "STRIKE_OFF_NOTICE"
    ],
    "recorded_statutory_basis": "Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required"
  },
  {
    "rule_id": "ESC-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "81",
      "115",
      "36",
      "346"
    ],
    "required_facts": [
      "active_black_flags",
      "active_red_flags",
      "has_black_override",
      "pre_override_score"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NLC_ENGINE_AUDIT_TRACE"
    ],
    "recorded_statutory_basis": "Sections 81, 115, 36, 346 (aggregate), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "ESC-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "130",
      "286"
    ],
    "required_facts": [
      "voluntary_winding_up"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "WINDING_UP_RESOLUTION_COURT_ORDER_LIQUIDATOR_AND_RJSC_NOTICE"
    ],
    "recorded_statutory_basis": "Section 130, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "ESC-005",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "195",
      "197",
      "199"
    ],
    "required_facts": [
      "investigation_order"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CERTIFIED_COURT_OR_REGULATOR_ORDER"
    ],
    "recorded_statutory_basis": "Sections 195 and 197; section 199 where related entities are included, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "FX-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-218.html",
    "source_hash": "9f46f7b4e8786611b3a1fcfeaffd4dbc443e40b64e00b4b993790d139934de54",
    "source_bytes": 104856,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [],
    "required_facts": [
      "foreign_exchange_violation"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"
    ],
    "recorded_statutory_basis": "Foreign Exchange Regulation Act 1947 (Bangladesh)"
  },
  {
    "rule_id": "INC-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "23"
    ],
    "required_facts": [
      "is_active",
      "moa_aoa_evidence_ref",
      "moa_aoa_filed",
      "moa_aoa_verified",
      "rjsc_registry_search_result"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "MOA_AOA_NOT_FILED",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "RJSC_CERTIFICATE",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 23, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "INC-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "90(2)",
      "90(1)"
    ],
    "required_facts": [
      "company_type",
      "current_director_count",
      "directors_verified",
      "is_private_subsidiary_of_public_company"
    ],
    "entity_types": [
      "PRIVATE"
    ],
    "evidence_types": [
      "DIRECTOR_REGISTER_FORM_XII_CONSENT_AND_BOARD_RESOLUTION",
      "FORM_XII",
      "MINIMUM_DIRECTORS_NOT_MET",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "REGISTER_ENTRY",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 90(2), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "INC-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "53",
      "56"
    ],
    "required_facts": [
      "authorized_capital_bdt",
      "paid_up_capital_bdt",
      "shares_allotted"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS",
      "FORM_IV",
      "PAID_UP_AUTHORIZED_CAPITAL_MISMATCH",
      "REGISTER_ENTRY",
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"
    ],
    "recorded_statutory_basis": "Section 53, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "INC-005",
    "source_reference": "https://www.bb.org.bd/mediaroom/circulars/fepd/mar042018fepd08e.pdf",
    "source_hash": "23dd3f50cfe1ea67747fc933e890f55f0230d8b104dc3e8db63a000ae5eee59f",
    "source_bytes": 100472,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [],
    "required_facts": [
      "encashment_certificate_uploaded",
      "has_foreign_shareholder"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"
    ],
    "recorded_statutory_basis": "GFET-2018 Vol.1, Chapter 9, paragraph 2(A); FE Circular No.10 (21 June 2023); FEID Circular No.01 (27 January 2025) and subsequent applicable circulars"
  },
  {
    "rule_id": "INC-006",
    "source_reference": "https://www.dpp.gov.bd/upload_file/gazettes/50274_17214.pdf",
    "source_hash": "42c32fef5107f89305faf55d4f7b84840bc9c4a1271b49bf521eda5b69e6543c",
    "source_bytes": 457812,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [],
    "required_facts": [
      "bida_registered",
      "remittance_amount_usd"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AD_BANK_ENCASHMENT_CERTIFICATE_BB_REPORTING_OR_BIDA_APPROVAL"
    ],
    "recorded_statutory_basis": "BIDA Guidelines for permission to establish foreign commercial offices and issue work permits in Bangladesh (2023); exact operative clause/version and current amendments require verification"
  },
  {
    "rule_id": "INC-007",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "150(1)"
    ],
    "required_facts": [
      "business_commenced",
      "business_commencement_declaration_evidence_ref",
      "business_commencement_declaration_filed",
      "business_commencement_declaration_verified",
      "company_type",
      "section150_applicability_evidence_ref",
      "section150_applicability_verified",
      "section150_prospectus_issued"
    ],
    "entity_types": [
      "PUBLIC"
    ],
    "evidence_types": [
      "BUSINESS_COMMENCEMENT_DECLARATION_AND_RJSC_FILING",
      "BUSINESS_STARTED_WITHOUT_DECLARATION",
      "COMMENCEMENT_DECLARATION",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 150(1) and (6), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "LBR-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-952.html",
    "source_hash": "b22fa1b57681ff79e11b6efb9edfd8b000c15db23aafd512a92d7179ed5cee07",
    "source_bytes": 2010020,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "35",
      "326(1)",
      "201",
      "354",
      "355"
    ],
    "required_facts": [
      "factory_license_obtained",
      "factory_license_required_by_direction",
      "labour_establishment_category",
      "labour_license_scope_evidence_ref",
      "labour_license_scope_verified",
      "labour_license_scope_verified_at",
      "labour_license_scope_verified_by",
      "labour_license_status_evidence_ref",
      "labour_license_status_verified",
      "labour_license_status_verified_at",
      "labour_license_status_verified_by"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"
    ],
    "recorded_statutory_basis": "Labour Act 2006 (Bangladesh), Section 35"
  },
  {
    "rule_id": "LBR-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-952.html",
    "source_hash": "b22fa1b57681ff79e11b6efb9edfd8b000c15db23aafd512a92d7179ed5cee07",
    "source_bytes": 2010020,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "35",
      "326(1)",
      "201",
      "354",
      "355"
    ],
    "required_facts": [
      "factory_license_expiry",
      "factory_license_obtained",
      "factory_license_required_by_direction",
      "labour_license_scope_evidence_ref",
      "labour_license_scope_verified",
      "labour_license_scope_verified_at",
      "labour_license_scope_verified_by",
      "labour_license_status_evidence_ref",
      "labour_license_status_verified",
      "labour_license_status_verified_at",
      "labour_license_status_verified_by"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"
    ],
    "recorded_statutory_basis": "Labour Act 2006 (Bangladesh), Section 35"
  },
  {
    "rule_id": "LBR-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-952.html",
    "source_hash": "b22fa1b57681ff79e11b6efb9edfd8b000c15db23aafd512a92d7179ed5cee07",
    "source_bytes": 2010020,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "209"
    ],
    "required_facts": [
      "labour_court_order_pending"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "DIFE_LICENCE_INSPECTION_OR_LABOUR_COURT_RECORD"
    ],
    "recorded_statutory_basis": "Labour Act 2006 (Bangladesh), Section 209"
  },
  {
    "rule_id": "MEM-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "222"
    ],
    "required_facts": [
      "is_active",
      "member_count"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "MEMBERSHIP_BELOW_MINIMUM",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "REGISTER_ENTRY"
    ],
    "recorded_statutory_basis": "Section 222, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "OFF-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "77"
    ],
    "required_facts": [
      "form_vi_filed",
      "registered_office_change_date",
      "registered_office_changed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "FORM_VI",
      "OFFICE_CHANGE_NOT_FILED",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 77, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "REG-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "34"
    ],
    "required_facts": [
      "is_active",
      "maintained_registers"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "COMPANY_STATUTORY_REGISTER_OR_BOOK",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "REGISTER_ENTRY",
      "REGISTER_MISSING"
    ],
    "recorded_statutory_basis": "Section 34, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "REG-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "34",
      "89",
      "115",
      "174"
    ],
    "required_facts": [
      "is_active",
      "minutes_book_agm_maintained",
      "register_of_charges_maintained",
      "register_of_members_maintained"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_MINUTES",
      "AGM_MINUTES_VERIFIED_ABSENT",
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "CHARGES_REGISTER_VERIFIED_ABSENT",
      "CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII",
      "COMPANY_STATUTORY_REGISTER_OR_BOOK",
      "MEMBERS_REGISTER_VERIFIED_ABSENT",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "REGISTER_OF_CHARGES_ENTRY",
      "REGISTER_OF_MEMBERS_ENTRY"
    ],
    "recorded_statutory_basis": "Sections 34, 89, 115, 174, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "REG-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "34(2)"
    ],
    "required_facts": [
      "alternative_location_notified",
      "is_active",
      "register_location"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES",
      "BOARD_RESOLUTION_ON_LOCATION",
      "COMPANY_STATUTORY_REGISTER_OR_BOOK",
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "REGISTER_ENTRY",
      "REGISTER_NOT_AT_REGISTERED_OFFICE"
    ],
    "recorded_statutory_basis": "Section 34(2), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "SH-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "151"
    ],
    "required_facts": [
      "form_xv_filed",
      "last_allotment_date"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 151, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "SH-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "158"
    ],
    "required_facts": [
      "last_allotment_date",
      "share_certificates_issued"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF",
      "UNDERLYING_EVENT_RECORD_AND_TIMESTAMP"
    ],
    "recorded_statutory_basis": "Section 158, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "SH-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "56"
    ],
    "required_facts": [
      "capital_increase_date",
      "form_iv_filed"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "CAPITAL_RESOLUTION_RJSC_FILING_AND_REGISTER_OF_MEMBERS",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 56, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "STR-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "20",
      "11",
      "88(1)"
    ],
    "required_facts": [
      "name_change",
      "name_change_date",
      "name_change_pending"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION",
      "NAME_CHANGE_NOT_FILED",
      "RJSC_CERTIFICATE",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 20, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "STR-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "17",
      "12",
      "15",
      "16",
      "88(1)"
    ],
    "required_facts": [
      "object_clause_change",
      "object_clause_change_date",
      "object_clause_change_pending"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION",
      "COURT_ORDER",
      "OBJECT_CHANGE_NOT_FILED",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 17, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "STR-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "18",
      "20",
      "88(1)"
    ],
    "required_facts": [
      "aoa_alteration",
      "aoa_alteration_date",
      "aoa_alteration_pending"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "AOA_ALTERATION_NOT_FILED",
      "BOARD_RESOLUTION",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "RJSC_FILING_ACK"
    ],
    "recorded_statutory_basis": "Section 18, Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "TAX-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1429.html",
    "source_hash": "c32439e8ba7def011bb5bb0f6e3aaf7e62d2e533862cd720eef40341390b2612",
    "source_bytes": 2365142,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "166",
      "261",
      "264"
    ],
    "required_facts": [
      "tin_number",
      "tin_obtained"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"
    ],
    "recorded_statutory_basis": "Income Tax Act 2023 (Bangladesh)"
  },
  {
    "rule_id": "TAX-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1106.html",
    "source_hash": "ed52b161e172f630ad48f168457cc8e208377cb40b034603f3c517604db345ee",
    "source_bytes": 1053982,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "2(48)",
      "2(57)",
      "4",
      "10"
    ],
    "required_facts": [
      "annual_turnover_bdt",
      "vat_registered"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN",
      "ROLLING_12_MONTH_TURNOVER_LEDGER_AUDITED_ACCOUNTS_AND_NBR_VAT_RETURNS",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
    ],
    "recorded_statutory_basis": "VAT and SD Act 2012, sections 2(48), 2(57), 4 and 10; Act 77/2026 and Finance Act 96/2026"
  },
  {
    "rule_id": "TAX-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1429.html",
    "source_hash": "c32439e8ba7def011bb5bb0f6e3aaf7e62d2e533862cd720eef40341390b2612",
    "source_bytes": 2365142,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "75",
      "170(2)",
      "171"
    ],
    "required_facts": [
      "last_tax_return_filed",
      "tax_return_filed_for_current_fy"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"
    ],
    "recorded_statutory_basis": "Income Tax Act 2023, Section 75"
  },
  {
    "rule_id": "TAX-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1429.html",
    "source_hash": "c32439e8ba7def011bb5bb0f6e3aaf7e62d2e533862cd720eef40341390b2612",
    "source_bytes": 2365142,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "74",
      "154",
      "157",
      "87",
      "88"
    ],
    "required_facts": [
      "advance_tax_q1_paid",
      "advance_tax_q2_paid",
      "advance_tax_q3_paid",
      "advance_tax_q4_paid"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NBR_TAXPAYER_CERTIFICATE_RETURN_RECEIPT_OR_CHALLAN"
    ],
    "recorded_statutory_basis": "Income Tax Act 2023, Section 74"
  },
  {
    "rule_id": "TL-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1026.html",
    "source_hash": "e268a2d84222ee969c56899e4a6cef451641849dd36fdaeba344e1572a44633b",
    "source_bytes": 490637,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [],
    "required_facts": [
      "trade_license_obtained"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "TRADE_LICENCE"
    ],
    "recorded_statutory_basis": "Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009"
  },
  {
    "rule_id": "TL-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1026.html",
    "source_hash": "e268a2d84222ee969c56899e4a6cef451641849dd36fdaeba344e1572a44633b",
    "source_bytes": 490637,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [],
    "required_facts": [
      "trade_license_expiry"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "TRADE_LICENCE"
    ],
    "recorded_statutory_basis": "Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009"
  },
  {
    "rule_id": "TR-001",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "38(3)",
      "38(3A)"
    ],
    "required_facts": [
      "form_117_filed",
      "instrument_evidence_ref",
      "instrument_recorded",
      "share_transfer",
      "share_transfers"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "FORM_XVII",
      "NO_TRANSFER_INSTRUMENT",
      "RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK",
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF",
      "STAMP_DUTY_CERTIFICATE"
    ],
    "recorded_statutory_basis": "Section 38(3), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "TR-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-77.html",
    "source_hash": "7c92efa8376f1311128e658f1419fe06a8030e8a3bf5095cac726a2b5e9caf4d",
    "source_bytes": 222423,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [],
    "required_facts": [
      "instrument_category",
      "share_transfers",
      "stamp_duty_applicability_verified",
      "stamp_duty_evidence_ref",
      "stamp_duty_paid"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"
    ],
    "recorded_statutory_basis": "Stamp Act 1899, current Schedule I and applicable amendments"
  },
  {
    "rule_id": "TR-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "38(7)"
    ],
    "required_facts": [
      "aoa_transfer_restriction",
      "articles_clause_evidence_ref",
      "board_approved",
      "share_transfers"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION_APPROVING_SHARE_TRANSFER",
      "RJSC_CERTIFIED_ARTICLES_CLAUSE_AND_FILED_AMENDMENT_CHAIN",
      "RJSC_CERTIFIED_ARTICLES_TRANSFER_RESTRICTION_CLAUSE",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"
    ],
    "recorded_statutory_basis": "Section 38(7), Companies Act 1994 (Bangladesh), and the company's Articles"
  },
  {
    "rule_id": "TR-004",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "38(4)"
    ],
    "required_facts": [
      "instrument_lodged_date",
      "refusal_notice_evidence_ref",
      "refusal_notice_sent",
      "registration_refused",
      "share_transfers"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"
    ],
    "recorded_statutory_basis": "Section 38(4), Companies Act 1994 (Bangladesh)"
  },
  {
    "rule_id": "TR-005",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "38(7)"
    ],
    "required_facts": [
      "aoa_transfer_restriction",
      "articles_clause_evidence_ref",
      "board_approved",
      "share_transfers",
      "transfer_registered"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "BOARD_RESOLUTION_APPROVING_SHARE_TRANSFER",
      "RJSC_CERTIFIED_ARTICLES_CLAUSE_AND_FILED_AMENDMENT_CHAIN",
      "RJSC_CERTIFIED_ARTICLES_TRANSFER_RESTRICTION_CLAUSE",
      "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED",
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"
    ],
    "recorded_statutory_basis": "Section 38(7), Companies Act 1994 (Bangladesh), and the company's Articles"
  },
  {
    "rule_id": "TR-006",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
    "source_hash": "c1384a59cddbaed065895ce33decbb359fae7858e1944bcf5aa79677f6c231a2",
    "source_bytes": 2030544,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "34",
      "38",
      "38(3A)"
    ],
    "required_facts": [
      "is_irregular",
      "share_transfers"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER",
      "SHARE_TRANSFER_INSTRUMENT_REGISTER_SHARE_CERTIFICATE_AND_STAMP_PROOF"
    ],
    "recorded_statutory_basis": "Sections 34 and 38, Companies Act 1994 (Bangladesh), and applicable Articles"
  },
  {
    "rule_id": "VAT-002",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1106.html",
    "source_hash": "ed52b161e172f630ad48f168457cc8e208377cb40b034603f3c517604db345ee",
    "source_bytes": 1053982,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "64"
    ],
    "required_facts": [
      "last_vat_return_filed",
      "vat_registered"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN"
    ],
    "recorded_statutory_basis": "Value Added Tax Act 2012 (Bangladesh)"
  },
  {
    "rule_id": "VAT-003",
    "source_reference": "https://bdlaws.minlaw.gov.bd/act-print-1106.html",
    "source_hash": "ed52b161e172f630ad48f168457cc8e208377cb40b034603f3c517604db345ee",
    "source_bytes": 1053982,
    "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
    "candidate_provisions": [
      "64"
    ],
    "required_facts": [
      "vat_annual_return_filed_for_fy",
      "vat_registered"
    ],
    "entity_types": [
      "UNRESOLVED"
    ],
    "evidence_types": [
      "NBR_BIN_CERTIFICATE_VAT_RETURN_OR_CHALLAN"
    ],
    "recorded_statutory_basis": "Value Added Tax Act 2012 (Bangladesh)"
  }
]
_EXPECTED_IDS = {row["rule_id"] for row in _EXPECTED_RULES}
_INACTIVE_LEGACY_IDS = {"INC-002"}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _sha256(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def upgrade() -> None:
    bind = op.get_bind()

    op.create_table(
        "rule_registry",
        sa.Column("rule_id", sa.String(32), primary_key=True),
        sa.Column("rule_name", sa.String(255), nullable=False),
        sa.Column("statutory_basis", sa.Text(), nullable=False),
        sa.Column("definition_hash", sa.String(64), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("source_capture_status", sa.String(48), nullable=False, server_default="NOT_CAPTURED"),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("applicability_contract", postgresql.JSONB(), nullable=False),
        sa.Column("applicability_status", sa.String(24), nullable=False, server_default="UNRESOLVED"),
        sa.Column("evidence_contract", postgresql.JSONB(), nullable=False),
        sa.Column("evidence_contract_status", sa.String(24), nullable=False, server_default="UNRESOLVED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("status IN ('ACTIVE','INACTIVE')", name="ck_rule_registry_status"),
        sa.CheckConstraint("applicability_status IN ('UNRESOLVED','CANDIDATE','CONFIRMED')", name="ck_rule_registry_applicability_status"),
        sa.CheckConstraint("evidence_contract_status IN ('UNRESOLVED','CANDIDATE','CONFIRMED')", name="ck_rule_registry_evidence_status"),
        sa.CheckConstraint("effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from", name="ck_rule_registry_effective_interval"),
        sa.CheckConstraint("length(definition_hash)=64 AND translate(definition_hash,'0123456789abcdef','')=''", name="ck_rule_registry_definition_hash"),
        sa.CheckConstraint("source_hash IS NULL OR (length(source_hash)=64 AND translate(source_hash,'0123456789abcdef','')='')", name="ck_rule_registry_source_hash"),
        schema="public",
    )
    op.create_index("ix_rule_registry_status", "rule_registry", ["status"], schema="public")
    op.create_index("ix_rule_registry_source_hash", "rule_registry", ["source_hash"], schema="public")

    op.create_table(
        "legal_source_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("byte_length", sa.BigInteger(), nullable=True),
        sa.Column("content_type", sa.String(160), nullable=True),
        sa.Column("captured_bytes", sa.LargeBinary(), nullable=True),
        sa.Column("capture_status", sa.String(48), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("final_url", sa.Text(), nullable=True),
        sa.Column("authentication_status", sa.String(32), nullable=False, server_default="NOT_AUTHENTICATED"),
        sa.Column("authentication_method", sa.Text(), nullable=True),
        sa.Column("authenticated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("authenticated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("authentication_evidence_ref", sa.Text(), nullable=True),
        sa.CheckConstraint("length(source_hash)=64 AND translate(source_hash,'0123456789abcdef','')=''", name="ck_legal_source_artifacts_sha256"),
        sa.CheckConstraint("capture_status IN ('NOT_CAPTURED','BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED','CAPTURED_AND_AUTHENTICATED','CAPTURE_FAILED')", name="ck_legal_source_artifacts_capture_status"),
        sa.CheckConstraint("authentication_status IN ('NOT_AUTHENTICATED','AUTHENTICATED','DISPUTED','REJECTED')", name="ck_legal_source_artifacts_auth_status"),
        sa.CheckConstraint("authentication_status <> 'AUTHENTICATED' OR (authenticated_by IS NOT NULL AND authenticated_at IS NOT NULL AND authentication_method IS NOT NULL AND authentication_evidence_ref IS NOT NULL)", name="ck_legal_source_artifacts_auth_provenance"),
        sa.UniqueConstraint("source_reference", "source_hash", name="uq_legal_source_artifacts_ref_hash"),
        schema="public",
    )

    op.create_table(
        "rule_source_bindings",
        sa.Column("rule_id", sa.String(32), sa.ForeignKey("public.rule_registry.rule_id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("artifact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.legal_source_artifacts.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("mapping_status", sa.String(24), nullable=False, server_default="CANDIDATE"),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mapping_status IN ('UNRESOLVED','CANDIDATE','CONFIRMED','DISPUTED','REJECTED')", name="ck_rule_source_bindings_status"),
        sa.CheckConstraint("mapping_status <> 'CONFIRMED' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)", name="ck_rule_source_bindings_confirmation_provenance"),
        schema="public",
    )

    op.create_table(
        "rule_provision_mappings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("rule_id", sa.String(32), sa.ForeignKey("public.rule_registry.rule_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("provision_locator", sa.String(240), nullable=True),
        sa.Column("exact_text", sa.Text(), nullable=True),
        sa.Column("exact_text_hash", sa.String(64), nullable=True),
        sa.Column("language", sa.String(12), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("mapping_status", sa.String(24), nullable=False),
        sa.Column("mapping_rationale", sa.Text(), nullable=True),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mapping_status IN ('UNRESOLVED','CANDIDATE','CONFIRMED','DISPUTED','REJECTED')", name="ck_rule_provision_mappings_status"),
        sa.CheckConstraint("exact_text_hash IS NULL OR (length(exact_text_hash)=64 AND translate(exact_text_hash,'0123456789abcdef','')='')", name="ck_rule_provision_mappings_text_hash"),
        sa.CheckConstraint("effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from", name="ck_rule_provision_mappings_interval"),
        sa.CheckConstraint("mapping_status <> 'CONFIRMED' OR (provision_locator IS NOT NULL AND exact_text IS NOT NULL AND exact_text_hash IS NOT NULL AND effective_from IS NOT NULL AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)", name="ck_rule_provision_mappings_confirmation_provenance"),
        schema="public",
    )
    op.create_index("ix_rule_provision_mappings_rule_status", "rule_provision_mappings", ["rule_id", "mapping_status"], schema="public")

    op.create_table(
        "rule_evidence_contracts",
        sa.Column("rule_id", sa.String(32), sa.ForeignKey("public.rule_registry.rule_id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("required_fact_keys", postgresql.JSONB(), nullable=False),
        sa.Column("evidence_types", postgresql.JSONB(), nullable=False),
        sa.Column("verification_requirement", sa.String(32), nullable=False),
        sa.Column("missing_evidence_policy", sa.String(24), nullable=False, server_default="NOT_EVALUATED"),
        sa.Column("evidence_ref_field", sa.String(120), nullable=False, server_default="evidence_ref"),
        sa.Column("verified_status_field", sa.String(120), nullable=False, server_default="evidence_verified"),
        sa.Column("contract_status", sa.String(24), nullable=False, server_default="CANDIDATE"),
        sa.CheckConstraint("verification_requirement IN ('VERIFIED','AUTHORIZED_REFERENCE_BACKED','USER_ASSERTION','UNRESOLVED')", name="ck_rule_evidence_contracts_verification"),
        sa.CheckConstraint("missing_evidence_policy='NOT_EVALUATED'", name="ck_rule_evidence_contracts_missing_policy"),
        sa.CheckConstraint("contract_status IN ('UNRESOLVED','CANDIDATE','CONFIRMED')", name="ck_rule_evidence_contracts_status"),
        schema="public",
    )

    active = set(bind.execute(sa.text("SELECT rule_id FROM public.legal_rules WHERE is_active IS TRUE")).scalars())
    inactive = set(bind.execute(sa.text("SELECT rule_id FROM public.legal_rules WHERE is_active IS NOT TRUE")).scalars())
    if active != _EXPECTED_IDS:
        raise RuntimeError(f"85-rule identity mismatch; missing={sorted(_EXPECTED_IDS-active)}, unexpected={sorted(active-_EXPECTED_IDS)}")
    if inactive != _INACTIVE_LEGACY_IDS:
        raise RuntimeError(f"Inactive legacy identity mismatch; expected={sorted(_INACTIVE_LEGACY_IDS)}, actual={sorted(inactive)}")

    source_cache = {}
    for item in _EXPECTED_RULES:
        row = bind.execute(
            sa.text("SELECT rule_id, rule_name, statutory_basis, description, rule_condition FROM public.legal_rules WHERE rule_id=:rule_id"),
            {"rule_id": item["rule_id"]},
        ).mappings().one()
        applicability = {
            "event_types": [],
            "entity_types": item["entity_types"],
            "required_facts": item["required_facts"],
            "optional_facts": [],
            "unknown_policy": "NOT_EVALUATED",
        }
        evidence = {
            "required_fact_keys": item["required_facts"],
            "evidence_types": item["evidence_types"],
            "verification_requirement": "VERIFIED",
            "missing_evidence_policy": "NOT_EVALUATED",
            "evidence_ref_field": "evidence_ref",
            "verified_status_field": "evidence_verified",
        }
        definition = {
            "rule_id": item["rule_id"],
            "statutory_basis": row["statutory_basis"],
            "trigger": row["rule_condition"],
            "description": row["description"],
            "applicability": applicability,
        }
        definition_hash = _sha256(definition)
        source_hash = item["source_hash"]
        source_reference = item["source_reference"] or "UNRESOLVED"
        bind.execute(
            sa.text("""
                INSERT INTO public.rule_registry
                (rule_id, rule_name, statutory_basis, definition_hash, source_hash,
                 source_reference, source_capture_status, status, applicability_contract,
                 applicability_status, evidence_contract, evidence_contract_status)
                VALUES (:rule_id,:rule_name,:statutory_basis,:definition_hash,:source_hash,
                        :source_reference,:capture_status,'ACTIVE',CAST(:applicability AS jsonb),
                        'CANDIDATE',CAST(:evidence AS jsonb),'CANDIDATE')
            """),
            {
                "rule_id": item["rule_id"], "rule_name": row["rule_name"],
                "statutory_basis": row["statutory_basis"], "definition_hash": definition_hash,
                "source_hash": source_hash, "source_reference": source_reference,
                "capture_status": item["source_capture_status"],
                "applicability": _canonical(applicability), "evidence": _canonical(evidence),
            },
        )
        if source_reference != "UNRESOLVED":
            key = (source_reference, source_hash)
            if key not in source_cache:
                artifact_id = bind.execute(
                    sa.text("""
                        INSERT INTO public.legal_source_artifacts
                        (source_reference, source_hash, byte_length, capture_status,
                         final_url, authentication_status)
                        VALUES (:reference,:sha,:byte_length,:capture_status,:reference,'NOT_AUTHENTICATED')
                        ON CONFLICT (source_reference,source_hash) DO UPDATE
                        SET source_hash=EXCLUDED.source_hash
                        RETURNING id
                    """),
                    {"reference":source_reference,"sha":source_hash,
                     "byte_length":item["source_bytes"],"capture_status":item["source_capture_status"]},
                ).scalar_one()
                source_cache[key] = artifact_id
            bind.execute(
                sa.text("""
                    INSERT INTO public.rule_source_bindings
                    (rule_id,artifact_id,source_reference,source_hash,mapping_status)
                    VALUES (:rule_id,:artifact_id,:reference,:sha,'CANDIDATE')
                """),
                {"rule_id":item["rule_id"],"artifact_id":source_cache[key],
                 "reference":source_reference,"sha":source_hash},
            )
        candidates = item["candidate_provisions"] or [None]
        for locator in candidates:
            bind.execute(
                sa.text("""
                    INSERT INTO public.rule_provision_mappings
                    (rule_id,source_hash,provision_locator,mapping_status,mapping_rationale)
                    VALUES (:rule_id,:sha,:locator,:status,:rationale)
                """),
                {"rule_id":item["rule_id"],"sha":source_hash,"locator":locator,
                 "status":"CANDIDATE" if locator else "UNRESOLVED",
                 "rationale":"Imported from the research workpack candidate locator; not a confirmed legal mapping."},
            )
        bind.execute(
            sa.text("""
                INSERT INTO public.rule_evidence_contracts
                (rule_id,required_fact_keys,evidence_types,verification_requirement,
                 missing_evidence_policy,evidence_ref_field,verified_status_field,contract_status)
                VALUES (:rule_id,CAST(:facts AS jsonb),CAST(:types AS jsonb),'VERIFIED',
                        'NOT_EVALUATED','evidence_ref','evidence_verified','CANDIDATE')
            """),
            {"rule_id":item["rule_id"],"facts":_canonical(item["required_facts"]),
             "types":_canonical(item["evidence_types"])},
        )

    legacy = bind.execute(
        sa.text("SELECT rule_id, rule_name, statutory_basis, description, rule_condition FROM public.legal_rules WHERE rule_id='INC-002' AND is_active IS NOT TRUE")
    ).mappings().one()
    legacy_definition = {
        "rule_id":"INC-002","statutory_basis":legacy["statutory_basis"],
        "trigger":legacy["rule_condition"],"description":legacy["description"],
        "applicability":{"event_types":[],"entity_types":["UNRESOLVED"],"required_facts":[],"optional_facts":[],"unknown_policy":"NOT_EVALUATED"}
    }
    bind.execute(
        sa.text("""
            INSERT INTO public.rule_registry
            (rule_id,rule_name,statutory_basis,definition_hash,source_hash,source_reference,
             source_capture_status,status,applicability_contract,applicability_status,
             evidence_contract,evidence_contract_status)
            VALUES ('INC-002',:name,:basis,:definition_hash,NULL,'LEGACY_IDENTITY_ONLY',
                    'NOT_CAPTURED','INACTIVE',CAST(:applicability AS jsonb),'UNRESOLVED',
                    CAST(:evidence AS jsonb),'UNRESOLVED')
        """),
        {"name":legacy["rule_name"],"basis":legacy["statutory_basis"],
         "definition_hash":_sha256(legacy_definition),
         "applicability":_canonical(legacy_definition["applicability"]),
         "evidence":_canonical({"required_fact_keys":[],"evidence_types":[],
             "verification_requirement":"UNRESOLVED","missing_evidence_policy":"NOT_EVALUATED",
             "evidence_ref_field":"evidence_ref","verified_status_field":"evidence_verified"})},
    )

    registry_count = bind.execute(sa.text("SELECT count(*) FROM public.rule_registry WHERE status='ACTIVE'")).scalar_one()
    if registry_count != 85:
        raise RuntimeError(f"Expected 85 active registry rows, got {registry_count}")
    if bind.execute(sa.text("SELECT count(*) FROM public.rule_registry WHERE status='INACTIVE' AND rule_id='INC-002'")).scalar_one() != 1:
        raise RuntimeError("Inactive INC-002 legacy identity was not retained exactly once")


def downgrade() -> None:
    raise RuntimeError("0149 is forward-only: preserve registry hashes, source provenance and legal mapping history.")
