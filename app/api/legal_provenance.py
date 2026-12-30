"""Product-owner governed legal source registry and deterministic deadline controls.

This API records product-owner decisions without changing the statutory
verification_status on legal_rules. Customer-triggered deadline release also
requires a fresh VERIFIED CompanyFact backed by an authorized document or independently checked structured source reference.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal, cast
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from canonical_architecture.legal_mapping_completion import legal_mapping_completion_report
from canonical_architecture.legal_rule_metadata import (
    LEGAL_RULE_METADATA_REGISTRY,
    METADATA_SCHEMA_VERSION,
    metadata_coverage_summary,
    serialize_rule_metadata,
    validate_information_submission,
)

from app.core.company_authorization import ensure_staff_company_scope
from app.core.dependencies import get_current_user, get_db_for_user, require_company_access, require_roles
from app.compliance.fact_provenance import business_date_today, fact_freshness_status
from app.core.entitlement import require_entitlement
from app.models.company import Company
from app.models.company_fact import CompanyFact
from app.models.compliance_calendar import ComplianceCalendarEvent
from app.models.enums import CalendarEventStatus, CalendarEventType
from app.models.legal_provenance import (
    LegalDeadlineDefinition,
    LegalRuleReleaseEvent,
    LegalRuleSourceMapping,
    LegalSource,
    LegalSourceAuthentication,
)
from app.models.rules import LegalRule
from app.services.legal_deadline_engine import DeadlineRule, calculate_deadline_candidate

router = APIRouter(prefix="/legal-provenance", tags=["Legal Source Provenance"])


MappingKind = Literal["RULE_BASIS", "DEADLINE_BASIS", "PENALTY_BASIS"]
ReleaseScope = Literal["SCORING", "DEADLINE"]
Decision = Literal["APPROVED", "REVOKED"]


class LegalPropositionApprovalRevocationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(min_length=20, max_length=4000)


class LegalPropositionApprovalCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reviewer_id: UUID
    approval_reference: str = Field(min_length=5, max_length=500)
    rationale: str = Field(min_length=20, max_length=4000)
    expires_at: datetime

    @field_validator("expires_at")
    @classmethod
    def require_future_timezone_aware_expiry(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("expires_at must include a timezone")
        if value <= datetime.now(timezone.utc):
            raise ValueError("expires_at must be in the future")
        return value

class SourceAuthenticationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    artifact_sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    authentication_status: Literal[
        "VERIFIED_PRIMARY_SOURCE", "AUTHENTICATED", "REJECTED", "REVOKED"
    ]
    authentication_method: str = Field(min_length=3, max_length=80)
    evidence_reference: str = Field(min_length=10, max_length=2000)

    @field_validator("evidence_reference")
    @classmethod
    def require_https_evidence(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("evidence_reference must be an absolute HTTPS URL")
        return value


class SourceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    source_key: str = Field(min_length=3, max_length=120)
    jurisdiction: str = Field(default="BD", min_length=2, max_length=20)
    instrument_title: str = Field(min_length=5, max_length=500)
    issuing_authority: str = Field(min_length=2, max_length=250)
    instrument_type: str = Field(min_length=2, max_length=80)
    official_url: str = Field(min_length=10, max_length=2000)
    citation: str = Field(min_length=5, max_length=2000)
    version_label: str = Field(min_length=1, max_length=120)
    publication_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    artifact_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    artifact_uri: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_artifact_pair(self):
        if (self.artifact_sha256 is None) != (self.artifact_uri is None):
            raise ValueError("artifact_sha256 and artifact_uri must be supplied together")
        if self.effective_to and self.effective_from and self.effective_to < self.effective_from:
            raise ValueError("effective_to cannot precede effective_from")
        return self

    @field_validator("official_url")
    @classmethod
    def require_https_reference(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("official_url must be an absolute HTTPS URL")
        return value

    @field_validator("artifact_uri")
    @classmethod
    def require_https_artifact_uri(cls, value: str | None) -> str | None:
        if value is not None:
            parsed = urlparse(value)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("artifact_uri must be an absolute HTTPS URI")
        return value


class MappingCreate(BaseModel):
    rule_id: str = Field(min_length=3, max_length=50)
    source_id: UUID
    mapping_kind: MappingKind
    provision_citation: str = Field(min_length=3, max_length=2000)
    rationale: str = Field(min_length=10, max_length=4000)


class MappingBulkCreate(BaseModel):
    """Explicit bulk import of rule/source mappings under one signed owner session."""

    mappings: list[MappingCreate] = Field(min_length=1, max_length=100)


class DeadlineDefinitionCreate(BaseModel):
    mapping_id: UUID
    event_type: str
    title: str = Field(min_length=3, max_length=300)
    trigger_fact_key: str = Field(min_length=2, max_length=120)
    period_label: str = Field(min_length=2, max_length=100)
    form: str = Field(min_length=1, max_length=40)
    anchor_event: str = Field(min_length=1, max_length=100)
    offset: int = Field(ge=0, le=36500)
    unit: Literal["DAYS", "CLEAR_DAYS", "MONTHS", "YEARS"]
    deadline_direction: Literal["AFTER_EVENT", "BEFORE_EVENT"] | None = None
    counting_convention: Literal["CALENDAR_DAYS", "CLEAR_DAYS"] | None = None
    adjustment: Literal["NONE", "FOLLOWING", "PRECEDING"] = "NONE"
    exclude_trigger_day: bool = True
    effective_from: date
    effective_to: date | None = None
    holiday_calendar_version: str | None = Field(default=None, max_length=100)
    holiday_source_citation: str | None = Field(default=None, max_length=2000)
    holidays: list[date] = Field(default_factory=list, max_length=500)

    @field_validator("event_type")
    @classmethod
    def known_event_type(cls, value: str) -> str:
        allowed = {item.value for item in CalendarEventType}
        if value not in allowed:
            raise ValueError(f"event_type must be one of {sorted(allowed)}")
        return value

class ProductOwnerDecision(BaseModel):
    rule_id: str = Field(min_length=3, max_length=50)
    mapping_id: UUID
    release_scope: ReleaseScope
    decision: Decision
    reason: str = Field(min_length=10, max_length=2000)
    deadline_definition_id: UUID | None = None


class ProductVersionAcceptanceRequest(BaseModel):
    version_label: str = Field(min_length=3, max_length=80)
    reason: str = Field(min_length=10, max_length=2000)


class DeadlinePreviewRequest(BaseModel):
    fact_id: UUID


async def _append_event(
    db: AsyncSession,
    *,
    event_type: str,
    actor_id: UUID,
    reason: str,
    rule_id: str | None = None,
    source_id: UUID | None = None,
    mapping_id: UUID | None = None,
    deadline_definition_id: UUID | None = None,
    release_scope: str | None = None,
    decision: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> LegalRuleReleaseEvent:
    # Serialize the global chain writer. The lock is transaction-scoped and
    # prevents two concurrent API requests from using the same predecessor.
    await db.execute(text("SELECT pg_advisory_xact_lock(741113, 1)"))
    previous = (
        await db.execute(
            select(LegalRuleReleaseEvent.event_hash)
            .order_by(LegalRuleReleaseEvent.sequence_no.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    created_at = datetime.now(timezone.utc)
    payload = {
        "event_type": event_type,
        "release_scope": release_scope,
        "decision": decision,
        "rule_id": rule_id,
        "source_id": str(source_id) if source_id else None,
        "mapping_id": str(mapping_id) if mapping_id else None,
        "deadline_definition_id": str(deadline_definition_id) if deadline_definition_id else None,
        "actor_id": str(actor_id),
        "reason": reason,
        "metadata": metadata or {},
        "previous_event_hash": previous,
        "created_at": created_at.isoformat(),
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    event = LegalRuleReleaseEvent(
        event_type=event_type,
        release_scope=release_scope,
        decision=decision,
        rule_id=rule_id,
        source_id=source_id,
        mapping_id=mapping_id,
        deadline_definition_id=deadline_definition_id,
        actor_id=actor_id,
        reason=reason,
        event_metadata=metadata or {},
        previous_event_hash=previous,
        event_hash=digest,
        created_at=created_at,
    )
    db.add(event)
    await db.flush()
    return event


def _source_state(source: LegalSource) -> str:
    # Recording a caller-supplied URI/hash is not proof that the artifact bytes
    # were fetched, checked or placed in immutable storage.
    return "ARTIFACT_REFERENCE_RECORDED" if source.artifact_sha256 else "REFERENCE_ONLY"


def _product_owner_acceptance_is_active(
    event: LegalRuleReleaseEvent | None,
    rule_id: str,
    current_source_authentication: LegalSourceAuthentication | None = None,
) -> bool:
    """Validate an immutable owner decision against the latest source-auth record."""
    if (
        event is None
        or event.event_type != "PRODUCT_OWNER_APPROVED"
        or event.decision != "APPROVED"
        or event.created_at is None
        or current_source_authentication is None
    ):
        return False
    metadata = event.event_metadata if isinstance(event.event_metadata, dict) else {}
    digest = metadata.get("source_artifact_sha256")
    auth_digest = metadata.get("source_authentication_artifact_sha256")
    return bool(
        metadata.get("reviewer_id")
        and metadata.get("reviewer_name")
        and metadata.get("accepted_rule_id") == rule_id
        and metadata.get("source_version")
        and isinstance(digest, str)
        and len(digest) == 64
        and all(character in "0123456789abcdef" for character in digest)
        and metadata.get("provision_citation")
        and metadata.get("effective_from")
        and metadata.get("mapping_rationale")
        and metadata.get("acceptance_rationale")
        and str(current_source_authentication.id) == str(metadata.get("source_authentication_id"))
        and current_source_authentication.source_id == event.source_id
        and current_source_authentication.authentication_status == "VERIFIED_PRIMARY_SOURCE"
        and current_source_authentication.artifact_sha256 == digest == auth_digest
        and str(current_source_authentication.authenticated_by) == metadata.get("source_authenticated_by")
        and str(current_source_authentication.authenticated_by) != str(event.actor_id)
        and current_source_authentication.authenticated_at.isoformat() == metadata.get("source_authenticated_at")
    )

# Curated official-register references. These are references only: no file bytes,
# amendments, provision interpretation or legal verification are inferred here.
BD_STARTER_SOURCE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "source_key": "BD-COMPANIES-ACT-1994",
        "jurisdiction": "BD",
        "instrument_title": "Companies Act, 1994",
        "issuing_authority": "Government of Bangladesh",
        "instrument_type": "ACT",
        "official_url": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
        "citation": "Act No. XVIII of 1994; published 12 September 1994",
        "version_label": "1994-base-text-amendment-chain-not-yet-reconciled",
        "publication_date": date(1994, 9, 12),
    },
    {
        "source_key": "BD-BSEC-CGC-2018",
        "jurisdiction": "BD",
        "instrument_title": "Corporate Governance Code, 2018",
        "issuing_authority": "Bangladesh Securities and Exchange Commission",
        "instrument_type": "CODE",
        "official_url": "https://sec.gov.bd/act-rules-and-regulations",
        "citation": "Corporate Governance Code, 2018; BSEC official regulations register",
        "version_label": "2018-base-code-official-register-reference",
    },
    {
        "source_key": "BD-BSEC-CGC-AMENDMENT-2023-11-20",
        "jurisdiction": "BD",
        "instrument_title": "Amendment to Corporate Governance Code, 2018",
        "issuing_authority": "Bangladesh Securities and Exchange Commission",
        "instrument_type": "NOTIFICATION",
        "official_url": "https://sec.gov.bd/act-rules-and-regulations",
        "citation": "BSEC notification of amendment to Corporate Governance Code, 2018; listed 20 November 2023",
        "version_label": "bsec-amendment-notification-2023-11-20",
        "publication_date": date(2023, 11, 20),
    },
    {
        "source_key": "BD-LABOUR-ACT-2006",
        "jurisdiction": "BD",
        "instrument_title": "Bangladesh Labour Act, 2006",
        "issuing_authority": "Government of Bangladesh",
        "instrument_type": "ACT",
        "official_url": "https://bdlaws.minlaw.gov.bd/act-details-952.html?lang=en",
        "citation": "Act No. XLII of 2006; published 11 October 2006",
        "version_label": "2006-base-text-amendment-chain-not-yet-reconciled",
        "publication_date": date(2006, 10, 11),
    },
    {
        "source_key": "BD-LABOUR-AMENDMENT-ACT-2026",
        "jurisdiction": "BD",
        "instrument_title": "Bangladesh Labour (Amendment) Act, 2026",
        "issuing_authority": "Government of Bangladesh; Ministry of Labour and Employment",
        "instrument_type": "ACT",
        "official_url": "https://mole.gov.bd/pages/legislative-informations",
        "citation": "Ministry of Labour legislative information entry; published 16 April 2026",
        "version_label": "ministry-listing-publication-2026-04-16",
        "publication_date": date(2026, 4, 16),
    },
    {
        "source_key": "BD-INCOME-TAX-ACT-2023-AUTHENTIC-EN-2025",
        "jurisdiction": "BD",
        "instrument_title": "Income Tax Act, 2023 — Authentic English Text",
        "issuing_authority": "National Board of Revenue",
        "instrument_type": "ACT",
        "official_url": "https://nbr.gov.bd/uploads/acts/3190-SRO-404-NBR-16_October_2025(10455-10741).pdf",
        "citation": "Act No. XII of 2023; S.R.O. No. 404-Law/2025; notification dated 8 October 2025, Gazette published 16 October 2025",
        "version_label": "authentic-english-text-sro-404-2025-10-16",
        "publication_date": date(2025, 10, 16),
    },
    {
        "source_key": "BD-FINANCE-ACT-2026",
        "jurisdiction": "BD",
        "instrument_title": "Finance Act, 2026",
        "issuing_authority": "Government of Bangladesh; National Board of Revenue register",
        "instrument_type": "ACT",
        "official_url": "https://nbr.gov.bd/uploads/acts/Finance_Act_2026.pdf",
        "citation": "Finance Act, 2026; NBR register date 6 July 2026",
        "version_label": "finance-act-2026-nbr-publication-2026-07-06",
        "publication_date": date(2026, 7, 6),
    },
    {
        "source_key": "BD-VAT-SD-ACT-2012-AUTHENTIC-EN-2025",
        "jurisdiction": "BD",
        "instrument_title": "Value Added Tax and Supplementary Duty Act, 2012 — Authentic English Text",
        "issuing_authority": "Government of Bangladesh; National Board of Revenue",
        "instrument_type": "ACT",
        "official_url": "https://bdlaws.minlaw.gov.bd/upload/act/2026-01-18-15-14-21-72.-Value-Added-Tax-and-Supplementary-Duty-Act%2C-2012.pdf",
        "citation": "Act No. XLVII of 2012; S.R.O. No. 440-Law/2025/326-Mushak dated 5 November 2025",
        "version_label": "authentic-english-text-sro-440-2025-11-05",
        "publication_date": date(2025, 11, 5),
    },
    {
        "source_key": "BD-FOREIGN-EXCHANGE-REGULATION-ACT-1947",
        "jurisdiction": "BD",
        "instrument_title": "Foreign Exchange Regulation Act, 1947",
        "issuing_authority": "Government of Bangladesh",
        "instrument_type": "ACT",
        "official_url": "https://bdlaws.minlaw.gov.bd/act-print-218.html",
        "citation": "Act No. VII of 1947; dated 11 March 1947",
        "version_label": "1947-base-text-amendment-chain-not-yet-reconciled",
        "publication_date": date(1947, 3, 11),
    },
    {
        "source_key": "BD-STAMP-ACT-1899",
        "jurisdiction": "BD",
        "instrument_title": "Stamp Act, 1899",
        "issuing_authority": "Government of Bangladesh",
        "instrument_type": "ACT",
        "official_url": "https://bdlaws.minlaw.gov.bd/act-print-77.html",
        "citation": "Act No. II of 1899; dated 27 January 1899",
        "version_label": "1899-base-text-schedule-and-amendment-chain-not-yet-reconciled",
        "publication_date": date(1899, 1, 27),
    },
)


class StarterSourceImport(BaseModel):
    source_keys: list[str] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=10, max_length=2000)


@router.get("/starter-sources", dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def get_starter_source_catalog(
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Return vetted official-register references and registration state."""
    existing = (
        await db.execute(select(LegalSource.source_key, LegalSource.version_label))
    ).all()
    existing_keys = {(key, version) for key, version in existing}
    return [
        {
            **{
                key: (value.isoformat() if isinstance(value, date) else value)
                for key, value in candidate.items()
            },
            "registration_state": (
                "REGISTERED" if (candidate["source_key"], candidate["version_label"]) in existing_keys
                else "NOT_REGISTERED"
            ),
            "artifact_state": "REFERENCE_ONLY",
            "artifact_bytes_checked": False,
            "rule_mappings_created": False,
            "owner_approval_created": False,
        }
        for candidate in BD_STARTER_SOURCE_CATALOG
    ]


