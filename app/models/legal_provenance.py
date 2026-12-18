"""Append-only source, mapping, product-owner release and deadline registries."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Identity, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class LegalSource(Base):
    __tablename__ = "legal_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    source_key: Mapped[str] = mapped_column(String(120), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(20), nullable=False, server_default="BD")
    instrument_title: Mapped[str] = mapped_column(String(500), nullable=False)
    issuing_authority: Mapped[str] = mapped_column(String(250), nullable=False)
    instrument_type: Mapped[str] = mapped_column(String(80), nullable=False)
    official_url: Mapped[str] = mapped_column(Text, nullable=False)
    citation: Mapped[str] = mapped_column(Text, nullable=False)
    version_label: Mapped[str] = mapped_column(String(120), nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    artifact_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalSourceAuthentication(Base):
    """Independent, append-only authentication of captured source artifacts."""

    __tablename__ = "legal_source_authentications"
    __table_args__ = (
        CheckConstraint(
            "authentication_status IN ('VERIFIED_PRIMARY_SOURCE','AUTHENTICATED','REJECTED','REVOKED')",
            name="ck_legal_source_authentication_status",
        ),
        CheckConstraint(
            "artifact_sha256 ~ '^[0-9a-fA-F]{64}    __tablename__ = "legal_rule_source_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    rule_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False
    )
    mapping_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    provision_citation: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalDeadlineDefinition(Base):
    __tablename__ = "legal_deadline_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    rule_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False
    )
    mapping_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_rule_source_mappings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    trigger_fact_key: Mapped[str] = mapped_column(String(120), nullable=False)
    period_label: Mapped[str] = mapped_column(String(100), nullable=False)
    offset: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    adjustment: Mapped[str] = mapped_column(String(20), nullable=False, server_default="NONE")
    exclude_trigger_day: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    holiday_calendar_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    holiday_source_citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    holidays: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalRuleReleaseEvent(Base):
    __tablename__ = "legal_rule_release_events"
    __table_args__ = (
        UniqueConstraint("event_hash", name="uq_legal_release_event_hash"),
        UniqueConstraint("sequence_no", name="uq_legal_release_sequence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    release_scope: Mapped[str | None] = mapped_column(String(20), nullable=True)
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rule_id: Mapped[str | None] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), nullable=True
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=True
    )
    mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_rule_source_mappings.id", ondelete="RESTRICT"), nullable=True
    )
    deadline_definition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_deadline_definitions.id", ondelete="RESTRICT"), nullable=True
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    event_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    previous_event_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger, Identity(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )




class LegalRuleProvision(Base):
    """Structured many-to-many link from a canonical rule to an exact legal provision."""

    __tablename__ = "legal_rule_provisions"
    __table_args__ = (
        CheckConstraint(
            "mapping_role IN ('PRIMARY_BASIS','SUPPORTING_BASIS','DEFINITION','EXCEPTION','PROCEDURAL','PENALTY','INTERPRETATION')",
            name="ck_legal_rule_provision_role",
        ),
        CheckConstraint(
            "legal_status IN ('UNRESOLVED','SUPPORTED','DISPUTED','REJECTED')",
            name="ck_legal_rule_provision_legal_status",
        ),
        CheckConstraint(
            "length(btrim(legal_proposition)) >= 10",
            name="ck_legal_rule_proposition_nonempty",
        ),
        CheckConstraint(
            "length(btrim(exact_text)) > 0",
            name="ck_legal_rule_provision_exact_text",
        ),
        CheckConstraint(
            "language IN ('bn','en','bn-en')",
            name="ck_legal_rule_provision_language",
        ),
        CheckConstraint(
            "exact_text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_rule_provision_text_hash",
        ),
        CheckConstraint(
            "section_number IS NOT NULL OR rule_number IS NOT NULL "
            "OR schedule_name IS NOT NULL OR paragraph_number IS NOT NULL",
            name="ck_legal_rule_provision_exact_locator",
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_rule_provision_effective_interval",
        ),
        Index("ix_legal_rule_provisions_rule", "rule_id"),
        Index("ix_legal_rule_provisions_identity", "canonical_rule_identity_id"),
        Index("ix_legal_rule_provisions_source", "source_id"),
        Index(
            "ix_legal_rule_provisions_effective",
            "rule_id", "effective_from", "effective_to",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    rule_id: Mapped[str] = mapped_column(String(50), nullable=False)
    canonical_rule_identity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    mapping_role: Mapped[str] = mapped_column(String(40), nullable=False)
    legal_proposition: Mapped[str] = mapped_column(Text, nullable=False)
    section_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    subsection_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    clause_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rule_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    schedule_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    paragraph_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    exact_text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(12), nullable=False)
    source_locator: Mapped[str | None] = mapped_column(String(500), nullable=True)
    exact_text_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    applicability_conditions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    exceptions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    legal_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="UNRESOLVED"
    )
    supersedes_provision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalProvisionAmendment(Base):
    """Effective-dated amendment event attached to a specific mapped provision."""

    __tablename__ = "legal_provision_amendments"
    __table_args__ = (
        CheckConstraint(
            "amendment_type IN ('INSERTED','SUBSTITUTED','REPEALED','RENUMBERED',"
            "'MODIFIED','TRANSITIONAL','SAVINGS','OTHER')",
            name="ck_legal_provision_amendment_type",
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_provision_amendment_interval",
        ),
        CheckConstraint(
            "amended_text_sha256 IS NULL OR amended_text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_provision_amended_text_hash",
        ),
        Index("ix_legal_provision_amendments_provision", "provision_id"),
        Index(
            "ix_legal_provision_amendments_effective",
            "effective_from", "effective_to",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    provision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amendment_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amendment_type: Mapped[str] = mapped_column(String(24), nullable=False)
    amendment_citation: Mapped[str] = mapped_column(Text, nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    commencement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    previous_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    amended_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    transitional_provisions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    savings_provisions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    source_locator: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amended_text_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
",
            name="ck_legal_source_authentication_sha256",
        ),
        Index(
            "ix_legal_source_authentication_source_hash_created",
            "source_id", "artifact_sha256", "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False
    )
    artifact_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    authentication_status: Mapped[str] = mapped_column(String(32), nullable=False)
    authentication_method: Mapped[str] = mapped_column(String(80), nullable=False)
    evidence_reference: Mapped[str] = mapped_column(Text, nullable=False)
    authenticated_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    authenticated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalRuleSourceMapping(Base):
    __tablename__ = "legal_rule_source_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    rule_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False
    )
    mapping_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    provision_citation: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalDeadlineDefinition(Base):
    __tablename__ = "legal_deadline_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    rule_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False
    )
    mapping_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_rule_source_mappings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    trigger_fact_key: Mapped[str] = mapped_column(String(120), nullable=False)
    period_label: Mapped[str] = mapped_column(String(100), nullable=False)
    offset: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    adjustment: Mapped[str] = mapped_column(String(20), nullable=False, server_default="NONE")
    exclude_trigger_day: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    holiday_calendar_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    holiday_source_citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    holidays: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalRuleReleaseEvent(Base):
    __tablename__ = "legal_rule_release_events"
    __table_args__ = (
        UniqueConstraint("event_hash", name="uq_legal_release_event_hash"),
        UniqueConstraint("sequence_no", name="uq_legal_release_sequence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    release_scope: Mapped[str | None] = mapped_column(String(20), nullable=True)
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rule_id: Mapped[str | None] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), nullable=True
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=True
    )
    mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_rule_source_mappings.id", ondelete="RESTRICT"), nullable=True
    )
    deadline_definition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_deadline_definitions.id", ondelete="RESTRICT"), nullable=True
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    event_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    previous_event_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger, Identity(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )




class LegalRuleProvision(Base):
    """Structured many-to-many link from a canonical rule to an exact legal provision."""

    __tablename__ = "legal_rule_provisions"
    __table_args__ = (
        CheckConstraint(
            "mapping_role IN ('PRIMARY_BASIS','SUPPORTING_BASIS','DEFINITION','EXCEPTION','PROCEDURAL','PENALTY','INTERPRETATION')",
            name="ck_legal_rule_provision_role",
        ),
        CheckConstraint(
            "legal_status IN ('UNRESOLVED','SUPPORTED','DISPUTED','REJECTED')",
            name="ck_legal_rule_provision_legal_status",
        ),
        CheckConstraint(
            "length(btrim(legal_proposition)) >= 10",
            name="ck_legal_rule_proposition_nonempty",
        ),
        CheckConstraint(
            "length(btrim(exact_text)) > 0",
            name="ck_legal_rule_provision_exact_text",
        ),
        CheckConstraint(
            "language IN ('bn','en','bn-en')",
            name="ck_legal_rule_provision_language",
        ),
        CheckConstraint(
            "exact_text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_rule_provision_text_hash",
        ),
        CheckConstraint(
            "section_number IS NOT NULL OR rule_number IS NOT NULL "
            "OR schedule_name IS NOT NULL OR paragraph_number IS NOT NULL",
            name="ck_legal_rule_provision_exact_locator",
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_rule_provision_effective_interval",
        ),
        Index("ix_legal_rule_provisions_rule", "rule_id"),
        Index("ix_legal_rule_provisions_identity", "canonical_rule_identity_id"),
        Index("ix_legal_rule_provisions_source", "source_id"),
        Index(
            "ix_legal_rule_provisions_effective",
            "rule_id", "effective_from", "effective_to",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    rule_id: Mapped[str] = mapped_column(String(50), nullable=False)
    canonical_rule_identity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    mapping_role: Mapped[str] = mapped_column(String(40), nullable=False)
    legal_proposition: Mapped[str] = mapped_column(Text, nullable=False)
    section_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    subsection_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    clause_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rule_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    schedule_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    paragraph_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    exact_text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(12), nullable=False)
    source_locator: Mapped[str | None] = mapped_column(String(500), nullable=True)
    exact_text_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    applicability_conditions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    exceptions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    legal_status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="UNRESOLVED"
    )
    supersedes_provision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LegalProvisionAmendment(Base):
    """Effective-dated amendment event attached to a specific mapped provision."""

    __tablename__ = "legal_provision_amendments"
    __table_args__ = (
        CheckConstraint(
            "amendment_type IN ('INSERTED','SUBSTITUTED','REPEALED','RENUMBERED',"
            "'MODIFIED','TRANSITIONAL','SAVINGS','OTHER')",
            name="ck_legal_provision_amendment_type",
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_provision_amendment_interval",
        ),
        CheckConstraint(
            "amended_text_sha256 IS NULL OR amended_text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_provision_amended_text_hash",
        ),
        Index("ix_legal_provision_amendments_provision", "provision_id"),
        Index(
            "ix_legal_provision_amendments_effective",
            "effective_from", "effective_to",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    provision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amendment_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amendment_type: Mapped[str] = mapped_column(String(24), nullable=False)
    amendment_citation: Mapped[str] = mapped_column(Text, nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    commencement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    previous_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    amended_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    transitional_provisions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    savings_provisions: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    source_locator: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amended_text_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
