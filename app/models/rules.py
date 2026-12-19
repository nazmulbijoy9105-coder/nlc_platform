"""
NEUM LEX COUNSEL — ORM LAYER
rules.py — LegalRule, LegalRuleVersion models
AI Constitution Article 1: ONLY Super Admin may modify rules.
Every change logged with change_reason + author + timestamp.
Previous version stored before any update.
Rule engine reads from legal_rules — AI cannot write to it.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import RevenueTier, SeverityLevel
from .mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    import uuid
    from datetime import date, datetime


class LegalRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    The 30 ILRMF rules — version-controlled master table.
    AI CANNOT modify, override, or bypass any row in this table.
    Modifications require Super Admin approval + change_reason.
    """
    __tablename__ = "legal_rules"

    # ── Identity ──────────────────────────────────────────────────
    rule_id: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False,
        comment="e.g. AGM-001, AUD-003, TR-005 — immutable identifier"
    )
    rule_name: Mapped[str] = mapped_column(String(500), nullable=False)
    # Migration 0006 intentionally converts this column to VARCHAR(50) and
    # drops the PostgreSQL rule_type enum to support the expanded rule taxonomy.
    # Keep the ORM type aligned with the persisted schema; RuleType values remain
    # string-compatible at call sites.
    rule_type: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )

    # ── Legal Basis ───────────────────────────────────────────────
    statutory_basis: Mapped[str] = mapped_column(
        String(1000), nullable=False,
        comment="e.g. Section 81, Companies Act 1994 (Bangladesh)"
    )
    statutory_effective_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # ── Citation Verification (Issue 6) ──────────────────────────
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="PENDING",
        comment="VERIFIED | PENDING | DISPUTED"
    )
    verified_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verified_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Rule Logic ────────────────────────────────────────────────
    # Stored for reference only — actual logic is in Python rule engine
    rule_condition: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Reference-only condition definition (not executed by DB)"
    )

    # ── Scoring ───────────────────────────────────────────────────
    default_severity: Mapped[SeverityLevel] = mapped_column(
        Enum(SeverityLevel, name="severity_level"), nullable=False
    )
    score_impact: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
        comment="Maximum score deduction (graduated in engine)"
    )
    revenue_tier: Mapped[RevenueTier] = mapped_column(
        Enum(RevenueTier, name="revenue_tier"), nullable=False
    )
    is_black_override: Mapped[bool] = mapped_column(
        Boolean, default=False,
        comment="TRUE for AUD-003, TR-005, ESC-002, ESC-003"
    )

    # ── Version Control ───────────────────────────────────────────
    rule_version: Mapped[str] = mapped_column(
        String(20), nullable=False, default="2.0",
        comment="Increment on every change. Engine records this version per flag."
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # ── Governance ────────────────────────────────────────────────
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    last_modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    last_modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── Relationships ─────────────────────────────────────────────
    versions: Mapped[list[LegalRuleVersion]] = relationship(
        "LegalRuleVersion", back_populates="rule",
        order_by="LegalRuleVersion.changed_at.desc()",
        lazy="raise",
    )

    def __repr__(self) -> str:
        return f"<LegalRule {self.rule_id} v{self.rule_version} [{self.default_severity}]>"


class LegalRuleVersion(UUIDPrimaryKeyMixin, Base):
    """
    Immutable audit trail of every rule change.
    Previous version stored in full before update.
    AI Constitution Article 1: Every rule modification logged.
    Append-only — no UPDATE or DELETE.
    """
    __tablename__ = "legal_rule_versions"
    __table_args__ = (
        CheckConstraint(
            """(
                actor_type = 'USER'
                AND changed_by IS NOT NULL
                AND migration_revision IS NULL
            ) OR (
                actor_type = 'MIGRATION'
                AND changed_by IS NULL
                AND migration_revision IS NOT NULL
            )""",
            name="ck_legal_rule_versions_actor_provenance",
        ),
    )

    rule_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("legal_rules.rule_id"),
        nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    change_reason: Mapped[str] = mapped_column(
        Text, nullable=False,
        comment="Mandatory: why was this rule changed?"
    )
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    actor_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="USER"
    )
    migration_revision: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    previous_definition: Mapped[dict] = mapped_column(
        JSONB, nullable=False,
        comment="Full snapshot of rule before this change"
    )
    sro_reference: Mapped[str | None] = mapped_column(
        String(255), nullable=True,
        comment="RJSC SRO/circular that triggered this change"
    )

    # ── Relationships ─────────────────────────────────────────────
    rule: Mapped[LegalRule] = relationship(
        "LegalRule", back_populates="versions"
    )

    def __repr__(self) -> str:
        return f"<LegalRuleVersion {self.rule_id} v{self.version} @ {self.changed_at}>"