@router.post("/starter-sources/register", status_code=201,
             dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def register_starter_source_references(
    body: StarterSourceImport,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Explicit, idempotent owner action; imports references only, never approvals."""
    catalog = {item["source_key"]: item for item in BD_STARTER_SOURCE_CATALOG}
    unknown = sorted(set(body.source_keys) - set(catalog))
    if unknown:
        raise HTTPException(422, f"Unknown starter source keys: {unknown}")

    results = []
    for source_key in dict.fromkeys(body.source_keys):
        candidate = catalog[source_key]
        existing = (
            await db.execute(
                select(LegalSource).where(
                    LegalSource.source_key == source_key,
                    LegalSource.version_label == candidate["version_label"],
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            results.append({
                "source_key": source_key,
                "source_id": str(existing.id),
                "state": "ALREADY_REGISTERED",
            })
            continue

        source_values = dict(candidate)
        source = LegalSource(
            **source_values,
            created_by=current_user.id,
            # Starter entries are references only. No hash/URI is fabricated.
            artifact_sha256=None,
            artifact_uri=None,
        )
        db.add(source)
        await db.flush()
        event = await _append_event(
            db,
            event_type="SOURCE_REGISTERED",
            actor_id=current_user.id,
            reason=body.reason,
            source_id=source.id,
            metadata={
                "source_key": source_key,
                "version_label": source.version_label,
                "registration_method": "EXPLICIT_SUPER_ADMIN_STARTER_CATALOG_SELECTION",
                "source_state": "REFERENCE_ONLY",
                "artifact_bytes_checked": False,
                "rule_mappings_created": False,
                "owner_approval_created": False,
            },
        )
        results.append({
            "source_key": source_key,
            "source_id": str(source.id),
            "event_id": str(event.id),
            "event_hash": event.event_hash,
            "state": "SOURCE_REGISTERED_REFERENCE_ONLY",
        })

    return {
        "registered": sum(item["state"] == "SOURCE_REGISTERED_REFERENCE_ONLY" for item in results),
        "already_registered": sum(item["state"] == "ALREADY_REGISTERED" for item in results),
        "sources": results,
        "legal_verification_status_changed": False,
        "rule_mappings_created": False,
        "product_owner_approval_created": False,
    }


@router.post("/sources", status_code=201, dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def register_source(
    body: SourceCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    if (body.artifact_sha256 is None) != (body.artifact_uri is None):
        raise HTTPException(422, "artifact_sha256 and artifact_uri must be supplied together")
    if body.effective_to and body.effective_from and body.effective_to < body.effective_from:
        raise HTTPException(422, "effective_to cannot precede effective_from")
    exists = (
        await db.execute(
            select(LegalSource.id).where(
                LegalSource.source_key == body.source_key,
                LegalSource.version_label == body.version_label,
            )
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(409, "This source_key/version_label is already registered")
    source = LegalSource(**body.model_dump(), created_by=current_user.id)
    db.add(source)
    await db.flush()
    event = await _append_event(
        db,
        event_type="SOURCE_REGISTERED",
        actor_id=current_user.id,
        reason=f"Registered source reference: {body.instrument_title}",
        source_id=source.id,
        metadata={
            "source_key": body.source_key,
            "version_label": body.version_label,
            "source_state": _source_state(source),
            "official_url": body.official_url,
            "artifact_hash_recorded": bool(body.artifact_sha256),
            "artifact_bytes_independently_checked": False,
        },
    )
    return {
        "source_id": str(source.id),
        "source_state": _source_state(source),
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "note": "Source reference registered; this does not set legal verification to VERIFIED.",
    }


@router.post(
    "/propositions/{rule_id}/approval/revoke",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def revoke_legal_proposition_approval(
    rule_id: str,
    body: LegalPropositionApprovalRevocationCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Append a review-required successor so a revoked approval can never fall back."""
    from canonical_architecture.rjsc_scope import RJSC_IN_SCOPE_RULE_IDS
    from app.rule_engine.engine import PRODUCT_SCORING_RULE_IDS

    if rule_id not in PRODUCT_SCORING_RULE_IDS.intersection(RJSC_IN_SCOPE_RULE_IDS):
        raise HTTPException(409, "Approval revocation is restricted to in-scope RJSC scoring rules.")
    await db.execute(text("SELECT pg_advisory_xact_lock(918273645)"))
    latest_result = await db.execute(
        text(
            "SELECT to_jsonb(v) AS payload "
            "FROM public.legal_proposition_versions AS v "
            "WHERE v.rule_id = :rule_id "
            "ORDER BY v.revision DESC, v.created_at DESC, v.id DESC "
            "LIMIT 1 FOR UPDATE"
        ),
        {"rule_id": rule_id},
    )
    latest_row = latest_result.mappings().one_or_none()
    if latest_row is None:
        raise HTTPException(404, "No persisted legal-proposition revision exists for this rule.")
    payload = dict(latest_row["payload"])
    adjudication = dict(payload.get("adjudication") or {})
    if payload.get("validation_state") != "VALIDATED" or adjudication.get("status") != "APPROVED":
        raise HTTPException(409, "The latest proposition revision has no active legal approval to revoke.")
    adjudication.update({
        "status": "REVOKED",
        "revoked_by": str(current_user.id),
        "revoked_at": datetime.now(timezone.utc).isoformat(),
        "revocation_reason": body.reason,
    })
    insert_result = await db.execute(
        text(
            "INSERT INTO public.legal_proposition_versions ("
            "rule_id, revision, schema_version, proposition_text, validation_state, "
            "authority, applicability, conditions, dependencies, dependency_mapping_status, "
            "temporal, exceptions, interpretive_uncertainty, uncertainty_assessment_status, "
            "evidence_links, contradictory_evidence, contradiction_assessment_status, "
            "adjudication, supersedes_id, created_by, required_fact_keys, required_evidence_roles, "
            "temporal_versions, event_date_mapping) VALUES ("
            ":rule_id, :revision, :schema_version, :proposition_text, 'REVIEW_REQUIRED', "
            "CAST(:authority AS jsonb), CAST(:applicability AS jsonb), CAST(:conditions AS jsonb), "
            "CAST(:dependencies AS jsonb), :dependency_mapping_status, CAST(:temporal AS jsonb), "
            "CAST(:exceptions AS jsonb), CAST(:interpretive_uncertainty AS jsonb), :uncertainty_assessment_status, "
            "CAST(:evidence_links AS jsonb), CAST(:contradictory_evidence AS jsonb), :contradiction_assessment_status, "
            "CAST(:adjudication AS jsonb), :supersedes_id, :created_by, CAST(:required_fact_keys AS jsonb), "
            "CAST(:required_evidence_roles AS jsonb), CAST(:temporal_versions AS jsonb), "
            "CAST(:event_date_mapping AS jsonb)) RETURNING id, revision"
        ),
        {
            "rule_id": rule_id,
            "revision": int(payload["revision"]) + 1,
            "schema_version": payload["schema_version"],
            "proposition_text": payload.get("proposition_text"),
            "authority": json.dumps(payload.get("authority") or {}),
            "applicability": json.dumps(payload.get("applicability") or {}),
            "conditions": json.dumps(payload.get("conditions") or []),
            "dependencies": json.dumps(payload.get("dependencies") or []),
            "dependency_mapping_status": payload.get("dependency_mapping_status", "UNRESOLVED"),
            "temporal": json.dumps(payload.get("temporal") or {}),
            "exceptions": json.dumps(payload.get("exceptions") or []),
            "interpretive_uncertainty": json.dumps(payload.get("interpretive_uncertainty") or []),
            "uncertainty_assessment_status": payload.get("uncertainty_assessment_status", "UNRESOLVED"),
            "evidence_links": json.dumps(payload.get("evidence_links") or []),
            "contradictory_evidence": json.dumps(payload.get("contradictory_evidence") or []),
            "contradiction_assessment_status": payload.get("contradiction_assessment_status", "NOT_ASSESSED"),
            "adjudication": json.dumps(adjudication),
            "supersedes_id": payload["id"],
            "created_by": current_user.id,
            "required_fact_keys": json.dumps(payload.get("required_fact_keys") or []),
            "required_evidence_roles": json.dumps(payload.get("required_evidence_roles") or []),
            "temporal_versions": json.dumps(payload.get("temporal_versions") or []),
            "event_date_mapping": json.dumps(payload.get("event_date_mapping") or {}),
        },
    )
    inserted = insert_result.mappings().one()
    event = await _append_event(
        db,
        event_type="LEGAL_PROPOSITION_APPROVAL_REVOKED",
        actor_id=current_user.id,
        reason=body.reason,
        source_id=None,
        metadata={
            "rule_id": rule_id,
            "revoked_proposition_version_id": str(payload["id"]),
            "successor_proposition_version_id": str(inserted["id"]),
            "revision": inserted["revision"],
            "approval_reference": adjudication.get("approval_reference"),
            "reviewer_id": adjudication.get("reviewer_id"),
            "revocation_reason": body.reason,
            "scoring_release_authorized": False,
        },
    )
    return {
        "rule_id": rule_id,
        "revision": inserted["revision"],
        "validation_state": "REVIEW_REQUIRED",
        "approval_status": "REVOKED",
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "scoring_release_authorized": False,
    }


@router.post(
    "/propositions/{rule_id}/approval",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def record_legal_proposition_approval(
    rule_id: str,
    body: LegalPropositionApprovalCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Append a qualified review approval bound to one immutable proposition revision."""
    from app.services.legal_proposition_runtime import _source_authentication_is_current
    from canonical_architecture.legal_proposition import _temporal_versions_are_resolved
    from canonical_architecture.rjsc_scope import RJSC_IN_SCOPE_RULE_IDS
    from app.rule_engine.engine import PRODUCT_SCORING_RULE_IDS

    required_scoring_rules = PRODUCT_SCORING_RULE_IDS.intersection(RJSC_IN_SCOPE_RULE_IDS)
    if rule_id not in required_scoring_rules:
        raise HTTPException(409, "Legal scoring approval is restricted to in-scope RJSC private-limited rules.")
    if body.reviewer_id == current_user.id:
        raise HTTPException(403, "The approval recorder and qualified legal reviewer must be different users.")
    now = datetime.now(timezone.utc)
    if body.expires_at <= now:
        raise HTTPException(422, "Approval expiry must be in the future.")

    # Approval is a writer: take the exclusive barrier before reading the
    # latest revision. The shared snapshot helper is reserved for evaluators.
    # The INSERT trigger takes this same transaction lock re-entrantly.
    await db.execute(text("SELECT pg_advisory_xact_lock(918273645)"))
    latest_result = await db.execute(
        text(
            "SELECT to_jsonb(v) AS payload "
            "FROM public.legal_proposition_versions AS v "
            "WHERE v.rule_id = :rule_id "
            "ORDER BY v.revision DESC, v.created_at DESC, v.id DESC "
            "LIMIT 1 FOR UPDATE"
        ),
        {"rule_id": rule_id},
    )
    latest_row = latest_result.mappings().one_or_none()
    if latest_row is None:
        raise HTTPException(404, "No persisted legal-proposition candidate exists for this rule.")
    payload = dict(latest_row["payload"])
    if payload.get("validation_state") == "VALIDATED":
        raise HTTPException(409, "The latest proposition revision is already validated; create a new candidate revision first.")
    if payload.get("created_by") is None or str(payload.get("created_by")) == str(current_user.id):
        raise HTTPException(409, "The approval recorder must be independent of the proposition candidate author.")

    qualification_result = await db.execute(
        text(
            "SELECT to_jsonb(q) AS qualification "
            "FROM public.legal_reviewer_qualification_registry AS q "
            "WHERE q.reviewer_id = :reviewer_id AND q.verification_status = 'VERIFIED' "
            "ORDER BY q.verified_at DESC, q.qualification_reference ASC LIMIT 1"
        ),
        {"reviewer_id": body.reviewer_id},
    )
    qualification_row = qualification_result.mappings().one_or_none()
    if qualification_row is None:
        raise HTTPException(409, "The named legal reviewer has no current verified qualification record.")
    qualification = dict(qualification_row["qualification"])
    verifier_id = qualification.get("verified_by")
    if (
        not verifier_id
        or str(verifier_id) in {str(body.reviewer_id), str(current_user.id)}
        or not qualification.get("qualification_reference")
        or not re.fullmatch(r"[0-9a-fA-F]{64}", str(qualification.get("qualification_source_sha256") or ""))
    ):
        raise HTTPException(409, "Reviewer qualification is incomplete or not independently verified.")

    authority = dict(payload.get("authority") or {})
    temporal = dict(payload.get("temporal") or {})
    temporal_versions = payload.get("temporal_versions") or []
    event_date_mapping = dict(payload.get("event_date_mapping") or {})
    applicability = dict(payload.get("applicability") or {})
    source_uri = urlparse(str(authority.get("official_uri") or ""))
    source_digest = str(authority.get("source_sha256") or "")
    if (
        source_uri.scheme not in {"http", "https"}
        or not source_uri.netloc
        or not re.fullmatch(r"[0-9a-fA-F]{64}", source_digest)
    ):
        raise HTTPException(409, "The candidate lacks a usable primary-source URI or SHA-256.")
    if (
        temporal.get("interval_status") != "RESOLVED"
        or not temporal.get("effective_from")
        or event_date_mapping.get("status") != "RESOLVED"
        or not event_date_mapping.get("selected_fact_key")
        or applicability.get("mapping_status") != "RESOLVED"
        or payload.get("dependency_mapping_status") != "RESOLVED"
        or payload.get("uncertainty_assessment_status") != "RESOLVED"
        or payload.get("contradiction_assessment_status") != "ASSESSED"
    ):
        raise HTTPException(409, "The candidate has unresolved applicability, dependencies, uncertainty, contradiction or event-date mapping.")

    source_refs = authority.get("source_record_ids") or []
    primary_source_ref = authority.get("primary_source_record_id") or (source_refs[0] if len(source_refs) == 1 else None)
    if not primary_source_ref:
        raise HTTPException(409, "A unique primary source record must be identified before legal approval.")
    if str(primary_source_ref) not in {str(item) for item in source_refs}:
        raise HTTPException(
            409,
            "The primary source record must be included in the candidate's authenticated source-record set.",
        )
    mapping_result = await db.execute(
        text(
            "SELECT m.id, m.source_id, m.mapping_kind, m.provision_citation "
            "FROM public.legal_rule_source_mappings AS m "
            "JOIN public.legal_sources AS ls ON ls.id = m.source_id "
            "WHERE m.rule_id = :rule_id "
            "AND (ls.id::text = :source_ref OR ls.source_key = :source_ref) "
            "AND lower(coalesce(ls.artifact_sha256, '')) = lower(:source_hash)"
        ),
        {
            "rule_id": rule_id,
            "source_ref": str(primary_source_ref),
            "source_hash": str(authority.get("source_sha256") or ""),
        },
    )
    mappings = mapping_result.mappings().all()
    if len(mappings) != 1 or not str(mappings[0]["provision_citation"] or "").strip():
        raise HTTPException(409, "A unique exact statutory-provision mapping to the authenticated primary source is required.")
    mapping = dict(mappings[0])
    existing_citation = authority.get("provision_citation")
    if existing_citation and str(existing_citation).strip() != str(mapping["provision_citation"]).strip():
        raise HTTPException(409, "The proposition provision citation conflicts with the persisted rule-to-source mapping.")
    authority["provision_citation"] = mapping["provision_citation"]
    authority["mapping_id"] = str(mapping["id"])
    authority["mapping_kind"] = mapping["mapping_kind"]
    authority["authentication_status"] = "VERIFIED_PRIMARY_SOURCE"

    temporal_versions = [
        {**dict(version), "source_authentication_status": "VERIFIED_PRIMARY_SOURCE"}
        for version in temporal_versions
    ]
    adjudication = dict(payload.get("adjudication") or {})
    adjudication.update({
        "status": "APPROVED",
        "reviewer_id": str(body.reviewer_id),
        "reviewer_qualification_verified": True,
        "reviewer_qualification_evidence_ref": qualification["qualification_reference"],
        "reviewer_qualification_source_sha256": qualification["qualification_source_sha256"],
        "reviewer_qualification_verified_by": str(verifier_id),
        "reviewer_qualification_verified_at": qualification["verified_at"].isoformat() if hasattr(qualification["verified_at"], "isoformat") else str(qualification["verified_at"]),
        "rationale": body.rationale,
        "approved_rule_id": rule_id,
        "approved_mapping_id": str(mapping["id"]),
        "approved_provision_citation": str(mapping["provision_citation"]),
        "approved_by": str(body.reviewer_id),
        "approved_source_sha256": str(authority["source_sha256"]).lower(),
        "approved_effective_from": str(temporal["effective_from"]),
        "approved_effective_to_exclusive": temporal.get("effective_to_exclusive"),
        "approved_temporal_versions": [
            {
                "version_id": version.get("version_id"),
                "source_record_id": version.get("source_record_id"),
                "source_sha256": str(version.get("source_sha256") or "").lower(),
                "effective_from": version.get("effective_from"),
                "effective_to_exclusive": version.get("effective_to_exclusive"),
            }
            for version in temporal_versions
        ],
        "approval_reference": body.approval_reference,
        "approved_at": now.isoformat(),
        "expires_at": body.expires_at.astimezone(timezone.utc).isoformat(),
    })
    candidate_author_id = payload.get("created_by")
    if not candidate_author_id:
        raise HTTPException(
            409,
            "The proposition candidate has no preserved author identity; independent approval is unavailable.",
        )
    auth_payload = {
        **payload,
        # Keep the original proposition author distinct from the approval recorder.
        "created_by": str(candidate_author_id),
        "authority": authority,
        "temporal_versions": temporal_versions,
        "adjudication": adjudication,
    }
    if not await _source_authentication_is_current(db, auth_payload):
        raise HTTPException(409, "Every primary and historical source artifact must have current independent primary-source authentication.")
    if not _temporal_versions_are_resolved(tuple(temporal_versions)):
        raise HTTPException(409, "Every historical source version must have a resolved, independently authenticated legal-effect interval.")

    next_revision = int(payload["revision"]) + 1
    insert_result = await db.execute(
        text(
            "INSERT INTO public.legal_proposition_versions ("
            "rule_id, revision, schema_version, proposition_text, validation_state, "
            "authority, applicability, conditions, dependencies, dependency_mapping_status, "
            "temporal, exceptions, interpretive_uncertainty, uncertainty_assessment_status, "
            "evidence_links, contradictory_evidence, contradiction_assessment_status, "
            "adjudication, supersedes_id, created_by, required_fact_keys, required_evidence_roles, "
            "temporal_versions, event_date_mapping) VALUES ("
            ":rule_id, :revision, :schema_version, :proposition_text, 'VALIDATED', "
            "CAST(:authority AS jsonb), CAST(:applicability AS jsonb), CAST(:conditions AS jsonb), "
            "CAST(:dependencies AS jsonb), :dependency_mapping_status, CAST(:temporal AS jsonb), "
            "CAST(:exceptions AS jsonb), CAST(:interpretive_uncertainty AS jsonb), :uncertainty_assessment_status, "
            "CAST(:evidence_links AS jsonb), CAST(:contradictory_evidence AS jsonb), :contradiction_assessment_status, "
            "CAST(:adjudication AS jsonb), :supersedes_id, :created_by, CAST(:required_fact_keys AS jsonb), "
            "CAST(:required_evidence_roles AS jsonb), CAST(:temporal_versions AS jsonb), "
            "CAST(:event_date_mapping AS jsonb)) RETURNING id, revision"
        ),
        {
            "rule_id": rule_id,
            "revision": next_revision,
            "schema_version": payload["schema_version"],
            "proposition_text": payload["proposition_text"],
            "authority": json.dumps(authority),
            "applicability": json.dumps(applicability),
            "conditions": json.dumps(payload.get("conditions") or []),
            "dependencies": json.dumps(payload.get("dependencies") or []),
            "dependency_mapping_status": payload["dependency_mapping_status"],
            "temporal": json.dumps(temporal),
            "exceptions": json.dumps(payload.get("exceptions") or []),
            "interpretive_uncertainty": json.dumps(payload.get("interpretive_uncertainty") or []),
            "uncertainty_assessment_status": payload["uncertainty_assessment_status"],
            "evidence_links": json.dumps(payload.get("evidence_links") or []),
            "contradictory_evidence": json.dumps(payload.get("contradictory_evidence") or []),
            "contradiction_assessment_status": payload["contradiction_assessment_status"],
            "adjudication": json.dumps(adjudication),
            "supersedes_id": payload["id"],
            "created_by": current_user.id,
            "required_fact_keys": json.dumps(payload.get("required_fact_keys") or []),
            "required_evidence_roles": json.dumps(payload.get("required_evidence_roles") or []),
            "temporal_versions": json.dumps(temporal_versions),
            "event_date_mapping": json.dumps(event_date_mapping),
        },
    )
    inserted = insert_result.mappings().one()
    event = await _append_event(
        db,
        event_type="LEGAL_PROPOSITION_APPROVED",
        actor_id=current_user.id,
        reason=body.rationale,
        source_id=mapping["source_id"],
        metadata={
            "rule_id": rule_id,
            "proposition_version_id": str(inserted["id"]),
            "revision": inserted["revision"],
            "reviewer_id": str(body.reviewer_id),
            "reviewer_qualification_reference": qualification["qualification_reference"],
            "approval_reference": body.approval_reference,
            "source_sha256": adjudication["approved_source_sha256"],
            "effective_from": adjudication["approved_effective_from"],
            "effective_to_exclusive": adjudication["approved_effective_to_exclusive"],
            "temporal_version_count": len(temporal_versions),
            "source_authentication_required": True,
            "source_authentication_checked": True,
            "legal_approval_created": True,
            "scoring_release_authorized": False,
        },
    )
    return {
        "proposition_version_id": str(inserted["id"]),
        "rule_id": rule_id,
        "revision": inserted["revision"],
        "validation_state": "VALIDATED",
        "reviewer_id": str(body.reviewer_id),
        "approved_source_sha256": adjudication["approved_source_sha256"],
        "approved_effective_from": adjudication["approved_effective_from"],
        "approved_effective_to_exclusive": adjudication["approved_effective_to_exclusive"],
        "expires_at": adjudication["expires_at"],
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "scoring_release_authorized": False,
    }

@router.post(
    "/sources/{source_id}/authentication",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def authenticate_legal_source(
    source_id: UUID,
    body: SourceAuthenticationCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Record independent source authenticity; never create legal approval."""
    source = (
        await db.execute(
            select(LegalSource)
            .where(LegalSource.id == source_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(404, "Legal source not found")
    if not source.artifact_sha256 or not source.artifact_uri:
        raise HTTPException(
            409,
            "Source bytes must be captured and linked before authenticity can be recorded.",
        )
    if body.artifact_sha256.lower() != source.artifact_sha256.lower():
        raise HTTPException(409, "Authentication digest does not match the registered artifact.")
    if source.created_by == current_user.id:
        raise HTTPException(
            403,
            "Source registration and source authentication must be performed by different users.",
        )
    existing = (
        await db.execute(
            select(LegalSourceAuthentication)
            .where(
                LegalSourceAuthentication.source_id == source.id,
                LegalSourceAuthentication.artifact_sha256 == body.artifact_sha256.lower(),
            )
            .order_by(
                LegalSourceAuthentication.created_at.desc(),
                LegalSourceAuthentication.id.desc(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if body.authentication_status == "REVOKED" and (
        existing is None
        or existing.authentication_status not in {"VERIFIED_PRIMARY_SOURCE", "AUTHENTICATED"}
    ):
        raise HTTPException(409, "There is no current verified source authentication to revoke.")
    authentication = LegalSourceAuthentication(
        source_id=source.id,
        artifact_sha256=body.artifact_sha256.lower(),
        authentication_status=body.authentication_status,
        authentication_method=body.authentication_method,
        evidence_reference=body.evidence_reference,
        authenticated_by=current_user.id,
        authenticated_at=datetime.now(timezone.utc),
    )
    db.add(authentication)
    await db.flush()
    event = await _append_event(
        db,
        event_type="SOURCE_AUTHENTICATION_RECORDED",
        actor_id=current_user.id,
        reason=f"Source authenticity status: {body.authentication_status}",
        source_id=source.id,
        metadata={
            "authentication_id": str(authentication.id),
            "artifact_sha256": authentication.artifact_sha256,
            "authentication_status": authentication.authentication_status,
            "authentication_method": authentication.authentication_method,
            "evidence_reference": authentication.evidence_reference,
            "authenticated_at": authentication.authenticated_at.isoformat(),
            "legal_approval_created": False,
            "scoring_release_changed": False,
        },
    )
    return {
        "authentication_id": str(authentication.id),
        "source_id": str(source.id),
        "artifact_sha256": authentication.artifact_sha256,
        "authentication_status": authentication.authentication_status,
        "authenticated_by": str(authentication.authenticated_by),
        "authenticated_at": authentication.authenticated_at.isoformat(),
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "legal_approval_created": False,
    }


@router.post("/mappings", status_code=201, dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def map_rule_to_source(
    body: MappingCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    rule = (
        await db.execute(select(LegalRule).where(LegalRule.rule_id == body.rule_id))
    ).scalar_one_or_none()
    if rule is None:
        raise HTTPException(404, "Legal rule not found")
    source = (
        await db.execute(select(LegalSource).where(LegalSource.id == body.source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(404, "Registered source not found")
    mapping = LegalRuleSourceMapping(
        **body.model_dump(),
        created_by=current_user.id,
    )
    db.add(mapping)
    await db.flush()
    event = await _append_event(
        db,
        event_type="RULE_SOURCE_MAPPED",
        actor_id=current_user.id,
        reason=f"Mapped {body.rule_id} to {source.instrument_title}",
        rule_id=body.rule_id,
        source_id=source.id,
        mapping_id=mapping.id,
        metadata={
            "mapping_kind": body.mapping_kind,
            "provision_citation": body.provision_citation,
            "rationale": body.rationale,
        },
    )
    return {
        "mapping_id": str(mapping.id),
        "rule_id": mapping.rule_id,
        "source_id": str(mapping.source_id),
        "event_id": str(event.id),
        "event_hash": event.event_hash,
    }


@router.post(
    "/mappings/bulk",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def bulk_map_rules_to_sources(
    body: MappingBulkCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Import explicit mappings atomically; append one actor-bound event per new row.

    This endpoint never infers citations, source versions, owner approval or legal
    verification. It only persists the exact mapping data supplied by a signed
    SUPER_ADMIN after confirming that every referenced rule and source exists.
    """
    # Serialize bulk identity checks so retries remain idempotent.
    await db.execute(text("SELECT pg_advisory_xact_lock(741113, 2)"))

    rule_ids = sorted({item.rule_id for item in body.mappings})
    source_ids = sorted({item.source_id for item in body.mappings}, key=str)
    rules = (
        await db.execute(select(LegalRule).where(LegalRule.rule_id.in_(rule_ids)))
    ).scalars().all()
    sources = (
        await db.execute(select(LegalSource).where(LegalSource.id.in_(source_ids)))
    ).scalars().all()
    rules_by_id = {row.rule_id: row for row in rules}
    sources_by_id = {row.id: row for row in sources}
    missing_rules = sorted(set(rule_ids) - set(rules_by_id))
    missing_sources = sorted(str(item) for item in set(source_ids) - set(sources_by_id))
    if missing_rules or missing_sources:
        raise HTTPException(
            422,
            {
                "message": "Bulk mapping rejected before any row was inserted.",
                "missing_rule_ids": missing_rules,
                "missing_source_ids": missing_sources,
            },
        )

    seen: set[tuple[str, UUID, str, str]] = set()
    results: list[dict[str, Any]] = []
    created = 0
    existing_count = 0
    for item in body.mappings:
        identity = (
            item.rule_id,
            item.source_id,
            item.mapping_kind,
            item.provision_citation.strip(),
        )
        if identity in seen:
            existing_count += 1
            results.append({
                "rule_id": item.rule_id,
                "source_id": str(item.source_id),
                "state": "DUPLICATE_IN_REQUEST",
            })
            continue
        seen.add(identity)
        existing = (
            await db.execute(
                select(LegalRuleSourceMapping).where(
                    LegalRuleSourceMapping.rule_id == item.rule_id,
                    LegalRuleSourceMapping.source_id == item.source_id,
                    LegalRuleSourceMapping.mapping_kind == item.mapping_kind,
                    LegalRuleSourceMapping.provision_citation == item.provision_citation,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            existing_count += 1
            results.append({
                "rule_id": item.rule_id,
                "source_id": str(item.source_id),
                "mapping_id": str(existing.id),
                "state": "ALREADY_MAPPED",
            })
            continue

        mapping = LegalRuleSourceMapping(
            **item.model_dump(),
            created_by=current_user.id,
        )
        db.add(mapping)
        await db.flush()
        source = sources_by_id[item.source_id]
        event = await _append_event(
            db,
            event_type="RULE_SOURCE_MAPPED",
            actor_id=current_user.id,
            reason=f"Bulk mapped {item.rule_id} to {source.instrument_title}",
            rule_id=item.rule_id,
            source_id=source.id,
            mapping_id=mapping.id,
            metadata={
                "mapping_kind": item.mapping_kind,
                "provision_citation": item.provision_citation,
                "rationale": item.rationale,
                "registration_method": "SIGNED_SUPER_ADMIN_BULK_IMPORT",
                "source_version": source.version_label,
            },
        )
        created += 1
        results.append({
            "rule_id": item.rule_id,
            "source_id": str(source.id),
            "mapping_id": str(mapping.id),
            "event_id": str(event.id),
            "event_hash": event.event_hash,
            "state": "RULE_SOURCE_MAPPED",
        })

    return {
        "created": created,
        "already_present_or_duplicate": existing_count,
        "results": results,
        "product_owner_approval_created": False,
        "legal_verification_status_changed": False,
    }


@router.post("/deadlines/definitions", status_code=201, dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def register_deadline_definition(
    body: DeadlineDefinitionCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    if body.effective_to and body.effective_to < body.effective_from:
        raise HTTPException(422, "effective_to cannot precede effective_from")
    if body.holidays and not (body.holiday_calendar_version and body.holiday_source_citation):
        raise HTTPException(422, "Holiday dates require a versioned calendar and source citation")
    mapping = (
        await db.execute(
            select(LegalRuleSourceMapping).where(
                LegalRuleSourceMapping.id == body.mapping_id,
                LegalRuleSourceMapping.mapping_kind == "DEADLINE_BASIS",
            )
        )
    ).scalar_one_or_none()
    if mapping is None:
        raise HTTPException(422, "A DEADLINE_BASIS source mapping is required")
    from canonical_architecture.rjsc_scope import RJSC_DEADLINE_RULE_IDS
    if mapping.rule_id not in RJSC_DEADLINE_RULE_IDS:
        raise HTTPException(409, "Only an explicitly registered RJSC deadline rule can receive a deadline definition.")
    source = (
        await db.execute(select(LegalSource).where(LegalSource.id == mapping.source_id))
    ).scalar_one_or_none()
    if source is None or not source.official_url or not source.official_url.startswith("https://"):
        raise HTTPException(422, "A source-linked HTTPS authority reference is required.")
    direction = body.deadline_direction or (
        "BEFORE_EVENT" if body.unit == "CLEAR_DAYS" else "AFTER_EVENT"
    )
    convention = body.counting_convention or (
        "CLEAR_DAYS" if body.unit == "CLEAR_DAYS" else "CALENDAR_DAYS"
    )
    if body.unit == "CLEAR_DAYS" and (direction != "BEFORE_EVENT" or convention != "CLEAR_DAYS"):
        raise HTTPException(422, "CLEAR_DAYS requires BEFORE_EVENT direction and CLEAR_DAYS counting.")
    if convention == "CLEAR_DAYS" and direction != "BEFORE_EVENT":
        raise HTTPException(422, "CLEAR_DAYS counting is valid only before the event.")
    definition = LegalDeadlineDefinition(
        rule_id=mapping.rule_id,
        source_id=mapping.source_id,
        mapping_id=mapping.id,
        event_type=body.event_type,
        title=body.title,
        trigger_fact_key=body.trigger_fact_key,
        period_label=body.period_label,
        form=body.form,
        anchor_event=body.anchor_event,
        deadline_days=body.offset if body.unit in {"DAYS", "CLEAR_DAYS"} else None,
        deadline_direction=direction,
        counting_convention=convention,
        statutory_section=mapping.provision_citation,
        source_url=source.official_url,
        scope="RJSC_PRIVATE_LTD",
        enabled=False,
        offset=body.offset,
        unit=body.unit,
        adjustment=body.adjustment,
        exclude_trigger_day=body.exclude_trigger_day,
        effective_from=body.effective_from,
        effective_to=body.effective_to,
        holiday_calendar_version=body.holiday_calendar_version,
        holiday_source_citation=body.holiday_source_citation,
        holidays=[item.isoformat() for item in body.holidays],
        created_by=current_user.id,
    )
    db.add(definition)
    await db.flush()
    event = await _append_event(
        db,
        event_type="DEADLINE_RULE_REGISTERED",
        actor_id=current_user.id,
        reason=f"Registered deadline definition: {body.title}",
        rule_id=mapping.rule_id,
        source_id=mapping.source_id,
        mapping_id=mapping.id,
        deadline_definition_id=definition.id,
        release_scope="DEADLINE",
        metadata={
            "event_type": body.event_type,
            "trigger_fact_key": body.trigger_fact_key,
            "offset": body.offset,
            "unit": body.unit,
            "adjustment": body.adjustment,
            "effective_from": body.effective_from.isoformat(),
            "effective_to": body.effective_to.isoformat() if body.effective_to else None,
        },
    )
    return {
        "definition_id": str(definition.id),
        "rule_id": definition.rule_id,
        "release_state": "REGISTERED_NOT_RELEASED",
        "event_id": str(event.id),
        "event_hash": event.event_hash,
    }


@router.post("/decisions", status_code=201, dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def record_product_owner_decision(
    body: ProductOwnerDecision,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    mapping = (
        await db.execute(
            select(LegalRuleSourceMapping).where(
                LegalRuleSourceMapping.id == body.mapping_id,
                LegalRuleSourceMapping.rule_id == body.rule_id,
            )
        )
    ).scalar_one_or_none()
    if mapping is None:
        raise HTTPException(404, "Rule/source mapping does not match the supplied rule")
    deadline_definition = None
    if body.release_scope == "SCORING":
        from app.rule_engine.engine import PRODUCT_SCORING_RULE_IDS
        if body.rule_id not in PRODUCT_SCORING_RULE_IDS:
            raise HTTPException(422, "This rule is excluded from the product scoring set")
        if mapping.mapping_kind != "RULE_BASIS":
            raise HTTPException(422, "SCORING approval requires a RULE_BASIS mapping")
        if body.deadline_definition_id is not None:
            raise HTTPException(422, "A scoring decision cannot reference a deadline definition")
    else:
        if mapping.mapping_kind != "DEADLINE_BASIS":
            raise HTTPException(422, "DEADLINE approval requires a DEADLINE_BASIS mapping")
        if body.deadline_definition_id is None:
            raise HTTPException(422, "deadline_definition_id is required for a deadline decision")
        deadline_definition = (
            await db.execute(
                select(LegalDeadlineDefinition).where(
                    LegalDeadlineDefinition.id == body.deadline_definition_id,
                    LegalDeadlineDefinition.mapping_id == mapping.id,
                    LegalDeadlineDefinition.rule_id == body.rule_id,
                )
            )
        ).scalar_one_or_none()
        if deadline_definition is None:
            raise HTTPException(404, "Deadline definition does not match the rule/source mapping")
    source = (
        await db.execute(select(LegalSource).where(LegalSource.id == mapping.source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(404, "Source reference not found")

    source_authentication = None
    if body.decision == "APPROVED":
        source_authentication = (
            await db.execute(
                select(LegalSourceAuthentication)
                .where(
                    LegalSourceAuthentication.source_id == source.id,
                    LegalSourceAuthentication.artifact_sha256 == (source.artifact_sha256 or ""),
                )
                .order_by(
                    LegalSourceAuthentication.sequence_no.desc(),
                    LegalSourceAuthentication.id.desc(),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if (
            source_authentication is None
            or source_authentication.authentication_status != "VERIFIED_PRIMARY_SOURCE"
        ):
            raise HTTPException(
                409,
                "Product-owner approval is blocked until the exact source artifact has independent primary-source authentication.",
            )
        if source_authentication.authenticated_by == current_user.id:
            raise HTTPException(
                403,
                "Source authenticator and product-owner approver must be different users.",
            )

    # A product-owner acceptance is the private-beta operational release
    # decision. It must snapshot the exact source identity and legal period.
    # It is deliberately NOT written to legal_rules.verification_status and
    # does not assert that source bytes were independently verified.
    if body.decision == "APPROVED" and body.release_scope == "SCORING":
        if not source.artifact_sha256 or not source.artifact_uri:
            raise HTTPException(
                422,
                "Scoring acceptance requires a recorded source artifact SHA-256 and artifact URI.",
            )
        if source.effective_from is None:
            raise HTTPException(
                422,
                "Scoring acceptance requires an explicit source effective_from date.",
            )
        if source.effective_to and source.effective_to < source.effective_from:
            raise HTTPException(
                422,
                "Scoring acceptance source effective_to cannot precede effective_from.",
            )
        if not mapping.provision_citation.strip() or not mapping.rationale.strip():
            raise HTTPException(
                422,
                "Scoring acceptance requires an exact provision citation and mapping rationale.",
            )

    if body.release_scope == "DEADLINE":
        if deadline_definition is None:
            raise HTTPException(422, "A persisted deadline definition is required.")
        if body.decision == "APPROVED":
            if (
                deadline_definition.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}
                or not deadline_definition.form
                or deadline_definition.form.strip().upper() == "UNRESOLVED"
                or not deadline_definition.anchor_event
                or deadline_definition.anchor_event.strip().upper() == "UNRESOLVED"
                or not deadline_definition.statutory_section
                or not deadline_definition.source_url
                or not deadline_definition.source_url.startswith("https://")
                or deadline_definition.adjustment != "NONE"
                or deadline_definition.exclude_trigger_day is not True
                or deadline_definition.holidays
                or deadline_definition.counting_convention not in {"CALENDAR_DAYS", "CLEAR_DAYS"}
                or (deadline_definition.counting_convention == "CLEAR_DAYS"
                    and deadline_definition.deadline_direction != "BEFORE_EVENT")
            ):
                raise HTTPException(
                    409,
                    "Deadline approval requires a complete normalized, source-linked definition with resolved counting and holiday policy.",
                )
            # Keep the definition immutable. The latest persisted owner event
            # is the only runtime release/revocation authority.

    event = await _append_event(
        db,
        event_type=(
            "PRODUCT_OWNER_APPROVED" if body.decision == "APPROVED"
            else "PRODUCT_OWNER_REVOKED"
        ),
        actor_id=current_user.id,
        reason=body.reason,
        rule_id=body.rule_id,
        source_id=source.id,
        mapping_id=mapping.id,
        deadline_definition_id=body.deadline_definition_id,
        release_scope=body.release_scope,
        decision=body.decision,
        metadata={
            "source_state": _source_state(source),
            "legal_verification_status_unchanged": True,
            "decision_basis": "AUTHENTICATED_SUPER_ADMIN_PRODUCT_OWNER",
            "product_release_state": (
                "ACTIVE" if body.decision == "APPROVED" else "REVOKED"
            ),
            "reviewer_id": str(current_user.id),
            "reviewer_name": str(getattr(current_user, "full_name", "") or "SUPER_ADMIN"),
            "reviewer_role": str(getattr(current_user, "role", "SUPER_ADMIN")),
            "accepted_rule_id": body.rule_id,
            "source_version": source.version_label,
            "source_artifact_sha256": source.artifact_sha256,
            "source_artifact_uri": source.artifact_uri,
            "source_artifact_bytes_independently_checked": False,
            "source_authentication_id": (
                str(source_authentication.id) if source_authentication else None
            ),
            "source_authentication_status": (
                source_authentication.authentication_status if source_authentication else "NOT_REQUIRED_FOR_REVOCATION"
            ),
            "source_authenticated_by": (
                str(source_authentication.authenticated_by) if source_authentication else None
            ),
            "source_authenticated_at": (
                source_authentication.authenticated_at.isoformat() if source_authentication else None
            ),
            "source_authentication_artifact_sha256": (
                source_authentication.artifact_sha256 if source_authentication else None
            ),
            "source_authentication_evidence_reference": (
                source_authentication.evidence_reference if source_authentication else None
            ),
            "provision_citation": mapping.provision_citation,
            "mapping_rationale": mapping.rationale,
            "effective_from": (
                source.effective_from.isoformat() if source.effective_from else None
            ),
            "effective_to": (
                source.effective_to.isoformat() if source.effective_to else None
            ),
            "acceptance_rationale": body.reason,
        },
    )
    if body.release_scope == "DEADLINE":
        await db.flush()
    return {
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "rule_id": body.rule_id,
        "release_scope": body.release_scope,
        "decision": body.decision,
        "product_release_status": (
            "ACTIVE" if body.decision == "APPROVED" else "REVOKED"
        ),
        "product_owner_accepted_at": event.created_at.isoformat(),
        "reviewer_id": str(current_user.id),
        "reviewer_name": str(getattr(current_user, "full_name", "") or "SUPER_ADMIN"),
        "source_version": source.version_label,
        "source_artifact_sha256": source.artifact_sha256,
        "source_artifact_bytes_independently_checked": False,
        "source_authentication_status": (
            source_authentication.authentication_status if source_authentication else "NOT_REQUIRED_FOR_REVOCATION"
        ),
        "source_authenticated_by": (
            str(source_authentication.authenticated_by) if source_authentication else None
        ),
        "source_authenticated_at": (
            source_authentication.authenticated_at.isoformat() if source_authentication else None
        ),
        "provision_citation": mapping.provision_citation,
        "effective_from": source.effective_from.isoformat() if source.effective_from else None,
        "effective_to": source.effective_to.isoformat() if source.effective_to else None,
        "acceptance_rationale": body.reason,
        "legal_verification_status": "UNCHANGED",
    }


@router.get(
    "/product-release-status",
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def get_product_release_status(
    db: AsyncSession = Depends(get_db_for_user),
):
    """Return canonical 85-rule parity and the latest owner acceptance snapshot.

    ACTIVE means accepted for the product's screened private-beta workflow only.
    It never means independently verified statutory law.
    """
    from app.rule_engine.engine import PRODUCT_SCORING_RULE_IDS

    expected_ids = set(PRODUCT_SCORING_RULE_IDS)
    rule_rows = (
        await db.execute(select(LegalRule.rule_id, LegalRule.is_active))
    ).all()
    database_ids = {row.rule_id for row in rule_rows}
    active_ids = {row.rule_id for row in rule_rows if row.is_active}
    events = (
        await db.execute(
            select(LegalRuleReleaseEvent)
            .where(
                LegalRuleReleaseEvent.release_scope == "SCORING",
                LegalRuleReleaseEvent.rule_id.in_(sorted(expected_ids)),
                LegalRuleReleaseEvent.decision.in_(["APPROVED", "REVOKED"]),
                LegalRuleReleaseEvent.event_type.in_([
                    "PRODUCT_OWNER_APPROVED",
                    "PRODUCT_OWNER_REVOKED",
                ]),
            )
            .order_by(LegalRuleReleaseEvent.sequence_no.desc())
        )
    ).scalars().all()

    latest_authentication_by_source: dict[UUID, LegalSourceAuthentication] = {}
    source_ids = sorted({event.source_id for event in events if event.source_id})
    if source_ids:
        authentication_rows = (
            await db.execute(
                select(LegalSourceAuthentication)
                .where(LegalSourceAuthentication.source_id.in_(source_ids))
                .order_by(
                    LegalSourceAuthentication.source_id,
                    LegalSourceAuthentication.sequence_no.desc(),
                    LegalSourceAuthentication.id.desc(),
                )
            )
        ).scalars().all()
        for authentication in authentication_rows:
            latest_authentication_by_source.setdefault(authentication.source_id, authentication)

    latest_by_rule: dict[str, LegalRuleReleaseEvent] = {}
    for release_event in events:
        if release_event.rule_id and release_event.rule_id not in latest_by_rule:
            latest_by_rule[release_event.rule_id] = release_event

    rule_statuses = []
    for rule_id in sorted(expected_ids):
        rule_event = latest_by_rule.get(rule_id)
        metadata = (
            rule_event.event_metadata
            if rule_event and isinstance(rule_event.event_metadata, dict)
            else {}
        )
        accepted = _product_owner_acceptance_is_active(
            rule_event,
            rule_id,
            latest_authentication_by_source.get(rule_event.source_id) if rule_event and rule_event.source_id else None,
        )
        rule_statuses.append({
            "rule_id": rule_id,
            "product_release_status": "ACTIVE" if accepted else (
                "REVOKED"
                if rule_event and rule_event.decision == "REVOKED"
                else "PENDING_ACCEPTANCE"
            ),
            # API compatibility for the operational private-beta workflow:
            # ACTIVE is product-owner acceptance, never independent legal verification.
            "verification_status": "ACTIVE" if accepted else "PENDING",
            "verification_basis": "PRODUCT_OWNER_ACCEPTANCE_SCREENING_ONLY",
            "verified_at": (
                rule_event.created_at.isoformat()
                if accepted and rule_event and rule_event.created_at else None
            ),
            "reviewer_id": metadata.get("reviewer_id") if accepted else None,
            "reviewer_name": metadata.get("reviewer_name") if accepted else None,
            "source_version": metadata.get("source_version") if accepted else None,
            "source_artifact_sha256": metadata.get("source_artifact_sha256") if accepted else None,
            "source_authentication_status": metadata.get("source_authentication_status") if accepted else None,
            "source_authentication_id": metadata.get("source_authentication_id") if accepted else None,
            "source_authenticated_by": metadata.get("source_authenticated_by") if accepted else None,
            "source_authenticated_at": metadata.get("source_authenticated_at") if accepted else None,
            "source_artifact_bytes_independently_checked": (
                metadata.get("source_artifact_bytes_independently_checked", False)
                if accepted else None
            ),
            "provision_citation": metadata.get("provision_citation") if accepted else None,
            "effective_from": metadata.get("effective_from") if accepted else None,
            "effective_to": metadata.get("effective_to") if accepted else None,
            "acceptance_rationale": metadata.get("acceptance_rationale") if accepted else None,
            "product_owner_accepted_at": (
                rule_event.created_at.isoformat()
                if accepted and rule_event and rule_event.created_at else None
            ),
            "independent_legal_verification_status": "PENDING",
            "independent_legal_verified_at": None,
        })

    missing_ids = sorted(expected_ids - database_ids)
    unexpected_ids = sorted(database_ids - expected_ids)
    inactive_ids = sorted(database_ids - active_ids)
    accepted_ids = sorted(
        str(item["rule_id"]) for item in rule_statuses
        if item["product_release_status"] == "ACTIVE"
    )
    latest_version_event = (
        await db.execute(
            select(LegalRuleReleaseEvent)
            .where(
                LegalRuleReleaseEvent.event_type == "PRODUCT_VERSION_ACCEPTED",
                LegalRuleReleaseEvent.release_scope == "SCORING",
                LegalRuleReleaseEvent.decision == "APPROVED",
            )
            .order_by(LegalRuleReleaseEvent.sequence_no.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    latest_version_metadata = (
        latest_version_event.event_metadata
        if latest_version_event and isinstance(latest_version_event.event_metadata, dict)
        else {}
    )
    accepted_version = None
    if latest_version_event:
        accepted_version = {
            "version_label": latest_version_metadata.get("version_label"),
            "manifest_sha256": latest_version_metadata.get("manifest_sha256"),
            "rule_count": latest_version_metadata.get("rule_count"),
            "rule_ids": latest_version_metadata.get("rule_ids"),
            "reviewer_id": str(latest_version_event.actor_id),
            "reviewer_name": latest_version_metadata.get("reviewer_name"),
            "accepted_at": latest_version_event.created_at.isoformat(),
            "rationale": latest_version_event.reason,
        }

    return {
        "release_scope": "SCREENED_PRIVATE_BETA",
        "screening_only": True,
        "legal_advice": False,
        "expected_rule_count": len(expected_ids),
        "database_rule_count": len(database_ids),
        "active_database_rule_count": len(active_ids),
        "database_rule_id_parity": not missing_ids and not unexpected_ids,
        "database_active_rule_parity": expected_ids.issubset(active_ids),
        "missing_database_rule_ids": missing_ids,
        "unexpected_database_rule_ids": unexpected_ids,
        "active_database_rule_ids": sorted(active_ids),
        "inactive_database_rule_ids": inactive_ids,
        "accepted_rule_count": len(accepted_ids),
        "accepted_rule_ids": accepted_ids,
        "all_product_rules_accepted": len(accepted_ids) == len(expected_ids),
        "accepted_product_version": accepted_version,
        "rules": rule_statuses,
        "independent_counsel_verification_is_separate": True,
    }


@router.post(
    "/product-versions/accept",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def accept_product_release_version(
    body: ProductVersionAcceptanceRequest,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """Append a formal owner acceptance for one fully reconciled 85-rule beta version."""
    status = await get_product_release_status(db)
    if not (
        status["database_rule_id_parity"]
        and status["database_active_rule_parity"]
        and status["all_product_rules_accepted"]
        and status["expected_rule_count"] == 85
    ):
        raise HTTPException(
            409,
            {
                "message": "Product version cannot be accepted until all 85 canonical rules are present, active and individually owner-accepted.",
                "expected_rule_count": status["expected_rule_count"],
                "database_rule_count": status["database_rule_count"],
                "missing_database_rule_ids": status["missing_database_rule_ids"],
                "unexpected_database_rule_ids": status["unexpected_database_rule_ids"],
                "inactive_database_rule_ids": status["inactive_database_rule_ids"],
                "accepted_rule_count": status["accepted_rule_count"],
            },
        )

    manifest = [
        {
            "rule_id": item["rule_id"],
            "reviewer_id": item["reviewer_id"],
            "reviewer_name": item["reviewer_name"],
            "source_version": item["source_version"],
            "source_artifact_sha256": item["source_artifact_sha256"],
            "provision_citation": item["provision_citation"],
            "effective_from": item["effective_from"],
            "effective_to": item["effective_to"],
            "acceptance_rationale": item["acceptance_rationale"],
            "product_owner_accepted_at": item["product_owner_accepted_at"],
        }
        for item in status["rules"]
    ]
    manifest_sha256 = hashlib.sha256(
        json.dumps(
            manifest,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()

    prior_events = (
        await db.execute(
            select(LegalRuleReleaseEvent)
            .where(
                LegalRuleReleaseEvent.event_type == "PRODUCT_VERSION_ACCEPTED",
                LegalRuleReleaseEvent.release_scope == "SCORING",
                LegalRuleReleaseEvent.decision == "APPROVED",
            )
            .order_by(LegalRuleReleaseEvent.sequence_no.desc())
        )
    ).scalars().all()
    for prior in prior_events:
        prior_metadata = prior.event_metadata if isinstance(prior.event_metadata, dict) else {}
        if prior_metadata.get("version_label") == body.version_label:
            if prior_metadata.get("manifest_sha256") == manifest_sha256:
                return {
                    "state": "ALREADY_ACCEPTED",
                    "version_label": body.version_label,
                    "manifest_sha256": manifest_sha256,
                    "event_id": str(prior.id),
                    "reviewer_id": str(prior.actor_id),
                    "accepted_at": prior.created_at.isoformat(),
                }
            raise HTTPException(
                409,
                "This product version label was already accepted with a different manifest.",
            )

    event = await _append_event(
        db,
        event_type="PRODUCT_VERSION_ACCEPTED",
        actor_id=current_user.id,
        reason=body.reason,
        release_scope="SCORING",
        decision="APPROVED",
        metadata={
            "version_label": body.version_label,
            "manifest_sha256": manifest_sha256,
            "rule_count": len(manifest),
            "rule_ids": [item["rule_id"] for item in manifest],
            "rule_manifest": manifest,
            "reviewer_id": str(current_user.id),
            "reviewer_name": str(getattr(current_user, "full_name", "") or "SUPER_ADMIN"),
            "reviewer_role": str(getattr(current_user, "role", "SUPER_ADMIN")),
            "release_scope": "SCREENED_PRIVATE_BETA",
            "screening_only": True,
            "legal_advice": False,
            "independent_legal_verification_unchanged": True,
        },
    )
    return {
        "state": "ACCEPTED",
        "version_label": body.version_label,
        "manifest_sha256": manifest_sha256,
        "rule_count": len(manifest),
        "rule_ids": [item["rule_id"] for item in manifest],
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "reviewer_id": str(current_user.id),
        "reviewer_name": str(getattr(current_user, "full_name", "") or "SUPER_ADMIN"),
        "accepted_at": event.created_at.isoformat(),
        "release_scope": "SCREENED_PRIVATE_BETA",
        "screening_only": True,
        "legal_advice": False,
        "independent_legal_verification_unchanged": True,
    }


@router.post(
    "/companies/{company_id}/deadlines/{definition_id}/preview",
    dependencies=[
        Depends(require_company_access("company_id")),
        Depends(require_entitlement("compliance_package")),
    ],
)
async def preview_or_release_deadline(
    company_id: UUID,
    definition_id: UUID,
    body: DeadlinePreviewRequest,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(company_id, current_user, db)

    # Verification and deadline release use the same company -> fact lock order.
    # A concurrent rejection therefore commits either before this read or after
    # this transaction's calendar write, never between verification and release.
    company_lock = await db.execute(
        select(Company.id).where(Company.id == company_id).with_for_update()
    )
    if company_lock.scalar_one_or_none() is None:
        raise HTTPException(404, "Company not found")

    definition = (
        await db.execute(
            select(LegalDeadlineDefinition).where(
                LegalDeadlineDefinition.id == definition_id
            )
        )
    ).scalar_one_or_none()
    if definition is None:
        raise HTTPException(404, "Deadline definition not found")
    fact = (
        await db.execute(
            select(CompanyFact).where(
                CompanyFact.id == body.fact_id,
                CompanyFact.company_id == company_id,
            ).with_for_update()
        )
    ).scalar_one_or_none()
    if fact is None:
        raise HTTPException(404, "Company fact not found in this tenant")
    if fact.fact_key != definition.trigger_fact_key:
        raise HTTPException(422, "Company fact key does not match the deadline trigger")
    if not isinstance(fact.fact_value, (str, dict)):
        raise HTTPException(422, "Trigger fact must contain an ISO date value")
    raw_date: Any = (
        fact.fact_value.get("date") or fact.fact_value.get("value")
        if isinstance(fact.fact_value, dict)
        else fact.fact_value
    )
    if not isinstance(raw_date, str):
        raise HTTPException(422, "Trigger fact value must be an ISO YYYY-MM-DD date")
    try:
        trigger_date = date.fromisoformat(raw_date)
    except (TypeError, ValueError):
        raise HTTPException(422, "Trigger fact value must be an ISO YYYY-MM-DD date") from None

    source = (
        await db.execute(select(LegalSource).where(LegalSource.id == definition.source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(409, "Deadline source reference is missing")
    latest_decision = (
        await db.execute(
            select(LegalRuleReleaseEvent).where(
                LegalRuleReleaseEvent.release_scope == "DEADLINE",
                LegalRuleReleaseEvent.rule_id == definition.rule_id,
                LegalRuleReleaseEvent.source_id == definition.source_id,
                LegalRuleReleaseEvent.mapping_id == definition.mapping_id,
                LegalRuleReleaseEvent.deadline_definition_id == definition.id,
                LegalRuleReleaseEvent.decision.in_(["APPROVED", "REVOKED"]),
            ).order_by(LegalRuleReleaseEvent.sequence_no.desc()).limit(1)
        )
    ).scalar_one_or_none()
    is_owner_approved = (
        latest_decision is not None
        and latest_decision.event_type == "PRODUCT_OWNER_APPROVED"
        and latest_decision.decision == "APPROVED"
    )
    mapping = (
        await db.execute(
            select(LegalRuleSourceMapping).where(
                LegalRuleSourceMapping.id == definition.mapping_id
            )
        )
    ).scalar_one_or_none()
    if mapping is None:
        raise HTTPException(409, "Deadline source mapping is missing")
    effective_from = max(
        definition.effective_from,
        source.effective_from or definition.effective_from,
    )
    effective_to_candidates = [
        value for value in (definition.effective_to, source.effective_to) if value is not None
    ]
    effective_to = min(effective_to_candidates) if effective_to_candidates else None
    if effective_to is not None and effective_to < effective_from:
        return {
            "status": "NO_CANDIDATE",
            "candidate_due_date": None,
            "customer_calendar_write": False,
            "message": "The source and deadline-definition effective periods do not overlap.",
        }
    holidays = frozenset(date.fromisoformat(str(item)) for item in definition.holidays)
    rule = DeadlineRule(
        rule_id=definition.rule_id,
        source_citation=mapping.provision_citation,
        source_version=source.version_label,
        effective_from=effective_from,
        effective_to=effective_to,
        offset=definition.offset,
        unit=cast(Literal["DAYS", "CLEAR_DAYS", "MONTHS", "YEARS"], definition.unit),
        direction=cast(
            Literal["AFTER_EVENT", "BEFORE_EVENT"],
            definition.deadline_direction or "AFTER_EVENT",
        ),
        adjustment=cast(Literal["NONE", "FOLLOWING", "PRECEDING"], definition.adjustment),
        exclude_trigger_day=definition.exclude_trigger_day,
        approved=is_owner_approved,
    )
    candidate = calculate_deadline_candidate(
        rule,
        trigger_date=trigger_date,
        applicable=True,
        holidays=holidays,
    )
    if candidate is None:
        return {
            "status": "NO_CANDIDATE",
            "candidate_due_date": None,
            "customer_calendar_write": False,
            "message": "Trigger is outside the registered rule's effective interval.",
        }

    fact_is_verified = (
        fact.trust_level in {"AUTHORIZED_DOCUMENT_BACKED", "AUTHORIZED_REFERENCE_BACKED"}
        and fact.verification_status == "VERIFIED"
        and fact.verified_by is not None
        and fact.verified_at is not None
        and bool(fact.source_reference)
        and (
            fact.trust_level == "AUTHORIZED_DOCUMENT_BACKED"
            and fact.document_id is not None
            or fact.trust_level == "AUTHORIZED_REFERENCE_BACKED"
            and fact.document_id is None
            and bool(fact.source_type)
            and fact.source_date is not None
            and bool(fact.source_issuer)
        )
    )
    trigger_fact_freshness = fact_freshness_status(
        fact.fact_key, fact.observed_on, business_date_today()
    )
    fact_is_fresh = trigger_fact_freshness in {"FRESH", "NOT_TIME_LIMITED"}
    release_ready = is_owner_approved and fact_is_verified and fact_is_fresh
    if not release_ready:
        return {
            "status": "PREVIEW_ONLY",
            "candidate_due_date": candidate.isoformat(),
            "release_state": (
                "PRODUCT_OWNER_NOT_APPROVED" if not is_owner_approved
                else "TRIGGER_FACT_STALE" if fact_is_verified and not fact_is_fresh
                else "TRIGGER_FACT_NOT_VERIFIED"
            ),
            "trigger_fact_freshness": trigger_fact_freshness,
            "trigger_fact_id": str(fact.id),
            "trigger_fact_verification": fact.verification_status,
            "source_state": _source_state(source),
            "customer_calendar_write": False,
            "message": "Calculated date candidate only; no statutory deadline has been activated or persisted.",
        }

    existing = (
        await db.execute(
            select(ComplianceCalendarEvent).where(
                ComplianceCalendarEvent.company_id == company_id,
                ComplianceCalendarEvent.event_type == CalendarEventType(definition.event_type),
                ComplianceCalendarEvent.period_label == definition.period_label,
            )
        )
    ).scalar_one_or_none()
    if existing is not None and existing.status in (
        CalendarEventStatus.COMPLETED,
        CalendarEventStatus.WAIVED,
    ):
        return {
            "status": "HISTORICAL_EVENT_PRESERVED",
            "candidate_due_date": candidate.isoformat(),
            "customer_calendar_write": False,
            "message": "Completed or waived event history is immutable.",
        }
    manifest_payload = {
        "rule_id": definition.rule_id,
        "source_id": str(source.id),
        "source_version": source.version_label,
        "source_url": source.official_url,
        "source_artifact_sha256": source.artifact_sha256,
        "provision_citation": mapping.provision_citation,
        "effective_from": effective_from.isoformat(),
        "effective_to": effective_to.isoformat() if effective_to else None,
        "mapping_id": str(definition.mapping_id),
        "deadline_definition_id": str(definition.id),
        "trigger_fact_id": str(fact.id),
        "trigger_fact_source_reference": fact.source_reference,
        "trigger_fact_source_type": fact.source_type,
        "trigger_fact_source_date": fact.source_date.isoformat() if fact.source_date else None,
        "trigger_fact_source_issuer": fact.source_issuer,
        "trigger_date": trigger_date.isoformat(),
        "due_date": candidate.isoformat(),
        "unit": definition.unit,
        "offset": definition.offset,
        "deadline_direction": definition.deadline_direction or "AFTER_EVENT",
        "counting_convention": definition.counting_convention or "CALENDAR_DAYS",
        "adjustment": definition.adjustment,
        "holidays": sorted(item.isoformat() for item in holidays),
        "product_owner_approval": True,
    }
    manifest_hash = hashlib.sha256(
        json.dumps(manifest_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if existing is None:
        existing = ComplianceCalendarEvent(
            company_id=company_id,
            event_type=CalendarEventType(definition.event_type),
            title=definition.title,
            description="Product-owner released date derived from a verified company fact. Review underlying source and evidence.",
            due_date=candidate,
            reminder_30_days=candidate - timedelta(days=30),
            reminder_14_days=candidate - timedelta(days=14),
            reminder_7_days=candidate - timedelta(days=7),
            period_label=definition.period_label,
            status=CalendarEventStatus.UPCOMING,
            is_statutory=True,
        )
        db.add(existing)
    else:
        existing.title = definition.title
        existing.due_date = candidate
        existing.reminder_30_days = candidate - timedelta(days=30)
        existing.reminder_14_days = candidate - timedelta(days=14)
        existing.reminder_7_days = candidate - timedelta(days=7)
    existing.statutory_basis = source.citation[:200]
    existing.legal_rule_id = definition.rule_id
    existing.legal_source_citation = source.citation
    existing.legal_source_version = source.version_label
    existing.legal_effective_from = effective_from
    existing.legal_effective_to = effective_to
    existing.legal_trigger_date = trigger_date
    existing.trigger_evidence_ref = fact.source_reference
    existing.legal_manifest_sha256 = manifest_hash
    await db.flush()
    return {
        "status": "PRODUCT_OWNER_RELEASED",
        "candidate_due_date": candidate.isoformat(),
        "calendar_event_id": str(existing.id),
        "manifest_sha256": manifest_hash,
        "customer_calendar_write": True,
        "legal_verification_status": "UNCHANGED",
        "notice": "This is a product-owner released compliance workflow deadline, not an independent legal opinion or certification.",
    }


@router.get("/sources", dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def list_legal_sources(
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    """List registered official-source references for authorised source stewards."""
    rows = (
        await db.execute(
            select(LegalSource)
            .order_by(LegalSource.jurisdiction, LegalSource.instrument_title, LegalSource.version_label)
            .limit(limit)
        )
    ).scalars().all()
    latest_authentication: dict[UUID, LegalSourceAuthentication] = {}
    if rows:
        authentication_rows = (
            await db.execute(
                select(LegalSourceAuthentication)
                .where(LegalSourceAuthentication.source_id.in_([row.id for row in rows]))
                .order_by(
                    LegalSourceAuthentication.source_id,
                    LegalSourceAuthentication.created_at.desc(),
                    LegalSourceAuthentication.id.desc(),
                )
            )
        ).scalars().all()
        for authentication in authentication_rows:
            latest_authentication.setdefault(authentication.source_id, authentication)
    return [
        {
            "source_id": str(row.id),
            "source_key": row.source_key,
            "jurisdiction": row.jurisdiction,
            "instrument_title": row.instrument_title,
            "issuing_authority": row.issuing_authority,
            "instrument_type": row.instrument_type,
            "official_url": row.official_url,
            "citation": row.citation,
            "version_label": row.version_label,
            "publication_date": row.publication_date.isoformat() if row.publication_date else None,
            "effective_from": row.effective_from.isoformat() if row.effective_from else None,
            "effective_to": row.effective_to.isoformat() if row.effective_to else None,
            "artifact_state": _source_state(row),
            "artifact_bytes_checked": False,
            "source_authentication_status": (
                latest_authentication[row.id].authentication_status
                if row.id in latest_authentication else "NOT_AUTHENTICATED"
            ),
            "source_authenticated_by": (
                str(latest_authentication[row.id].authenticated_by)
                if row.id in latest_authentication else None
            ),
            "source_authenticated_at": (
                latest_authentication[row.id].authenticated_at.isoformat()
                if row.id in latest_authentication else None
            ),
            "source_authentication_evidence_reference": (
                latest_authentication[row.id].evidence_reference
                if row.id in latest_authentication else None
            ),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


@router.get("/deadlines/definitions", dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def list_deadline_definitions(
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    rows = (
        await db.execute(
            select(LegalDeadlineDefinition)
            .order_by(LegalDeadlineDefinition.rule_id, LegalDeadlineDefinition.effective_from)
            .limit(limit)
        )
    ).scalars().all()
    result = []
    for definition in rows:
        latest = (
            await db.execute(
                select(LegalRuleReleaseEvent)
                .where(
                    LegalRuleReleaseEvent.deadline_definition_id == definition.id,
                    LegalRuleReleaseEvent.release_scope == "DEADLINE",
                    LegalRuleReleaseEvent.decision.in_(["APPROVED", "REVOKED"]),
                )
                .order_by(LegalRuleReleaseEvent.sequence_no.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        result.append({
            "definition_id": str(definition.id),
            "rule_id": definition.rule_id,
            "source_id": str(definition.source_id),
            "mapping_id": str(definition.mapping_id),
            "event_type": definition.event_type,
            "title": definition.title,
            "trigger_fact_key": definition.trigger_fact_key,
            "period_label": definition.period_label,
            "offset": definition.offset,
            "unit": definition.unit,
            "adjustment": definition.adjustment,
            "effective_from": definition.effective_from.isoformat(),
            "effective_to": definition.effective_to.isoformat() if definition.effective_to else None,
            "owner_decision": (
                latest.decision if latest and latest.event_type == "PRODUCT_OWNER_APPROVED"
                else "REVOKED" if latest else "PENDING"
            ),
        })
    return result


@router.get("/mappings", dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def list_legal_rule_mappings(
    rule_id: str | None = None,
    limit: int = Query(500, ge=1, le=1000),
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    statement = (
        select(LegalRuleSourceMapping, LegalSource)
        .join(LegalSource, LegalSource.id == LegalRuleSourceMapping.source_id)
        .order_by(LegalRuleSourceMapping.rule_id, LegalRuleSourceMapping.created_at)
        .limit(limit)
    )
    if rule_id:
        statement = statement.where(LegalRuleSourceMapping.rule_id == rule_id)
    rows = (await db.execute(statement)).all()
    return [
        {
            "mapping_id": str(mapping.id),
            "rule_id": mapping.rule_id,
            "source_id": str(source.id),
            "source_title": source.instrument_title,
            "source_version": source.version_label,
            "mapping_kind": mapping.mapping_kind,
            "provision_citation": mapping.provision_citation,
            "rationale": mapping.rationale,
            "created_at": mapping.created_at.isoformat() if mapping.created_at else None,
        }
        for mapping, source in rows
    ]


@router.get("/events", dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def list_legal_release_events(
    rule_id: str | None = None,
    limit: int = Query(500, ge=1, le=1000),
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    statement = (
        select(LegalRuleReleaseEvent)
        .order_by(LegalRuleReleaseEvent.sequence_no.desc())
        .limit(limit)
    )
    if rule_id:
        statement = statement.where(LegalRuleReleaseEvent.rule_id == rule_id)
    rows = (await db.execute(statement)).scalars().all()
    return [
        {
            "event_id": str(event.id),
            "sequence_no": event.sequence_no,
            "event_type": event.event_type,
            "release_scope": event.release_scope,
            "decision": event.decision,
            "rule_id": event.rule_id,
            "source_id": str(event.source_id) if event.source_id else None,
            "mapping_id": str(event.mapping_id) if event.mapping_id else None,
            "deadline_definition_id": str(event.deadline_definition_id) if event.deadline_definition_id else None,
            "actor_id": str(event.actor_id),
            "reason": event.reason,
            "event_hash": event.event_hash,
            "previous_event_hash": event.previous_event_hash,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in rows
    ]


@router.get("/rules/information-schema")
async def list_rule_information_schema(
    _user=Depends(get_current_user),
) -> dict[str, Any]:
    """Return the 85-rule information forms and structured source metadata contract."""
    return cast(dict[str, Any], jsonable_encoder({
        "schema_version": METADATA_SCHEMA_VERSION,
        "coverage": metadata_coverage_summary(),
        "file_upload_required": False,
        "rules": [
            serialize_rule_metadata(rule_id)
            for rule_id in sorted(LEGAL_RULE_METADATA_REGISTRY)
        ],
    }))

@router.get("/rules/mapping-completion")
async def list_rule_mapping_completion(
    _user=Depends(get_current_user),
) -> dict[str, Any]:
    """Return the 85-rule legal mapping closure ledger without changing release state."""
    return legal_mapping_completion_report()

@router.get("/rules/{rule_id}")
async def get_rule_provenance(
    rule_id: str,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    rule = (
        await db.execute(select(LegalRule).where(LegalRule.rule_id == rule_id))
    ).scalar_one_or_none()
    if rule is None:
        raise HTTPException(404, "Legal rule not found")
    mappings = (
        await db.execute(
            select(LegalRuleSourceMapping).where(
                LegalRuleSourceMapping.rule_id == rule_id
            ).order_by(LegalRuleSourceMapping.created_at.asc())
        )
    ).scalars().all()
    results = []
    for mapping in mappings:
        source = (
            await db.execute(select(LegalSource).where(LegalSource.id == mapping.source_id))
        ).scalar_one_or_none()
        if source is None:
            continue
        approvals = (
            await db.execute(
                select(LegalRuleReleaseEvent).where(
                    LegalRuleReleaseEvent.rule_id == rule_id,
                    LegalRuleReleaseEvent.mapping_id == mapping.id,
                    LegalRuleReleaseEvent.source_id == source.id,
                    LegalRuleReleaseEvent.decision.in_(["APPROVED", "REVOKED"]),
                ).order_by(
                    LegalRuleReleaseEvent.created_at.desc(),
                    LegalRuleReleaseEvent.id.desc(),
                )
            )
        ).scalars().all()
        latest = {}
        for event in approvals:
            if event.release_scope not in latest:
                latest[event.release_scope] = event.decision
        results.append({
            "mapping_id": str(mapping.id),
            "mapping_kind": mapping.mapping_kind,
            "provision_citation": mapping.provision_citation,
            "rationale": mapping.rationale,
            "source": {
                "source_id": str(source.id),
                "title": source.instrument_title,
                "authority": source.issuing_authority,
                "official_url": source.official_url,
                "citation": source.citation,
                "version_label": source.version_label,
                "state": _source_state(source),
                "artifact_bytes_checked": False,
            },
            "product_owner_decisions": latest,
        })
    return {
        "rule_id": rule.rule_id,
        "legal_verification_status": rule.verification_status,
        "product_owner_source_mappings": results,
        "independent_legal_verification_claimed": False,
    }


class RuleInformationValidationRequest(BaseModel):
    """Information-only rule input preview; source audit/verification is server-managed."""

    facts: dict[str, Any] = Field(default_factory=dict)
    source_information: dict[str, dict[str, Any]] = Field(default_factory=dict)


@router.get("/rules/{rule_id}/information-schema")
async def get_rule_information_schema(
    rule_id: str,
    _user=Depends(get_current_user),
) -> dict[str, Any]:
    """Return one rule's information-only input schema and legal-source metadata."""
    if rule_id not in LEGAL_RULE_METADATA_REGISTRY:
        raise HTTPException(status_code=404, detail="Canonical legal rule metadata not found.")
    return cast(dict[str, Any], jsonable_encoder(serialize_rule_metadata(rule_id)))


@router.post("/rules/{rule_id}/validate-information")
async def validate_rule_information(
    rule_id: str,
    body: RuleInformationValidationRequest,
    _user=Depends(get_current_user),
) -> dict[str, Any]:
    """Validate supplied facts/source information without issuing a legal conclusion."""
    if rule_id not in LEGAL_RULE_METADATA_REGISTRY:
        raise HTTPException(status_code=404, detail="Canonical legal rule metadata not found.")
    supplied = dict(body.facts)
    supplied["_provenance"] = body.source_information
    result = validate_information_submission(rule_id, supplied)
    return cast(dict[str, Any], jsonable_encoder(result))


