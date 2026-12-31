"""RJSC Forms Model — statutory filing references and deadlines.

The reference catalogue distinguishes RJSC forms from statutory returns. A form
number is never inferred from a rule ID; confirm the current RJSC workflow before
creating a filing task.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import NotRequired, TypedDict

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .mixins import TimestampMixin, UUIDPrimaryKeyMixin


class RJSCFormFiling(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks individual RJSC form filings per company."""
    __tablename__ = "rjsc_form_filings"
    __table_args__ = (
        UniqueConstraint(
            "filing_evidence_document_id",
            name="uq_rjsc_form_filing_evidence_document",
        ),
        CheckConstraint(
            "filing_status IN ('PENDING', 'REPORTED_FILED', 'VERIFIED_FILED', 'OVERDUE')",
            name="ck_rjsc_form_filing_status",
        ),
        CheckConstraint(
            "filing_status <> 'VERIFIED_FILED' OR ("
            "filed_date IS NOT NULL "
            "AND filing_evidence_document_id IS NOT NULL "
            "AND filing_evidence_sha256 IS NOT NULL "
            "AND length(filing_evidence_sha256) = 64 "
            "AND translate(filing_evidence_sha256, '0123456789abcdef', '') = '' "
            "AND filing_verified_at IS NOT NULL "
            "AND filing_verified_by IS NOT NULL)",
            name="ck_rjsc_form_verified_filing_provenance",
        ),
    )

    company_id: Mapped[str] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    form_code: Mapped[str] = mapped_column(String(20), nullable=False)
    form_number: Mapped[str] = mapped_column(String(20), nullable=False)
    form_name: Mapped[str] = mapped_column(String(255), nullable=False)
    section_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    related_rule_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    filing_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING"
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Preserve historical caller-entered dates after they are removed from the
    # active deadline field for lack of a verified trigger/provenance binding.
    legacy_unverified_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    legacy_unverified_filing_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rjsc_receipt_number: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rjsc_acknowledgment_number: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # A user report is not an independently verified RJSC filing. VERIFIED_FILED
    # requires a same-company, human-approved receipt document and reviewer trail.
    filing_evidence_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT"), nullable=True
    )
    filing_evidence_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    filing_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    filing_verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    filed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)

    def __repr__(self) -> str:
        return f"<RJSCFormFiling {self.form_code} company={self.company_id} status={self.filing_status}>"


class RJSCFormReference(TypedDict):
    form_code: str
    form_number: str
    form_name: str
    section: str
    rule_id: str | None
    deadline_days: int | None
    # Some RJSC form labels cite a different provision from the statutory
    # provision that imposes the filing deadline. Preserve both separately.
    statutory_deadline_section: NotRequired[str]
    deadline_anchor: NotRequired[str]


# Procedural RJSC form reference catalogue only; it is not authenticated statutory
# authority or legal approval. "deadline_days" is a candidate duration after a
# legal event, never a due date by itself. A verified trigger and approved
# deadline definition are required before scheduling; 0 means no fixed day count,
# and None means the period is unresolved or not defined in this reference.
RJSC_FORMS_REFERENCE: list[RJSCFormReference] = [
    {"form_code": "FORM_I", "form_number": "I", "form_name": "Declaration on Registration of Company", "section": "Section 25", "rule_id": None, "deadline_days": 0},
    {"form_code": "FORM_III", "form_number": "III", "form_name": "Notice of Consolidation/Division of Share Capital", "section": "Sections 53-54", "rule_id": "CAP-001", "deadline_days": 15},
    {"form_code": "FORM_IV", "form_number": "IV", "form_name": "Notice of Increase in Share Capital", "section": "Section 56", "rule_id": "SH-003", "deadline_days": 15},
    {"form_code": "FORM_VI", "form_number": "VI", "form_name": "Notice of Change of Registered Office", "section": "Section 77", "rule_id": "OFF-001", "deadline_days": 28},
    {"form_code": "FORM_VIII", "form_number": "VIII", "form_name": "Special or Extraordinary Resolution", "section": "Section 88(1)", "rule_id": "CAP-004", "deadline_days": 15},
    {"form_code": "FORM_IX", "form_number": "IX", "form_name": "Consent of Director to Act", "section": "Section 92 (RJSC form cross-reference only; operative statutory duty unresolved)", "deadline_anchor": "UNRESOLVED_PENDING_SOURCE_AUTHENTICATION", "rule_id": "DIR-007", "deadline_days": None},
    {"form_code": "FORM_X", "form_number": "X", "form_name": "List of Persons Consenting to be Directors", "section": "Section 92", "rule_id": None, "deadline_days": 0},
    {"form_code": "SCHEDULE_X", "form_number": "Schedule X", "form_name": "Annual Return", "section": "Section 36", "rule_id": "AR-001", "deadline_days": 21},
    {"form_code": "FORM_XII", "form_number": "XII", "form_name": "Particulars of Directors, Managers and Changes", "section": "Section 115", "rule_id": "DIR-001", "deadline_days": 14},
    {"form_code": "FORM_XV", "form_number": "XV", "form_name": "Return of Allotment", "section": "Section 151", "rule_id": "SH-001", "deadline_days": 60},
    {"form_code": "FORM_XVIII", "form_number": "XVIII", "form_name": "Particulars of Mortgage or Charge", "section": "Section 159(1)", "rule_id": "CAP-002", "deadline_days": 21},
    {"form_code": "FORM_XIX", "form_number": "XIX", "form_name": "Particulars of Modification of Mortgage or Charge", "section": "Section 167(3)", "rule_id": None, "deadline_days": 21},
    {"form_code": "FORM_XXVIII", "form_number": "XXVIII", "form_name": "Memorandum of Satisfaction of Mortgage or Charge", "section": "Section 172", "rule_id": "CHG-001", "deadline_days": 21},
    # Auditor's separate notice duty under s.210(2); do not map to AUD-001,
    # which evaluates the company's first-auditor appointment under s.210(6).
    # The 30-day period runs from the auditor receiving appointment information,
    # a trigger not currently captured by the filing model.
    {"form_code": "FORM_23B", "form_number": "23B", "form_name": "Notice by Auditor of Appointment", "section": "Section 210(2)", "rule_id": None, "deadline_days": None},
    {"form_code": "FORM_117", "form_number": "117", "form_name": "Instrument of Transfer", "section": "Section 108", "rule_id": "TR-001", "deadline_days": 0},
]
