"""Versioned company facts linked to the existing authorized document vault."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .mixins import TimestampMixin, UUIDPrimaryKeyMixin


class CompanyFact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only fact assertion; verification creates a new trust state, not a source upload."""

    __tablename__ = "company_facts"
    __table_args__ = (
        CheckConstraint(
            "(trust_level = 'USER_ASSERTED' AND document_id IS NULL "
            "AND authorized_uploader_id IS NULL AND uploaded_at IS NULL AND "
            "((source_type IS NULL AND source_date IS NULL AND source_issuer IS NULL) OR "
            "(source_type IS NOT NULL AND length(btrim(source_type)) > 0 AND source_date IS NOT NULL "
            "AND source_issuer IS NOT NULL AND length(btrim(source_issuer)) > 0 "
            "AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0))) OR "
            "(trust_level = 'AUTHORIZED_DOCUMENT_BACKED' AND document_id IS NOT NULL "
            "AND authorized_uploader_id IS NOT NULL AND uploaded_at IS NOT NULL "
            "AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0) OR "
            "(trust_level = 'AUTHORIZED_REFERENCE_BACKED' AND document_id IS NULL "
            "AND authorized_uploader_id IS NULL AND uploaded_at IS NULL "
            "AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0 "
            "AND source_type IS NOT NULL AND length(btrim(source_type)) > 0 "
            "AND source_date IS NOT NULL AND source_issuer IS NOT NULL "
            "AND length(btrim(source_issuer)) > 0 AND verification_status = 'VERIFIED')",
            name="ck_company_fact_trust_source",
        ),
        CheckConstraint(
            "length(btrim(fact_key)) > 0",
            name="ck_company_fact_fact_key_nonempty",
        ),
        CheckConstraint(
            "trust_level IN ('USER_ASSERTED', 'AUTHORIZED_DOCUMENT_BACKED', 'AUTHORIZED_REFERENCE_BACKED')",
            name="ck_company_fact_trust_level",
        ),
        CheckConstraint(
            "verification_status IN ('UNVERIFIED', 'VERIFIED', 'REJECTED', 'SUPERSEDED')",
            name="ck_company_fact_verification_status",
        ),
        CheckConstraint(
            "(verification_status = 'VERIFIED' AND verified_by IS NOT NULL "
            "AND verified_at IS NOT NULL AND trust_level IN ('AUTHORIZED_DOCUMENT_BACKED', 'AUTHORIZED_REFERENCE_BACKED')) OR "
            "(verification_status <> 'VERIFIED' AND verified_by IS NULL AND verified_at IS NULL)",
            name="ck_company_fact_verification_actor",
        ),
        Index("ix_company_facts_company_key_created", "company_id", "fact_key", "created_at"),
        UniqueConstraint("supersedes_fact_id", name="uq_company_facts_single_successor"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    fact_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    fact_value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    trust_level: Mapped[str] = mapped_column(String(40), nullable=False)
    asserted_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    observed_on: Mapped[date] = mapped_column(Date, nullable=False)
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_issuer: Mapped[str | None] = mapped_column(String(255), nullable=True)

    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="RESTRICT"), nullable=True
    )
    authorized_uploader_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="UNVERIFIED", server_default="UNVERIFIED"
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    supersedes_fact_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("company_facts.id", ondelete="RESTRICT"), nullable=True
    )

    def to_fact_record(self):
        """Convert the ORM row to the shared, validated provenance value object."""
        from app.compliance.fact_provenance import (
            CompanyFact as CompanyFactRecord,
            FactTrustLevel,
            FactVerificationStatus,
        )

        return CompanyFactRecord(
            fact_key=self.fact_key,
            value=self.fact_value,
            trust_level=FactTrustLevel(self.trust_level),
            asserted_by=str(self.asserted_by),
            observed_on=self.observed_on,
            source_reference=self.source_reference,
            source_type=self.source_type,
            source_date=self.source_date,
            source_issuer=self.source_issuer,
            document_id=str(self.document_id) if self.document_id else None,
            authorized_uploader_id=(
                str(self.authorized_uploader_id) if self.authorized_uploader_id else None
            ),
            uploaded_at=self.uploaded_at,
            verification_status=FactVerificationStatus(self.verification_status),
            verified_by=str(self.verified_by) if self.verified_by else None,
            verified_at=self.verified_at,
            verification_note=self.verification_note,
            record_id=str(self.id),
        )

    def provenance_payload(self) -> dict[str, Any]:
        """Stable JSON snapshot copied into each finding/evaluation."""
        from app.compliance.fact_provenance import fact_provenance_payload

        payload = fact_provenance_payload(self.to_fact_record())
        payload["fact_id"] = str(self.id)
        payload["scope_note"] = (
            "This is the set of current company facts supplied to the evaluation; "
            "it is not yet a rule-specific causal mapping."
        )
        return payload

