"""Company fact lifecycle integrated with the existing document vault."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.models.company_fact import CompanyFact
from app.compliance.fact_provenance import business_date_today, is_internal_profile_fact_key
from app.models.documents import Document
from app.compliance.fact_provenance import coerce_company_profile_fact_value
from app.services.score_invalidation import invalidate_company_score


class CompanyFactService:
    @staticmethod
    def _timestamps_equal(left: datetime | None, right: datetime | None) -> bool:
        if left is None or right is None:
            return left is right
        left_utc = left.replace(tzinfo=timezone.utc) if left.tzinfo is None else left.astimezone(timezone.utc)
        right_utc = right.replace(tzinfo=timezone.utc) if right.tzinfo is None else right.astimezone(timezone.utc)
        return left_utc == right_utc

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _mark_company_facts_changed(self, company_id: uuid.UUID) -> None:
        """Clear cached statutory results whenever source facts change."""
        await invalidate_company_score(self.db, company_id)

    @staticmethod
    def _normalize_fact_key(fact_key: str) -> str:
        from dataclasses import fields
        from typing import get_args, get_origin, get_type_hints

        from app.rule_engine import CompanyProfile

        normalized = fact_key.strip()
        allowed = {
            item.name
            for item in fields(CompanyProfile)
            if not is_internal_profile_fact_key(item.name)
        } - {"company_id", "company_name"}
        if normalized not in allowed:
            raise HTTPException(
                status_code=422,
                detail="fact_key must be a supported CompanyProfile fact; company identity and reviewer/system metadata are read-only.",
            )
        annotation = get_type_hints(CompanyProfile).get(normalized)
        candidates = get_args(annotation) or (annotation,)
        if (
            annotation in (list, dict, set, tuple)
            or get_origin(annotation) in (list, dict, set, tuple)
            or any(
                candidate in (list, dict, set, tuple)
                or get_origin(candidate) in (list, dict, set, tuple)
                for candidate in candidates
            )
        ):
            raise HTTPException(
                status_code=422,
                detail="Structured collection facts require a dedicated typed workflow and cannot be asserted through this scalar fact endpoint.",
            )
        return normalized

    async def _latest_fact_id(
        self, company_id: uuid.UUID, fact_key: str
    ) -> uuid.UUID | None:
        result = await self.db.execute(
            select(CompanyFact).where(
                CompanyFact.company_id == company_id,
                CompanyFact.fact_key == fact_key,
            )
        )
        rows = list(result.scalars().all())
        if not rows:
            return None
        superseded_ids = {
            row.supersedes_fact_id for row in rows if row.supersedes_fact_id is not None
        }
        tips = [row for row in rows if row.id not in superseded_ids]
        if len(tips) != 1:
            raise HTTPException(
                status_code=409,
                detail="Company fact version chain is ambiguous; manual reconciliation is required.",
            )
        return tips[0].id

    @staticmethod
    def _is_identical_unverified_assertion(
        existing: CompanyFact | None, *, fact_value: Any, actor_id: uuid.UUID,
        observed_on: date, source_reference: str | None, source_type: str | None,
        source_date: date | None, source_issuer: str | None,
    ) -> bool:
        """Recognize a retry of the same still-pending assertion, not a new version."""
        return bool(
            existing is not None
            and existing.trust_level == "USER_ASSERTED"
            and existing.verification_status == "UNVERIFIED"
            and existing.asserted_by == actor_id
            and existing.fact_value == fact_value
            and existing.observed_on == observed_on
            and existing.source_reference == source_reference
            and existing.source_type == source_type
            and existing.source_date == source_date
            and existing.source_issuer == source_issuer
        )

    async def assert_fact(
        self, *, company_id: uuid.UUID, fact_key: str, fact_value: Any,
        actor_id: uuid.UUID, observed_on: date, source_reference: str | None = None,
        source_type: str | None = None, source_date: date | None = None,
        source_issuer: str | None = None,
    ) -> CompanyFact:
        source_type = source_type.strip() if source_type else None
        source_reference = source_reference.strip() if source_reference else None
        source_issuer = source_issuer.strip() if source_issuer else None
        source_metadata = (source_type, source_date, source_issuer)
        if any(value is not None for value in source_metadata) and not all(
            (source_reference, source_type, source_date, source_issuer)
        ):
            raise HTTPException(
                status_code=422,
                detail="Structured source information requires source type, reference, date and issuer.",
            )
        if source_type and len(source_type) > 80:
            raise HTTPException(status_code=422, detail="source_type must be 80 characters or fewer.")
        if source_reference and len(source_reference) > 1000:
            raise HTTPException(status_code=422, detail="source_reference must be 1000 characters or fewer.")
        if source_issuer and len(source_issuer) > 255:
            raise HTTPException(status_code=422, detail="source_issuer must be 255 characters or fewer.")
        if source_date is not None and source_date > business_date_today():
            raise HTTPException(status_code=422, detail="Source date cannot be in the future.")
        if observed_on > business_date_today():
            raise HTTPException(status_code=422, detail="observed_on cannot be in the future.")
        raw_key = fact_key.strip()
        if raw_key in {"agm_court_order_evidence", "agm_court_order_lawyer_decision"}:
            raise HTTPException(
                status_code=422,
                detail="Court-order evidence and lawyer decisions must use the document-backed verification workflow; self-asserted trust metadata is not accepted.",
            )
        normalized_key = self._normalize_fact_key(raw_key)
        if isinstance(fact_value, dict) and any(
            key in fact_value for key in ("authenticated", "verified_by", "verified_at")
        ):
            raise HTTPException(
                status_code=422,
                detail="Authentication and verification metadata are assigned only by the independent document-verification workflow.",
            )
        try:
            fact_value = coerce_company_profile_fact_value(normalized_key, fact_value)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        fact_value = jsonable_encoder(fact_value)
        await self.db.execute(
            select(Company.id).where(Company.id == company_id).with_for_update()
        )
        previous_id = await self._latest_fact_id(company_id, normalized_key)
        if previous_id is not None:
            previous_result = await self.db.execute(
                select(CompanyFact).where(CompanyFact.id == previous_id)
            )
            previous = previous_result.scalar_one_or_none()
            if self._is_identical_unverified_assertion(
                previous,
                fact_value=fact_value,
                actor_id=actor_id,
                observed_on=observed_on,
                source_reference=source_reference,
                source_type=source_type,
                source_date=source_date,
                source_issuer=source_issuer,
            ):
                # Company row lock above serializes retries. Return the original
                # pending fact so a lost response cannot create a new version
                # that makes the original impossible to verify.
                return previous
        fact = CompanyFact(
            company_id=company_id, fact_key=normalized_key, fact_value=fact_value,
            trust_level="USER_ASSERTED", asserted_by=actor_id, observed_on=observed_on,
            source_reference=source_reference, source_type=source_type,
            source_date=source_date, source_issuer=source_issuer,
            verification_status="UNVERIFIED", supersedes_fact_id=previous_id,
        )
        self.db.add(fact)
        await self.db.flush()
        await self._mark_company_facts_changed(company_id)
        from app.services.domain_events import DomainEventType, publish_domain_event
        await publish_domain_event(
            self.db, company_id=company_id,
            event_type=DomainEventType.COMPANY_FACT_ASSERTED,
            aggregate_type="company_fact", aggregate_id=fact.id, actor_id=actor_id,
            payload={"fact_key": normalized_key, "trust_level": fact.trust_level,
                     "verification_status": fact.verification_status},
        )
        await self.db.refresh(fact)
        return fact

    async def record_document_fact(
        self, *, document_id: uuid.UUID, fact_key: str, fact_value: Any,
        actor_id: uuid.UUID, observed_on: date,
    ) -> CompanyFact:
        if observed_on > business_date_today():
            raise HTTPException(status_code=422, detail="observed_on cannot be in the future.")
        result = await self.db.execute(
            select(Document).where(Document.id == document_id, Document.is_active.is_(True))
        )
        document = result.scalar_one_or_none()
        if document is None:
            raise HTTPException(status_code=404, detail="Active source document not found.")
        if document.ai_generated:
            raise HTTPException(
                status_code=422,
                detail="AI-generated drafts cannot be used as source evidence for company facts.",
            )
        if document.created_by is None or document.created_at is None:
            raise HTTPException(
                status_code=422,
                detail="The source document has no recorded uploader/timestamp and cannot establish document provenance.",
            )
        normalized_key = fact_key.strip()
        if normalized_key in {"agm_court_order_evidence", "agm_court_order_lawyer_decision"}:
            if not isinstance(fact_value, dict):
                raise HTTPException(status_code=422, detail="AGM court-order facts must be structured objects.")
            try:
                if normalized_key == "agm_court_order_evidence":
                    from app.compliance.agm_court_order import AgmCourtOrderEvidence
                    parsed_order = AgmCourtOrderEvidence.from_mapping(fact_value)
                    if parsed_order.authenticated or parsed_order.verified_by or parsed_order.verified_at:
                        raise ValueError("Court-order authentication metadata is assigned only by the independent fact-verification step.")
                else:
                    from app.compliance.agm_court_order import AgmLawyerDecision
                    AgmLawyerDecision.from_mapping(fact_value)
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        else:
            normalized_key = self._normalize_fact_key(normalized_key)
            try:
                fact_value = coerce_company_profile_fact_value(normalized_key, fact_value)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        fact_value = jsonable_encoder(fact_value)
        # Lock order is Company -> Document -> CompanyFact. The first read is
        # only an ownership lookup; eligibility must be rechecked under lock.
        await self.db.execute(
            select(Company.id).where(Company.id == document.company_id).with_for_update()
        )
        locked_document_result = await self.db.execute(
            select(Document)
            .where(
                Document.id == document_id,
                Document.company_id == document.company_id,
            )
            .with_for_update()
        )
        locked_document = locked_document_result.scalar_one_or_none()
        if locked_document is None or not locked_document.is_active:
            raise HTTPException(status_code=404, detail="Active source document not found.")
        if locked_document.ai_generated:
            raise HTTPException(
                status_code=422,
                detail="AI-generated drafts cannot be used as source evidence for company facts.",
            )
        if locked_document.created_by is None or locked_document.created_at is None:
            raise HTTPException(
                status_code=422,
                detail="The source document has no recorded uploader/timestamp and cannot establish document provenance.",
            )
        document = locked_document
        locked_company = await self.db.execute(
            select(Company.id)
            .where(Company.id == document.company_id)
            .with_for_update()
        )
        if locked_company.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Source document company is no longer available.")
        # Re-read and lock the source document only after acquiring the company
        # lock. This closes the eligibility race between the initial lookup and
        # fact insertion (deactivation, AI-draft conversion, or provenance change).
        locked_document_result = await self.db.execute(
            select(Document)
            .where(
                Document.id == document_id,
                Document.company_id == document.company_id,
                Document.is_active.is_(True),
                Document.ai_generated.is_(False),
            )
            .with_for_update()
        )
        document = locked_document_result.scalar_one_or_none()
        if document is None:
            raise HTTPException(
                status_code=409,
                detail="Source document is no longer an active eligible vault document.",
            )
        if document.created_by is None or document.created_at is None:
            raise HTTPException(
                status_code=422,
                detail="The locked source document has no uploader/timestamp provenance.",
            )
        existing_result = await self.db.execute(
            select(CompanyFact)
            .where(
                CompanyFact.company_id == document.company_id,
                CompanyFact.fact_key == normalized_key,
                CompanyFact.document_id == document.id,
            )
            .order_by(CompanyFact.created_at.desc(), CompanyFact.id.desc())
            .limit(1)
        )
        existing = existing_result.scalar_one_or_none()

        def source_payload(value: Any) -> Any:
            # Verification metadata is assigned by this service, not by the uploader.
            # Verification metadata is generated by this service after upload;
            # it is not part of the uploader's submitted source payload.
            if isinstance(value, dict):
                return {
                    key: item for key, item in value.items()
                    if key not in {"authenticated", "verified_by", "verified_at"}
                }
            return value

        if (
            existing is not None
            and existing.verification_status not in {"REJECTED", "SUPERSEDED"}
            and source_payload(existing.fact_value) == source_payload(fact_value)
            and existing.observed_on == observed_on
            and existing.authorized_uploader_id == document.created_by
            and self._timestamps_equal(existing.uploaded_at, document.created_at)
        ):
            return existing

        # A delayed retry of a superseded payload must not overwrite a newer
        # correction from the same document. Intentional reversion needs a new source.
        history_result = await self.db.execute(
            select(CompanyFact).where(
                CompanyFact.company_id == document.company_id,
                CompanyFact.fact_key == normalized_key,
                CompanyFact.document_id == document.id,
            ).order_by(CompanyFact.created_at.asc(), CompanyFact.id.asc())
        )
        history = list(history_result.scalars().all())
        if existing is not None and source_payload(existing.fact_value) != source_payload(fact_value):
            if any(source_payload(item.fact_value) == source_payload(fact_value) for item in history):
                raise HTTPException(
                    status_code=409,
                    detail="This document payload was already superseded; a delayed retry cannot replace the newer correction.",
                )
        previous_id = await self._latest_fact_id(document.company_id, normalized_key)
        fact = CompanyFact(
            company_id=document.company_id,
            fact_key=normalized_key,
            fact_value=fact_value,
            trust_level="AUTHORIZED_DOCUMENT_BACKED",
            asserted_by=actor_id,
            observed_on=observed_on,
            source_reference=f"document:{document.id}",
            document_id=document.id,
            authorized_uploader_id=document.created_by,
            uploaded_at=document.created_at,
            verification_status="UNVERIFIED",
            supersedes_fact_id=previous_id,
        )
        self.db.add(fact)
        await self.db.flush()
        await self._mark_company_facts_changed(document.company_id)
        from app.services.domain_events import DomainEventType, publish_domain_event
        await publish_domain_event(
            self.db, company_id=document.company_id,
            event_type=DomainEventType.COMPANY_FACT_ASSERTED,
            aggregate_type="company_fact", aggregate_id=fact.id, actor_id=actor_id,
            payload={"fact_key": normalized_key, "trust_level": fact.trust_level,
                     "verification_status": fact.verification_status,
                     "source_document_id": str(document.id)},
        )
        await self.db.refresh(fact)
        return fact

    async def verify_fact(
        self, *, fact_id: uuid.UUID, reviewer_id: uuid.UUID,
        decision: str, note: str | None = None,
    ) -> CompanyFact:
        decision = decision.upper()
        if decision not in {"VERIFIED", "REJECTED"}:
            raise HTTPException(status_code=422, detail="Decision must be VERIFIED or REJECTED. Supersession is recorded by creating a new fact version.")
        result = await self.db.execute(select(CompanyFact).where(CompanyFact.id == fact_id))
        fact = result.scalar_one_or_none()
        if fact is None:
            raise HTTPException(status_code=404, detail="Company fact not found.")

        # Serialize verification against concurrent fact-version creation.
        await self.db.execute(
            select(Company.id).where(Company.id == fact.company_id).with_for_update()
        )
        # Keep the same lock order as fact ingestion: Company -> Document -> Fact.
        # This closes the race where a source is deactivated while verification waits.
        source_document = None
        if decision == "VERIFIED":
            doc_result = await self.db.execute(
                select(Document)
                .where(
                    Document.id == fact.document_id,
                    Document.company_id == fact.company_id,
                )
                .with_for_update()
            )
            source_document = doc_result.scalar_one_or_none()
            if (
                source_document is None
                or not source_document.is_active
                or source_document.ai_generated
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Source document is no longer an active eligible vault document.",
                )
            if source_document.created_by is None or source_document.created_at is None:
                raise HTTPException(
                    status_code=409,
                    detail="Source document uploader/timestamp provenance is missing.",
                )
            if (
                source_document.created_by != fact.authorized_uploader_id
                or not self._timestamps_equal(source_document.created_at, fact.uploaded_at)
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Source document uploader or upload timestamp no longer matches the recorded fact provenance.",
                )
        locked_result = await self.db.execute(
            select(CompanyFact).where(CompanyFact.id == fact_id).with_for_update()
        )
        fact = locked_result.scalar_one_or_none()
        if fact is None:
            raise HTTPException(status_code=404, detail="Company fact not found.")
        if fact.verification_status == "SUPERSEDED":
            raise HTTPException(status_code=409, detail="A superseded fact cannot be re-verified; create a new fact version.")
        successor = await self.db.execute(
            select(CompanyFact.id).where(CompanyFact.supersedes_fact_id == fact.id).limit(1)
        )
        if successor.scalar_one_or_none() is not None:
            raise HTTPException(status_code=409, detail="A newer fact version already supersedes this record.")
        if decision == "VERIFIED":
            if source_document is None or source_document.id != fact.document_id:
                raise HTTPException(
                    status_code=409,
                    detail="The verified fact no longer references its locked source document.",

        verified_at = datetime.now(timezone.utc)
        verified_fact: CompanyFact
        if fact.trust_level == "USER_ASSERTED" and decision == "VERIFIED":
            if not all((fact.source_reference, fact.source_type, fact.source_date, fact.source_issuer)):
                raise HTTPException(
                    status_code=422,
                    detail="Document-free verification requires source type, source reference, source date and issuing authority.",
                )
            if not note or len(note.strip()) < 8:
                raise HTTPException(
                    status_code=422,
                    detail="A verification note describing the source-reference check is required.",
                )
            if reviewer_id == fact.asserted_by:
                raise HTTPException(
                    status_code=403,
                    detail="The person who asserted the fact cannot independently verify its source reference.",
                )
            # Promote by appending a new, immutable verified version. The
            # original user assertion remains in the audit chain.
            fact.verification_status = "SUPERSEDED"
            fact.verification_note = "Superseded by an independently verified structured source-reference version."
            # The database insert trigger requires the parent assertion to be
            # visibly SUPERSEDED before its verified successor is inserted.
            await self.db.flush()
            verified_fact = CompanyFact(
                company_id=fact.company_id,
                fact_key=fact.fact_key,
                fact_value=fact.fact_value,
                observed_on=fact.observed_on,
                trust_level="AUTHORIZED_REFERENCE_BACKED",
                asserted_by=fact.asserted_by,
                source_reference=fact.source_reference,
                source_type=fact.source_type,
                source_date=fact.source_date,
                source_issuer=fact.source_issuer,
                document_id=None,
                authorized_uploader_id=None,
                uploaded_at=None,
                verification_status="VERIFIED",
                verified_by=reviewer_id,
                verified_at=verified_at,
                verification_note=note.strip(),
                supersedes_fact_id=fact.id,
            )
            self.db.add(verified_fact)
            await self.db.flush()
        elif fact.trust_level == "AUTHORIZED_DOCUMENT_BACKED":
            if decision == "VERIFIED":
                if fact.document_id is None:
                    raise HTTPException(status_code=422, detail="Document-backed fact has no source document.")
                doc_result = await self.db.execute(
                    select(Document).where(
                        Document.id == fact.document_id,
                        Document.company_id == fact.company_id,
                        Document.is_active.is_(True),
                        Document.ai_generated.is_(False),
                    )
                order_payload.update({
                    "authenticated": True,
                    "verified_by": str(reviewer_id),
                    "verified_at": verified_at.isoformat(),
                })
                fact.fact_value = jsonable_encoder(order_payload)
            elif fact.fact_key == "agm_court_order_lawyer_decision":
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "No independently administered counsel credential registry is configured; "
                        "a lawyer-decision fact cannot be marked verified from self-asserted metadata."
                    ),
                )
            fact.verified_by = reviewer_id
            fact.verified_at = verified_at
        else:
                )
                source_document = doc_result.scalar_one_or_none()
                if source_document is None:
                    raise HTTPException(status_code=409, detail="Source document is no longer an active eligible vault document.")
                if (
                    source_document.created_by != fact.authorized_uploader_id
                    or not self._timestamps_equal(source_document.created_at, fact.uploaded_at)
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="Source document uploader or upload timestamp no longer matches the recorded fact provenance.",
                    )
                if fact.fact_key == "agm_court_order_evidence":
                    from app.compliance.agm_court_order import AgmCourtOrderEvidence
                    order_payload = dict(fact.fact_value or {})
                    order = AgmCourtOrderEvidence.from_mapping(order_payload)
                    if order.order_status == "UNKNOWN":
                        raise HTTPException(
                            status_code=422,
                            detail="A current court-order status must be checked and recorded before verification.",
                        )
                    if fact.observed_on < business_date_today() - timedelta(days=30):
                        raise HTTPException(
                            status_code=422,
                            detail="The recorded court-order status observation is stale; record a new document-backed fact after a fresh status check.",
                        )
                    if reviewer_id == fact.authorized_uploader_id:
                        raise HTTPException(
                            status_code=403,
                            detail="The document uploader cannot independently verify the court-order fact.",
                        )
                    order_payload.update({
                        "authenticated": True,
                        "verified_by": str(reviewer_id),
                        "verified_at": verified_at.isoformat(),
                    })
                    fact.fact_value = jsonable_encoder(order_payload)
                elif fact.fact_key == "agm_court_order_lawyer_decision":
                    from app.compliance.agm_court_order import AgmLawyerDecision
                    lawyer_decision = AgmLawyerDecision.from_mapping(dict(fact.fact_value or {}))
                    if (
                        str(reviewer_id) == lawyer_decision.reviewer_id
                        or str(reviewer_id) != lawyer_decision.reviewer_qualification_verified_by
                        or lawyer_decision.reviewer_qualification_verified_at > verified_at
                    ):
                        raise HTTPException(
                            status_code=403,
                            detail="The decision's counsel qualification must be verified by a separate reviewer recorded as its qualification verifier.",
                        )
                fact.verified_by = reviewer_id
                fact.verified_at = verified_at
                fact.verification_status = "VERIFIED"
                fact.verification_note = note
            else:
                fact.verified_by = None
                fact.verified_at = None
                fact.verification_status = "REJECTED"
                fact.verification_note = note
            verified_fact = fact
        elif fact.trust_level == "AUTHORIZED_REFERENCE_BACKED" and decision == "REJECTED":
            fact.verified_by = None
            fact.verified_at = None
            fact.verification_status = "REJECTED"
            fact.verification_note = note
            verified_fact = fact
        elif fact.trust_level == "USER_ASSERTED" and decision == "REJECTED":
            fact.verified_by = None
            fact.verified_at = None
            fact.verification_status = "REJECTED"
            fact.verification_note = note
            verified_fact = fact
        else:
            raise HTTPException(
                status_code=409,
                detail="This fact trust level cannot be promoted by this action. Submit a new structured fact version or use the document-backed verification path.",
            )

        await self.db.flush()
        await self._mark_company_facts_changed(fact.company_id)
        from app.services.domain_events import DomainEventType, publish_domain_event
        await publish_domain_event(
            self.db, company_id=fact.company_id,
            event_type=DomainEventType.COMPANY_FACT_VERIFIED,
            aggregate_type="company_fact", aggregate_id=verified_fact.id, actor_id=reviewer_id,
            payload={
                "fact_key": fact.fact_key,
                "verification_status": decision,
                "trust_level": verified_fact.trust_level,
                "source_reference": verified_fact.source_reference,
            },
        )
        await self.db.refresh(verified_fact)
        return verified_fact

    async def list_current(self, company_id: uuid.UUID) -> list[CompanyFact]:
        result = await self.db.execute(
            select(CompanyFact)
            .where(CompanyFact.company_id == company_id)
            .order_by(CompanyFact.fact_key, CompanyFact.created_at.desc(), CompanyFact.id.desc())
        )
        from app.compliance.fact_provenance import resolve_current_fact_versions

        try:
            latest, _pending_successors = resolve_current_fact_versions(
                result.scalars().all()
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return latest


def fact_response(fact: CompanyFact) -> dict[str, Any]:
    payload = fact.provenance_payload()
    payload.update({
        "company_id": str(fact.company_id),
        "fact_value": fact.fact_value,
        "verification_note": fact.verification_note,
    })
    return payload
