"""Persisted, versioned deadline definitions used by the legal rule engine."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class LegalDeadlineDefinition(Base):
    __tablename__ = "legal_deadline_definitions"
    __table_args__ = (
        CheckConstraint("deadline_days >= 0", name="ck_legal_deadline_days_nonnegative"),
        CheckConstraint("scope IN ('RJSC_ONLY','OUT_OF_SCOPE','DISABLED')", name="ck_legal_deadline_scope"),
        CheckConstraint(
            "source_sha256 IS NULL OR source_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_deadline_source_sha256",
        ),
        {"schema": "public"},
    )

    rule_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    form: Mapped[str] = mapped_column(String(40), nullable=False)
    anchor_event: Mapped[str] = mapped_column(String(100), nullable=False)
    deadline_days: Mapped[int] = mapped_column(Integer, nullable=False)
    statutory_section: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False, default="DISABLED")
    definition_version: Mapped[str] = mapped_column(String(40), nullable=False)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
