"""Evidence-backed company charge and mortgage records."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .mixins import FullMixin

if TYPE_CHECKING:
    from .company import Company


class CompanyCharge(FullMixin, Base):
    """A reported charge; legal facts remain UNKNOWN until independently verified."""
    __tablename__ = "company_charges"
    __table_args__ = (
        Index("ix_company_charges_company_created", "company_id", "creation_date"),
        UniqueConstraint("company_id", "charge_reference", name="uq_company_charge_reference"),
        CheckConstraint("amount_bdt >= 0", name="ck_company_charges_amount_nonnegative"),
        CheckConstraint(
            "NOT creation_date_verified OR (creation_date_evidence_ref IS NOT NULL AND creation_date_verified_at IS NOT NULL AND creation_date_verified_by IS NOT NULL)",
            name="ck_company_charges_creation_provenance",
        ),
        CheckConstraint(
            "NOT form_xviii_filing_status_verified OR (form_xviii_filed IS NOT NULL AND form_xviii_filing_evidence_ref IS NOT NULL AND form_xviii_verified_at IS NOT NULL AND form_xviii_verified_by IS NOT NULL)",
            name="ck_company_charges_form_xviii_provenance",
        ),
        CheckConstraint(
            "NOT registrability_verified OR (registrable_under_s159 IS NOT NULL AND registrability_evidence_ref IS NOT NULL AND registrability_verified_at IS NOT NULL AND registrability_verified_by IS NOT NULL)",
            name="ck_company_charges_registrability_provenance",
        ),
        CheckConstraint(
            "NOT foreign_creation_status_verified OR (created_outside_bangladesh IS NOT NULL AND foreign_creation_evidence_ref IS NOT NULL AND btrim(foreign_creation_evidence_ref) <> '' AND foreign_creation_verified_at IS NOT NULL AND foreign_creation_verified_by IS NOT NULL)",
            name="ck_company_charges_foreign_creation_provenance",
        ),
        CheckConstraint(
            "NOT constructive_receipt_date_verified OR (constructive_receipt_date IS NOT NULL AND constructive_receipt_evidence_ref IS NOT NULL AND btrim(constructive_receipt_evidence_ref) <> '' AND constructive_receipt_verified_at IS NOT NULL AND constructive_receipt_verified_by IS NOT NULL)",
            name="ck_company_charges_constructive_receipt_provenance",
        ),
        CheckConstraint(
            "NOT satisfaction_verified OR (satisfied IS NOT NULL AND satisfaction_evidence_ref IS NOT NULL AND satisfaction_verified_at IS NOT NULL AND satisfaction_verified_by IS NOT NULL)",
            name="ck_company_charges_satisfaction_provenance",
        ),
        CheckConstraint(
            "NOT satisfaction_filing_status_verified OR (satisfaction_filed IS NOT NULL AND satisfaction_filing_evidence_ref IS NOT NULL AND satisfaction_filing_verified_at IS NOT NULL AND satisfaction_filing_verified_by IS NOT NULL)",
            name="ck_company_charges_satisfaction_filing_provenance",
        ),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    creation_date: Mapped[date] = mapped_column(Date, nullable=False)
    charge_type: Mapped[str] = mapped_column(String(100), nullable=False)
    amount_bdt: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    charge_holder: Mapped[str] = mapped_column(String(500), nullable=False)
    charge_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Reported facts are nullable and are never trusted without provenance.
    form_xviii_filed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    form_xviii_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    registrable_under_s159: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_outside_bangladesh: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    constructive_receipt_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    satisfied: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    satisfaction_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    satisfaction_filed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    satisfaction_filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    creation_date_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    creation_date_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    creation_date_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    creation_date_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    form_xviii_filing_status_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    form_xviii_filing_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    form_xviii_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    form_xviii_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    registrability_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    registrability_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    registrability_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    registrability_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    foreign_creation_status_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    foreign_creation_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    foreign_creation_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    foreign_creation_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)

    constructive_receipt_date_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    constructive_receipt_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    constructive_receipt_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    constructive_receipt_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)

    satisfaction_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    satisfaction_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    satisfaction_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    satisfaction_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    satisfaction_filing_status_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    satisfaction_filing_evidence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    satisfaction_filing_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    satisfaction_filing_verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    company: Mapped[Company] = relationship("Company", back_populates="charges")

    def __repr__(self) -> str:
        return f"<CompanyCharge {self.id} company={self.company_id}>"
