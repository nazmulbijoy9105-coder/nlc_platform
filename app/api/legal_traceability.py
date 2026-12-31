"""Structured legal rule traceability API.

Stores exact provision text, effective intervals, applicability, exceptions and
amendment events. Records are append-only; creation never implies legal approval.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.legal_provenance import _append_event
from app.core.dependencies import get_current_user, get_db_for_user, require_roles
from app.models.legal_provenance import (
    LegalProvisionAmendment,
    LegalRuleProvision,
    LegalRuleReleaseEvent,
    LegalSource,
)
from app.models.rules import LegalRule, LegalRuleIdentity
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

router = APIRouter(prefix="/legal-traceability", tags=["Legal Rule Traceability"])

MappingRole = Literal[
    "PRIMARY_BASIS",
    "SUPPORTING_BASIS",
    "DEFINITION",
    "EXCEPTION",
    "PROCEDURAL",
    "PENALTY",
    "INTERPRETATION",
]
AmendmentType = Literal[
    "INSERTED", "SUBSTITUTED", "REPEALED", "RENUMBERED",
    "MODIFIED", "TRANSITIONAL", "SAVINGS", "OTHER",
]


PredicateOperator = Literal[
    "EQ", "NE", "IN", "NOT_IN", "GT", "GTE", "LT", "LTE",
    "EXISTS", "NOT_EXISTS", "DATE_BEFORE", "DATE_AFTER",
]

# Operators that are evaluated on fact presence alone and therefore must not
# carry an expected value, and operators that can only be evaluated against a
# list of alternatives.
_PREDICATE_OPERATORS_WITHOUT_VALUE = frozenset({"EXISTS", "NOT_EXISTS"})
_PREDICATE_OPERATORS_WITH_LIST_VALUE = frozenset({"IN", "NOT_IN"})


def _validate_predicate_value(operator: str, expected_value: Any) -> None:
    """Reject operator/expected_value pairs that can never be evaluated."""
    if operator in _PREDICATE_OPERATORS_WITHOUT_VALUE:
        if expected_value is not None:
            raise ValueError(f"{operator} must not supply an expected_value")
    elif operator in _PREDICATE_OPERATORS_WITH_LIST_VALUE:
        if not isinstance(expected_value, list) or not expected_value:
            raise ValueError(f"{operator} requires a non-empty list expected_value")
    elif expected_value is None:
        raise ValueError(f"{operator} requires a non-null expected_value")


class ApplicabilityCondition(BaseModel):
    fact_key: str = Field(min_length=2, max_length=120)
    operator: PredicateOperator
    expected_value: Any = None
    rationale: str = Field(min_length=5, max_length=1000)

    @model_validator(mode="after")
    def validate_expected_value_for_operator(self):
        _validate_predicate_value(self.operator, self.expected_value)
        return self


class ExceptionCondition(BaseModel):
    fact_key: str = Field(min_length=2, max_length=120)
    operator: PredicateOperator
    expected_value: Any = None
    effect: Literal["NOT_APPLICABLE", "EXEMPT", "MODIFIES_DUTY", "REQUIRES_REVIEW"]
    rationale: str = Field(min_length=5, max_length=1000)

    @model_validator(mode="after")
    def validate_expected_value_for_operator(self):
        _validate_predicate_value(self.operator, self.expected_value)
        return self


class ProvisionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    rule_id: str = Field(min_length=3, max_length=50)
    source_id: UUID
    mapping_role: MappingRole
    legal_proposition: str = Field(min_length=10, max_length=5000)
    section_number: str | None = Field(default=None, max_length=40)
    subsection_number: str | None = Field(default=None, max_length=40)
    clause_number: str | None = Field(default=None, max_length=40)
    rule_number: str | None = Field(default=None, max_length=40)
    schedule_name: str | None = Field(default=None, max_length=160)
    paragraph_number: str | None = Field(default=None, max_length=40)
    exact_text: str = Field(min_length=1, max_length=30000)
    language: Literal["bn", "en", "bn-en"]
    source_locator: str | None = Field(default=None, max_length=500)
    effective_from: date | None = None
    effective_to: date | None = None
    applicability_conditions: list[ApplicabilityCondition] = Field(default_factory=list, max_length=100)
    exceptions: list[ExceptionCondition] = Field(default_factory=list, max_length=100)
    supersedes_provision_id: UUID | None = None

    @model_validator(mode="after")
    def validate_locator_and_dates(self):
        if not any((self.section_number, self.rule_number, self.schedule_name, self.paragraph_number)):
            raise ValueError("an exact section, rule, schedule or paragraph locator is required")
        if self.effective_to and not self.effective_from:
            raise ValueError("effective_from is required when effective_to is supplied")
        if self.effective_to and self.effective_from and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be later than effective_from")
        return self


class AmendmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    amendment_source_id: UUID
    amendment_type: AmendmentType
    amendment_citation: str = Field(min_length=5, max_length=2000)
    publication_date: date | None = None
    commencement_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    previous_text: str | None = Field(default=None, max_length=30000)
    amended_text: str | None = Field(default=None, max_length=30000)
    transitional_provisions: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    savings_provisions: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    source_locator: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.effective_to and not self.effective_from:
            raise ValueError("effective_from is required when effective_to is supplied")
        if self.effective_to and self.effective_from and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be later than effective_from")
        return self


def _source_evidence_state(source: LegalSource) -> str:
    if source.artifact_sha256 and source.artifact_uri:
        return "ARTIFACT_HASH_RECORDED_NOT_INDEPENDENTLY_VALIDATED"
    return "OFFICIAL_REFERENCE_ONLY"


def _require_bd_source(
    source: LegalSource | None, source_id: UUID, purpose: str
) -> LegalSource:
    """Only BD-jurisdiction sources may back a Bangladesh canonical rule.

    Existence of the registered source is not enough: a foreign instrument
    must never appear as the legal basis of a BD rule.
    """
    if source is None:
        raise HTTPException(404, f"{purpose} legal source not found")
    if source.jurisdiction != "BD":
        raise HTTPException(
            422,
            f"{purpose} legal source {source_id} has jurisdiction "
            f"{source.jurisdiction!r}; only BD sources may be linked to "
            "Bangladesh canonical rules",
        )
    return source


def _idempotency_key(payload: dict[str, Any]) -> str:
    """Derive the replay key of a request from its full canonical payload."""
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        .encode("utf-8")
    ).hexdigest()


@router.post(
    "/provisions",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def create_rule_provision(
    body: ProvisionCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    identity = (
        await db.execute(
            select(LegalRuleIdentity).where(
                LegalRuleIdentity.obligation_key == f"BD:NLC_ENGINE_REGISTRY_V2:{body.rule_id}",
                LegalRuleIdentity.identity_status == "ACTIVE",
            )
        )
    ).scalar_one_or_none()
    if identity is None or body.rule_id not in STATUTORY_RULE_REGISTRY:
        raise HTTPException(404, "Canonical rule identity not found")

    # The event ledger retains its existing FK to legal_rules.rule_id. This
    # check is only for event integrity; the provision itself binds to the
    # stable LegalRuleIdentity UUID, not the mutable legacy row.
    rule = (
        await db.execute(select(LegalRule).where(LegalRule.rule_id == body.rule_id))
    ).scalar_one_or_none()
    if rule is None:
        raise HTTPException(409, "Canonical identity has no matching event-ledger rule key")

    source = _require_bd_source(
        (
            await db.execute(
                select(LegalSource).where(LegalSource.id == body.source_id)
            )
        ).scalar_one_or_none(),
        body.source_id,
        "Registered",
    )

    if body.supersedes_provision_id is not None:
        previous = (
            await db.execute(
                select(LegalRuleProvision).where(
                    LegalRuleProvision.id == body.supersedes_provision_id
                )
            )
        ).scalar_one_or_none()
        if previous is None or previous.rule_id != body.rule_id:
            raise HTTPException(422, "Superseded provision must belong to the same canonical rule")

    text_hash = hashlib.sha256(body.exact_text.encode("utf-8")).hexdigest()
    idempotency_key = _idempotency_key(
        {
            **body.model_dump(mode="json", exclude={"exact_text"}),
            "exact_text_sha256": text_hash,
        }
    )
    replayed = (
        await db.execute(
            select(LegalRuleProvision).where(
                LegalRuleProvision.idempotency_key_sha256 == idempotency_key
            )
        )
    ).scalar_one_or_none()
    if replayed is not None:
        # A retry of an already committed request replays the original result
        # instead of duplicating provision and ledger evidence.
        original_event = (
            await db.execute(
                select(LegalRuleReleaseEvent)
                .where(
                    LegalRuleReleaseEvent.event_type == "RULE_PROVISION_MAPPED",
                    LegalRuleReleaseEvent.rule_id == body.rule_id,
                    LegalRuleReleaseEvent.event_metadata["provision_id"].astext
                    == str(replayed.id),
                )
                .order_by(LegalRuleReleaseEvent.sequence_no.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if original_event is None:
            raise HTTPException(
                409,
                "An identical provision exists without a replayable ledger "
                "event; refusing to duplicate evidence",
            )
        return {
            "provision_id": str(replayed.id),
            "rule_id": replayed.rule_id,
            "source_id": str(replayed.source_id),
            "source_version": source.version_label,
            "exact_text_sha256": replayed.exact_text_sha256,
            "source_evidence_state": _source_evidence_state(source),
            "legal_status": replayed.legal_status,
            "event_id": str(original_event.id),
            "event_hash": original_event.event_hash,
            "legal_approval_created": False,
            "scoring_configuration_changed": False,
            "idempotent_replay": True,
        }

    provision = LegalRuleProvision(
        **body.model_dump(exclude={"exact_text"}),
        canonical_rule_identity_id=identity.id,
        exact_text=body.exact_text,
        exact_text_sha256=text_hash,
        idempotency_key_sha256=idempotency_key,
        legal_status="UNRESOLVED",
        created_by=current_user.id,
    )
    db.add(provision)
    try:
        await db.flush()
    except IntegrityError as error:
        raise HTTPException(
            409,
            "An identical provision was recorded concurrently; retry the "
            "request to receive the original record",
        ) from error

    event = await _append_event(
        db,
        event_type="RULE_PROVISION_MAPPED",
        actor_id=current_user.id,
        reason=f"Structured statutory provision mapped to {body.rule_id}",
        rule_id=body.rule_id,
        source_id=source.id,
        metadata={
            "provision_id": str(provision.id),
            "mapping_role": body.mapping_role,
            "exact_text_sha256": text_hash,
            "source_version": source.version_label,
            "source_evidence_state": _source_evidence_state(source),
            "legal_status": "UNRESOLVED",
            "legal_approval_created": False,
        },
    )
    return {
        "provision_id": str(provision.id),
        "rule_id": provision.rule_id,
        "source_id": str(source.id),
        "source_version": source.version_label,
        "exact_text_sha256": text_hash,
        "source_evidence_state": _source_evidence_state(source),
        "legal_status": "UNRESOLVED",
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "legal_approval_created": False,
        "scoring_configuration_changed": False,
        "idempotent_replay": False,
    }


@router.post(
    "/provisions/{provision_id}/amendments",
    status_code=201,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def add_provision_amendment(
    provision_id: UUID,
    body: AmendmentCreate,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    provision = (
        await db.execute(
            select(LegalRuleProvision).where(LegalRuleProvision.id == provision_id)
        )
    ).scalar_one_or_none()
    if provision is None:
        raise HTTPException(404, "Mapped legal provision not found")

    amendment_source = _require_bd_source(
        (
            await db.execute(
                select(LegalSource).where(
                    LegalSource.id == body.amendment_source_id
                )
            )
        ).scalar_one_or_none(),
        body.amendment_source_id,
        "Amendment instrument",
    )

    amended_hash = (
        hashlib.sha256(body.amended_text.encode("utf-8")).hexdigest()
        if body.amended_text is not None else None
    )
    idempotency_key = _idempotency_key(
        {**body.model_dump(mode="json"), "provision_id": str(provision.id)}
    )
    replayed = (
        await db.execute(
            select(LegalProvisionAmendment).where(
                LegalProvisionAmendment.idempotency_key_sha256 == idempotency_key
            )
        )
    ).scalar_one_or_none()
    if replayed is not None:
        # A retry of an already committed request replays the original result
        # instead of duplicating amendment and ledger evidence.
        original_event = (
            await db.execute(
                select(LegalRuleReleaseEvent)
                .where(
                    LegalRuleReleaseEvent.event_type == "PROVISION_AMENDMENT_RECORDED",
                    LegalRuleReleaseEvent.rule_id == provision.rule_id,
                    LegalRuleReleaseEvent.event_metadata["amendment_id"].astext
                    == str(replayed.id),
                )
                .order_by(LegalRuleReleaseEvent.sequence_no.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if original_event is None:
            raise HTTPException(
                409,
                "An identical amendment exists without a replayable ledger "
                "event; refusing to duplicate evidence",
            )
        return {
            "amendment_id": str(replayed.id),
            "provision_id": str(replayed.provision_id),
            "rule_id": provision.rule_id,
            "amendment_type": replayed.amendment_type,
            "effective_from": (
                replayed.effective_from.isoformat() if replayed.effective_from else None
            ),
            "source_evidence_state": _source_evidence_state(amendment_source),
            "event_id": str(original_event.id),
            "event_hash": original_event.event_hash,
            "legal_status_changed": False,
            "idempotent_replay": True,
        }

    amendment = LegalProvisionAmendment(
        provision_id=provision.id,
        **body.model_dump(),
        amended_text_sha256=amended_hash,
        idempotency_key_sha256=idempotency_key,
        created_by=current_user.id,
    )
    db.add(amendment)
    try:
        await db.flush()
    except IntegrityError as error:
        raise HTTPException(
            409,
            "An identical amendment was recorded concurrently; retry the "
            "request to receive the original record",
        ) from error

    event = await _append_event(
        db,
        event_type="PROVISION_AMENDMENT_RECORDED",
        actor_id=current_user.id,
        reason=f"Amendment event recorded for {provision.rule_id}",
        rule_id=provision.rule_id,
        source_id=amendment_source.id,
        metadata={
            "provision_id": str(provision.id),
            "amendment_id": str(amendment.id),
            "amendment_type": body.amendment_type,
            "publication_date": body.publication_date.isoformat() if body.publication_date else None,
            "commencement_date": body.commencement_date.isoformat() if body.commencement_date else None,
            "effective_from": body.effective_from.isoformat() if body.effective_from else None,
            "effective_to": body.effective_to.isoformat() if body.effective_to else None,
            "amended_text_sha256": amended_hash,
            "source_evidence_state": _source_evidence_state(amendment_source),
        },
    )
    return {
        "amendment_id": str(amendment.id),
        "provision_id": str(provision.id),
        "rule_id": provision.rule_id,
        "amendment_type": amendment.amendment_type,
        "effective_from": amendment.effective_from.isoformat() if amendment.effective_from else None,
        "source_evidence_state": _source_evidence_state(amendment_source),
        "event_id": str(event.id),
        "event_hash": event.event_hash,
        "legal_status_changed": False,
        "idempotent_replay": False,
    }


@router.get("/rules/{rule_id}")
async def get_rule_traceability(
    rule_id: str,
    db: AsyncSession = Depends(get_db_for_user),
    current_user=Depends(get_current_user),
):
    identity = (
        await db.execute(
            select(LegalRuleIdentity).where(
                LegalRuleIdentity.obligation_key == f"BD:NLC_ENGINE_REGISTRY_V2:{rule_id}",
                LegalRuleIdentity.identity_status == "ACTIVE",
            )
        )
    ).scalar_one_or_none()
    if identity is None or rule_id not in STATUTORY_RULE_REGISTRY:
        raise HTTPException(404, "Canonical rule identity not found")

    provisions = (
        await db.execute(
            select(LegalRuleProvision)
            .where(LegalRuleProvision.canonical_rule_identity_id == identity.id)
            # sequence_no is the table's own monotonic insert-order key, so
            # the response is deterministic even when created_at collides and
            # never diverges from the event-ledger chronology.
            .order_by(LegalRuleProvision.sequence_no.asc())
        )
    ).scalars().all()
    provision_ids = [item.id for item in provisions]
    amendments = []
    if provision_ids:
        amendments = (
            await db.execute(
                select(LegalProvisionAmendment)
                .where(LegalProvisionAmendment.provision_id.in_(provision_ids))
                .order_by(LegalProvisionAmendment.sequence_no.asc())
            )
        ).scalars().all()

    source_ids = {item.source_id for item in provisions}
    source_ids.update(item.amendment_source_id for item in amendments)
    sources = []
    if source_ids:
        sources = (
            await db.execute(select(LegalSource).where(LegalSource.id.in_(source_ids)))
        ).scalars().all()
    sources_by_id = {item.id: item for item in sources}
    amendments_by_provision: dict[UUID, list[LegalProvisionAmendment]] = {}
    for item in amendments:
        amendments_by_provision.setdefault(item.provision_id, []).append(item)

    rows = []
    for item in provisions:
        source = sources_by_id[item.source_id]
        rows.append({
            "provision_id": str(item.id),
            "mapping_role": item.mapping_role,
            "legal_proposition": item.legal_proposition,
            "instrument": {
                "source_key": source.source_key,
                "citation": source.citation,
                "registered_at": source.created_at.isoformat() if source.created_at else None,
                "title": source.instrument_title,
                "type": source.instrument_type,
                "issuing_authority": source.issuing_authority,
                "version": source.version_label,
                "official_url": source.official_url,
                "source_evidence_state": _source_evidence_state(source),
                "publication_date": source.publication_date.isoformat() if source.publication_date else None,
                "source_effective_from": source.effective_from.isoformat() if source.effective_from else None,
                "source_effective_to": source.effective_to.isoformat() if source.effective_to else None,
                "artifact_sha256": source.artifact_sha256,
                "artifact_uri": source.artifact_uri,
            },
            "exact_locator": {
                "section": item.section_number,
                "subsection": item.subsection_number,
                "clause": item.clause_number,
                "rule": item.rule_number,
                "schedule": item.schedule_name,
                "paragraph": item.paragraph_number,
            },
            "exact_text": item.exact_text,
            "language": item.language,
            "source_locator": item.source_locator,
            "exact_text_sha256": item.exact_text_sha256,
            "effective_from": item.effective_from.isoformat() if item.effective_from else None,
            "effective_to": item.effective_to.isoformat() if item.effective_to else None,
            "effective_date_state": "RECORDED" if item.effective_from else "UNRESOLVED",
            "applicability_conditions": item.applicability_conditions,
            "applicability_state": (
                "DECLARED_NOT_EXECUTED" if item.applicability_conditions else "NOT_RECORDED"
            ),
            "exceptions": item.exceptions,
            "exception_state": "DECLARED_NOT_EXECUTED" if item.exceptions else "NOT_RECORDED",
            "legal_status": item.legal_status,
            "supersedes_provision_id": (
                str(item.supersedes_provision_id) if item.supersedes_provision_id else None
            ),
            "amendment_history_state": (
                "RECORDED" if amendments_by_provision.get(item.id) else "NOT_RECORDED"
            ),
            "amendments": [
                {
                    "amendment_id": str(change.id),
                    "amendment_type": change.amendment_type,
                    "source_key": sources_by_id[change.amendment_source_id].source_key,
                    "instrument_title": sources_by_id[change.amendment_source_id].instrument_title,
                    "instrument_citation": sources_by_id[change.amendment_source_id].citation,
                    "instrument_version": sources_by_id[change.amendment_source_id].version_label,
                    "source_registered_at": (
                        sources_by_id[change.amendment_source_id].created_at.isoformat()
                        if sources_by_id[change.amendment_source_id].created_at else None
                    ),
                    "official_url": sources_by_id[change.amendment_source_id].official_url,
                    "artifact_sha256": sources_by_id[change.amendment_source_id].artifact_sha256,
                    "artifact_uri": sources_by_id[change.amendment_source_id].artifact_uri,
                    "source_evidence_state": _source_evidence_state(
                        sources_by_id[change.amendment_source_id]
                    ),
                    "amendment_citation": change.amendment_citation,
                    "publication_date": change.publication_date.isoformat() if change.publication_date else None,
                    "commencement_date": change.commencement_date.isoformat() if change.commencement_date else None,
                    "effective_from": change.effective_from.isoformat() if change.effective_from else None,
                    "effective_to": change.effective_to.isoformat() if change.effective_to else None,
                    "previous_text": change.previous_text,
                    "amended_text": change.amended_text,
                    "amended_text_sha256": change.amended_text_sha256,
                    "transitional_provisions": change.transitional_provisions,
                    "savings_provisions": change.savings_provisions,
                    "source_locator": change.source_locator,
                }
                for change in amendments_by_provision.get(item.id, [])
            ],
        })

    return {
        "rule_id": rule_id,
        "canonical_identity_id": str(identity.id),
        "legal_proposition": STATUTORY_RULE_REGISTRY[rule_id].requirement,
        "provision_count": len(rows),
        "traceability_state": "NO_PROVISION_LINKED" if not rows else "PROVISION_LINKED_LEGAL_STATUS_UNRESOLVED",
        "provisions": rows,
        "legal_approval_claimed": False,
    }