class LegalRuleIdentity(Base):
    """Permanent identity for one legally distinct compliance obligation.

    This identity is deliberately separate from a mutable rule definition,
    statutory citation, evaluator implementation, or legacy textual rule ID.
    """
    __tablename__ = "legal_rule_identities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    jurisdiction: Mapped[str] = mapped_column(String(8), nullable=False)
    obligation_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    identity_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="QUARANTINED",
        server_default="QUARANTINED",
    )
    creation_basis: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    __table_args__ = (
        CheckConstraint(
            "identity_status IN ('ACTIVE', 'RETIRED', 'QUARANTINED')",
            name="ck_legal_rule_identity_status",
        ),
        UniqueConstraint(
            "obligation_key", name="uq_legal_rule_identity_obligation_key"
        ),
    )

    aliases: Mapped[list["LegalRuleAlias"]] = relationship(
        "LegalRuleAlias", back_populates="identity", lazy="raise"
    )
    revisions: Mapped[list["LegalRuleRevision"]] = relationship(
        "LegalRuleRevision", back_populates="identity", lazy="raise"
    )


class LegalRuleAlias(Base):
    """Source-namespaced historical identifier; collisions remain representable."""
    __tablename__ = "legal_rule_aliases"
    __table_args__ = (
        CheckConstraint(
            "resolution_status IN ('RESOLVED', 'AMBIGUOUS', 'UNRESOLVED', 'RETIRED')",
            name="ck_legal_rule_alias_resolution_status",
        ),
        CheckConstraint(
            "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from",
            name="ck_legal_rule_alias_validity",
        ),
        UniqueConstraint(
            "source_namespace", "historical_rule_id", "canonical_rule_id",
            name="uq_legal_rule_alias_source_historical_canonical",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    canonical_rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_namespace: Mapped[str] = mapped_column(String(255), nullable=False)
    historical_rule_id: Mapped[str] = mapped_column(String(100), nullable=False)
    resolution_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="UNRESOLVED",
        server_default="UNRESOLVED",
    )
    mapping_basis: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    evidence_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default="now()"
    )

    identity: Mapped[LegalRuleIdentity] = relationship(
        "LegalRuleIdentity", back_populates="aliases", lazy="raise"
    )


class LegalRuleRevision(Base):
    """Immutable, effective-dated legal/evaluator definition for an identity."""
    __tablename__ = "legal_rule_revisions"
    __table_args__ = (
        CheckConstraint(
            "effective_to IS NULL OR effective_to > effective_from",
            name="ck_legal_rule_revision_effective_interval",
        ),
        CheckConstraint(
            "revision_number > 0", name="ck_legal_rule_revision_positive"
        ),
        UniqueConstraint(
            "canonical_rule_id", "revision_number",
            name="uq_legal_rule_revision_number",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    canonical_rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    legal_source_revision_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    provision_reference: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    definition_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    definition_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    evaluator_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evaluator_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    evaluator_artifact_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approval_state: Mapped[str] = mapped_column(
        String(30), nullable=False, default="REVIEW_REQUIRED",
        server_default="REVIEW_REQUIRED",
    )
    approval_evidence: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="'{}'::jsonb"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default="now()"
    )

    identity: Mapped[LegalRuleIdentity] = relationship(
        "LegalRuleIdentity", back_populates="revisions", lazy="raise"
    )
