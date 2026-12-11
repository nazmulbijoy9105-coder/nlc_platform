"""Read-only SQLAlchemy adapter for the canonical legal-rule registry.

The adapter never creates sessions, changes roles, commits, or grants access.
Callers must pass an application session already established by the normal
authentication/RLS dependency. Database grants and RLS remain authoritative.
Migration 0117 grants SELECT only to authenticated signed runtime
principals under RLS; all writes remain denied.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rules import LegalRuleAlias, LegalRuleIdentity, LegalRuleRevision
from app.rule_engine.canonical_identity import RuleResolution, resolve_rule_identity


def _row_identity(row: LegalRuleIdentity) -> dict[str, Any]:
    return {
        "identity_status": row.identity_status,
        "jurisdiction": row.jurisdiction,
    }


def _row_alias(row: LegalRuleAlias) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "source_namespace": row.source_namespace,
        "historical_rule_id": row.historical_rule_id,
        "canonical_rule_id": str(row.canonical_rule_id),
        "resolution_status": row.resolution_status,
        "valid_from": row.valid_from,
        "valid_to": row.valid_to,
    }


def _row_revision(row: LegalRuleRevision) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "canonical_rule_id": str(row.canonical_rule_id),
        "revision_number": row.revision_number,
        "effective_from": row.effective_from,
        "effective_to": row.effective_to,
        "definition_json": row.definition_json,
        "definition_hash": row.definition_hash,
        "approval_state": row.approval_state,
        "evaluator_name": row.evaluator_name,
        "evaluator_version": row.evaluator_version,
        "evaluator_artifact_hash": row.evaluator_artifact_hash,
    }


async def resolve_from_registry(
    session: AsyncSession,
    *,
    source_namespace: str,
    historical_rule_id: str,
    effective_date: date,
    jurisdiction: str,
) -> RuleResolution:
    """Load one namespaced alias and its identity/revisions, then resolve.

    A date-time is rejected by the pure resolver before any database query.
    DB permission/connectivity failures are reported without leaking SQL or
    connection details. No fallback to legacy legal_rules is permitted.
    """
    if not isinstance(effective_date, date) or isinstance(effective_date, datetime):
        return resolve_rule_identity(
            source_namespace=source_namespace,
            historical_rule_id=historical_rule_id,
            effective_date=effective_date,
            aliases=(),
            identities={},
            revisions=(),
        )
    if not source_namespace or not historical_rule_id or not jurisdiction:
        return RuleResolution(
            status="INVALID_LOOKUP_KEY",
            source_namespace=source_namespace,
            historical_rule_id=historical_rule_id,
            effective_date=effective_date,
            detail="Source namespace, historical rule ID and jurisdiction are required.",
        )

    try:
        alias_rows = (
            await session.execute(
                select(LegalRuleAlias).where(
                    LegalRuleAlias.source_namespace == source_namespace,
                    LegalRuleAlias.historical_rule_id == historical_rule_id,
                )
            )
        ).scalars().all()

        if not alias_rows:
            return resolve_rule_identity(
                source_namespace=source_namespace,
                historical_rule_id=historical_rule_id,
                effective_date=effective_date,
                aliases=(),
                identities={},
                revisions=(),
            )

        identity_ids = {row.canonical_rule_id for row in alias_rows}
        identity_rows = (
            await session.execute(
                select(LegalRuleIdentity).where(LegalRuleIdentity.id.in_(identity_ids))
            )
        ).scalars().all()
        if not identity_rows:
            # Alias rows have a restrictive FK to identities. A missing target
            # here therefore indicates an RLS/visibility problem, not a valid
            # absent identity; do not misreport it as a clean "not found".
            return RuleResolution(
                status="REGISTRY_UNAVAILABLE",
                source_namespace=source_namespace,
                historical_rule_id=historical_rule_id,
                effective_date=effective_date,
                detail="Registry alias exists but its canonical identity is not visible to this database session.",
            )
        identities = {str(row.id): _row_identity(row) for row in identity_rows}

        revision_rows = (
            await session.execute(
                select(LegalRuleRevision).where(
                    LegalRuleRevision.canonical_rule_id.in_(identity_ids)
                )
            )
        ).scalars().all()

        # Never let an alias silently cross a jurisdiction boundary.
        for identity in identities.values():
            if identity.get("jurisdiction") != jurisdiction:
                return RuleResolution(
                    status="JURISDICTION_MISMATCH",
                    source_namespace=source_namespace,
                    historical_rule_id=historical_rule_id,
                    effective_date=effective_date,
                    detail="Canonical identity jurisdiction does not match the requested jurisdiction.",
                )

        return resolve_rule_identity(
            source_namespace=source_namespace,
            historical_rule_id=historical_rule_id,
            effective_date=effective_date,
            aliases=[_row_alias(row) for row in alias_rows],
            identities=identities,
            revisions=[_row_revision(row) for row in revision_rows],
        )
    except DBAPIError:
        return RuleResolution(
            status="REGISTRY_UNAVAILABLE",
            source_namespace=source_namespace,
            historical_rule_id=historical_rule_id,
            effective_date=effective_date,
            detail="Canonical registry could not be read with the supplied database session.",
        )


def _release_event_chain_is_valid(events: list[Any]) -> bool:
    """Verify the complete append-only owner-decision event hash chain."""
    previous_hash = None
    for event in events:
        # PostgreSQL identity sequences may legitimately have gaps after
        # rolled-back inserts; hash continuity, not sequence contiguity, is
        # the integrity condition.
        if event["previous_event_hash"] != previous_hash:
            return False
        created_at = event["created_at"]
        if not isinstance(created_at, datetime) or created_at.tzinfo is None:
            return False
        payload = {
            "event_type": event["event_type"],
            "release_scope": event["release_scope"],
            "decision": event["decision"],
            "rule_id": event["rule_id"],
            "source_id": str(event["source_id"]) if event["source_id"] else None,
            "mapping_id": str(event["mapping_id"]) if event["mapping_id"] else None,
            "deadline_definition_id": (
                str(event["deadline_definition_id"])
                if event["deadline_definition_id"] else None
            ),
            "actor_id": str(event["actor_id"]),
            "reason": event["reason"],
            "metadata": event["event_metadata"] or {},
            "previous_event_hash": previous_hash,
            "created_at": created_at.isoformat(),
        }
        digest = hashlib.sha256(
            json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        ).hexdigest()
        if digest != event["event_hash"]:
            return False
        previous_hash = digest
    return True


def _valid_legal_approval_evidence(
    evidence: Any,
    *,
    rule_id: str,
    revision: Any,
    event: Any,
    trusted_reviewer_record: Any = None,
    effective_date: date | None = None,
) -> bool:
    """Validate the persisted practitioner review plus separate owner event.

    This schema is intentionally strict. A product-owner event alone is not
    legal verification; a registry revision or identity match alone is not
    approval. Missing or malformed evidence never authorizes a finding.
    """
    if not isinstance(evidence, dict):
        return False
    # Reviewer name, qualification and enrolment text are claims, not trust
    # anchors. Until the independently verified credential registry is
    # loaded from the database and passed here, no persisted approval can
    # authorize a rule.
    if not isinstance(trusted_reviewer_record, dict):
        return False
    if evidence.get("approval_policy") != (
        "qualified_bd_legal_practitioner_plus_product_owner_disposition"
    ):
        return False
    legal = evidence.get("qualified_legal_review")
    source_evidence = evidence.get("source_evidence")
    owner = evidence.get("product_owner_disposition")
    if not all(isinstance(value, dict) for value in (legal, source_evidence, owner)):
        return False

    required_legal = (
        "reviewer_id", "reviewer_name", "reviewer_qualification", "enrolment_number",
        "reviewer_credential_record_id", "reviewer_credential_sha256",
        "reviewed_at", "exact_proposition", "applicability_analysis",
        "exceptions_analysis", "remedy_analysis",
    )
    if (
        legal.get("decision") != "VALIDATED"
        or legal.get("jurisdiction") != "BD"
        or str(legal.get("reviewer_id") or "") != str(trusted_reviewer_record.get("reviewer_id") or "")
        or str(legal.get("reviewer_credential_record_id") or "") != str(trusted_reviewer_record.get("id") or "")
        or legal.get("enrolment_number") != trusted_reviewer_record.get("enrolment_number")
        or legal.get("reviewer_credential_sha256") != trusted_reviewer_record.get("credential_sha256")
        or trusted_reviewer_record.get("jurisdiction") != "BD"
        or trusted_reviewer_record.get("status") != "ACTIVE"
        or trusted_reviewer_record.get("verified_by") == trusted_reviewer_record.get("reviewer_id")
        or not trusted_reviewer_record.get("verified_at")
        or not trusted_reviewer_record.get("credential_evidence_uri")
        or legal.get("rule_id") != rule_id
        or any(not str(legal.get(key) or "").strip() for key in required_legal)
        or legal.get("source_artifact_bytes_independently_checked") is not True
    ):
        return False
    try:
        reviewed_at = date.fromisoformat(str(legal["reviewed_at"])[:10])
    except (TypeError, ValueError):
        return False
    if reviewed_at > date.today():
        return False
    credential_verified_at = trusted_reviewer_record.get("verified_at")
    credential_valid_from = trusted_reviewer_record.get("valid_from")
    credential_valid_to = trusted_reviewer_record.get("valid_to")
    credential_hash = str(trusted_reviewer_record.get("credential_sha256") or "")
    if (
        not isinstance(credential_verified_at, datetime)
        or credential_verified_at.tzinfo is None
        or credential_verified_at.date() > reviewed_at
        or not isinstance(credential_valid_from, date)
        or credential_valid_from > reviewed_at
        or (
            effective_date is not None
            and (
                credential_valid_from > effective_date
                or (credential_valid_to is not None and effective_date >= credential_valid_to)
            )
        )
        or (credential_valid_to is not None and (
            not isinstance(credential_valid_to, date) or reviewed_at >= credential_valid_to
        ))
        or not re.fullmatch(r"[0-9a-f]{64}", credential_hash)
        or not str(trusted_reviewer_record.get("credential_evidence_uri") or "").strip()
        or not trusted_reviewer_record.get("verified_by")
        or str(trusted_reviewer_record.get("verified_by")) == str(trusted_reviewer_record.get("reviewer_id"))
    ):
        return False

    source_hash = str(source_evidence.get("artifact_sha256") or "")
    if (
        not re.fullmatch(r"[0-9a-f]{64}", source_hash)
        or legal.get("source_artifact_sha256") != source_hash
        or not source_evidence.get("source_id")
        or not source_evidence.get("mapping_id")
        or source_evidence.get("artifact_bytes_independently_checked") is not True
        or source_evidence.get("complete_source_set") is not True
        or not isinstance(source_evidence.get("source_set"), list)
        or len(source_evidence.get("source_set")) != 1
    ):
        return False
    if (
        owner.get("decision") != "APPROVED"
        or not owner.get("actor_id")
        or not re.fullmatch(r"[0-9a-f]{64}", str(owner.get("event_hash") or ""))
    ):
        return False
    source_set_entry = source_evidence["source_set"][0]
    if (
        not isinstance(source_set_entry, dict)
        or str(source_set_entry.get("source_id")) != str(source_evidence["source_id"])
        or str(source_set_entry.get("mapping_id")) != str(source_evidence["mapping_id"])
        or source_set_entry.get("artifact_sha256") != source_hash
        or source_set_entry.get("provision_citation") != legal.get("exact_provision")
    ):
        return False

    definition = revision["definition_json"]
    if not isinstance(definition, dict):
        return False
    from app.rule_engine.canonical_identity import canonical_definition_hash
    try:
        if canonical_definition_hash(definition) != revision["definition_hash"]:
            return False
    except (TypeError, ValueError):
        return False
    evaluator_path = Path(__file__).with_name("engine.py")
    try:
        current_evaluator_hash = hashlib.sha256(evaluator_path.read_bytes()).hexdigest()
    except OSError:
        return False
    if (
        revision["evaluator_artifact_hash"] != current_evaluator_hash
        or not re.fullmatch(r"[0-9a-f]{64}", str(revision["evaluator_artifact_hash"] or ""))
    ):
        return False

    if (
        event is None
        or str(event["event_hash"]) != owner["event_hash"]
        or str(event["actor_id"]) != str(owner["actor_id"])
        or event["event_type"] != "PRODUCT_OWNER_APPROVED"
        or event["release_scope"] != "SCORING"
        or event["decision"] != "APPROVED"
        or event["rule_id"] != rule_id
        or str(event["source_id"]) != str(source_evidence["source_id"])
        or str(event["mapping_id"]) != str(source_evidence["mapping_id"])
    ):
        return False
    metadata = event["event_metadata"] or {}
    if (
        metadata.get("decision_basis") != "AUTHENTICATED_SUPER_ADMIN_PRODUCT_OWNER"
        or metadata.get("accepted_rule_id") != rule_id
        or metadata.get("reviewer_id") != str(event["actor_id"])
        or metadata.get("source_artifact_sha256") != source_hash
        or metadata.get("source_artifact_uri") != event["artifact_uri"]
        or metadata.get("source_artifact_bytes_independently_checked") is not False
        or metadata.get("legal_verification_status_unchanged") is not True
    ):
        return False

    source = event
    if (
        source["artifact_sha256"] != source_hash
        or not str(source["artifact_uri"] or "").strip()
        or source["mapping_kind"] != "RULE_BASIS"
        or not str(source["provision_citation"] or "").strip()
        or source["provision_citation"] != legal.get("exact_provision")
        or revision["provision_reference"] != legal.get("exact_provision")
        or not str(source["mapping_rationale"] or "").strip()
        or source["mapping_rule_id"] != rule_id
        or source["source_effective_from"] != revision["effective_from"]
        or source["source_effective_to"] != revision["effective_to"]
    ):
        return False
    return True


async def load_persisted_legal_approval_rule_ids(
    session: AsyncSession,
    *,
    effective_date: date,
) -> frozenset[str]:
    """Return only RJSC rule IDs with complete, current persisted legal approval.

    Reads use the caller's existing signed app session, the 0117 canonical
    registry SELECT/RLS policy, and the 0133 scoped credential validator. No static/in-process allowlist is trusted. Every qualifying rule
    must have one resolved canonical alias, one active dated revision, a
    matching canonical definition digest, a qualified Bangladesh-practitioner
    review, a separately authenticated product-owner approval event, source
    and mapping parity, and an intact global event hash chain.
    """
    if not isinstance(effective_date, date) or isinstance(effective_date, datetime):
        return frozenset()
    try:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT i.obligation_key, i.identity_status, i.jurisdiction,
                           a.historical_rule_id, a.source_namespace,
                           a.resolution_status, a.valid_from AS alias_valid_from,
                           a.valid_to AS alias_valid_to,
                           r.id AS revision_id, r.effective_from, r.effective_to,
                           r.provision_reference, r.definition_json, r.definition_hash, r.approval_state,
                           r.approval_evidence, r.evaluator_artifact_hash
                      FROM public.legal_rule_identities i
                      JOIN public.legal_rule_aliases a
                        ON a.canonical_rule_id = i.id
                      JOIN public.legal_rule_revisions r
                        ON r.canonical_rule_id = i.id
                     WHERE i.jurisdiction = 'BD'
                       AND i.identity_status = 'ACTIVE'
                       AND a.source_namespace = 'NLC_ENGINE_REGISTRY_V2'
                       AND a.resolution_status = 'RESOLVED'
                       AND a.valid_from <= :effective_date
                       AND (a.valid_to IS NULL OR :effective_date < a.valid_to)
                       AND r.approval_state = 'APPROVED'
                       AND r.effective_from <= :effective_date
                       AND (r.effective_to IS NULL OR :effective_date < r.effective_to)
                    """
                ),
                {"effective_date": effective_date},
            )
        ).mappings().all()
        if not rows:
            return frozenset()

        events = (
            await session.execute(
                text(
                    """
                    SELECT e.sequence_no, e.event_type, e.release_scope, e.decision,
                           e.rule_id, e.source_id, e.mapping_id, e.deadline_definition_id,
                           e.actor_id, e.reason, e.event_metadata, e.previous_event_hash,
                           e.event_hash, e.created_at,
                           s.artifact_sha256, s.artifact_uri,
                           s.effective_from AS source_effective_from,
                           s.effective_to AS source_effective_to,
                           m.mapping_kind, m.provision_citation,
                           m.rationale AS mapping_rationale,
                           m.rule_id AS mapping_rule_id
                      FROM public.legal_rule_release_events e
                      LEFT JOIN public.legal_sources s ON s.id = e.source_id
                      LEFT JOIN public.legal_rule_source_mappings m ON m.id = e.mapping_id
                     ORDER BY e.sequence_no
                    """
                )
            )
        ).mappings().all()
        if not _release_event_chain_is_valid(list(events)):
            return frozenset()
        events_by_hash = {str(event["event_hash"]): event for event in events}
        latest_owner_event_by_rule_and_scope = {
            (str(event["rule_id"]), str(event["release_scope"])): event
            for event in events
            if event["event_type"] in ("PRODUCT_OWNER_APPROVED", "PRODUCT_OWNER_REVOKED")
        }
        approved: set[str] = set()
        candidate_counts: dict[str, int] = {}
        for row in rows:
            rule_id = str(row["historical_rule_id"] or "")
            candidate_counts[rule_id] = candidate_counts.get(rule_id, 0) + 1
        for row in rows:
            rule_id = str(row["historical_rule_id"] or "")
            if (
                candidate_counts.get(rule_id) != 1
                or not rule_id
                or row["source_namespace"] != "NLC_ENGINE_REGISTRY_V2"
                or row["obligation_key"] != f"BD:NLC_ENGINE_REGISTRY_V2:{rule_id}"
                or row["identity_status"] != "ACTIVE"
                or row["jurisdiction"] != "BD"
                or row["resolution_status"] != "RESOLVED"
                or row["approval_state"] != "APPROVED"
            ):
                continue
            if row["effective_to"] is not None and row["effective_to"] <= row["effective_from"]:
                continue
            evidence = row["approval_evidence"]
            owner = evidence.get("product_owner_disposition") if isinstance(evidence, dict) else {}
            event_hash = str(owner.get("event_hash") or "") if isinstance(owner, dict) else ""
            event = events_by_hash.get(event_hash)
            if event is not latest_owner_event_by_rule_and_scope.get((rule_id, "SCORING")):
                continue
            legal_review = (
                evidence.get("qualified_legal_review")
                if isinstance(evidence, dict) else {}
            )
            credential_record_id = (
                str(legal_review.get("reviewer_credential_record_id") or "")
                if isinstance(legal_review, dict) else ""
            )
            try:
                reviewer_id = str(legal_review.get("reviewer_id") or "")
                enrolment_number = str(legal_review.get("enrolment_number") or "")
                credential_sha256 = str(legal_review.get("reviewer_credential_sha256") or "")
                reviewed_at = date.fromisoformat(str(legal_review.get("reviewed_at") or "")[:10])
                trusted_reviewer_record = (
                    await session.execute(
                        text(
                            """
                            SELECT *
                              FROM public.nlc_get_trusted_legal_reviewer_credential(
                                  CAST(:record_id AS uuid),
                                  CAST(:reviewer_id AS uuid),
                                  :enrolment_number,
                                  :credential_sha256,
                                  CAST(:reviewed_at AS date),
                                  CAST(:effective_date AS date)
                              )
                            """
                        ),
                        {
                            "record_id": credential_record_id,
                            "reviewer_id": reviewer_id,
                            "enrolment_number": enrolment_number,
                            "credential_sha256": credential_sha256,
                            "reviewed_at": reviewed_at,
                            "effective_date": effective_date,
                        },
                    )
                ).mappings().one_or_none()
            except (TypeError, ValueError):
                trusted_reviewer_record = None
            if not _valid_legal_approval_evidence(
                evidence,
                rule_id=rule_id,
                revision=row,
                event=event,
                trusted_reviewer_record=trusted_reviewer_record,
                effective_date=effective_date,
            ):
                continue
            approved.add(rule_id)
        from canonical_architecture.rjsc_scope import is_rjsc_rule_in_scope
        return frozenset(rule_id for rule_id in approved if is_rjsc_rule_in_scope(rule_id))
    except Exception:
        # Permission, RLS, schema, malformed-row or connectivity failures are
        # authorization failures. The engine receives an empty set and remains
        # fail-closed; no exception path can fall back to process-local approval.
        return frozenset()
