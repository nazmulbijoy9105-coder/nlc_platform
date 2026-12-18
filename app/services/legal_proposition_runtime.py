"""Load legally approved propositions from PostgreSQL for each evaluation.

The in-process registry is a candidate catalogue only. This loader overlays
only the latest persisted revision per rule and annotates the independent
reviewer/source checks returned by the restricted database function.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from canonical_architecture.legal_proposition import (
    AuthorityReference,
    EvidenceLink,
    QualifiedLegalProposition,
    TemporalQualification,
    QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
)


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _evidence_link(value: dict[str, Any]) -> EvidenceLink:
    return EvidenceLink(
        evidence_id=str(value.get("evidence_id") or value.get("id") or ""),
        evidence_kind=str(value.get("evidence_kind") or value.get("kind") or ""),
        source_reference=value.get("source_reference"),
        source_date=_as_date(value.get("source_date")),
        issuer=value.get("issuer"),
        verification_status=str(value.get("verification_status") or "UNVERIFIED"),
        polarity=str(
            value.get("polarity")
            if value.get("polarity") in {"SUPPORTS", "CONTRADICTS", "CONTEXT"}
            else "CONTEXT"
        ),  # type: ignore[arg-type]
        notes=str(value.get("notes") or ""),
    )


def _build_proposition(
    row: dict[str, Any],
    *,
    reviewer_verified: bool,
    source_verified: bool,
) -> QualifiedLegalProposition:
    authority_data = row.get("authority") or {}
    temporal_data = row.get("temporal") or {}
    adjudication = dict(row.get("adjudication") or {})
    adjudication.update({
        "_runtime_persisted": True,
        "_runtime_latest_revision": True,
        "_runtime_reviewer_qualification_verified": reviewer_verified,
        "_runtime_source_artifacts_verified": source_verified,
    })
    authority = AuthorityReference(
        jurisdiction=str(authority_data.get("jurisdiction") or "BD"),
        instrument_title=str(authority_data.get("instrument_title") or ""),
        citation=str(authority_data.get("citation") or ""),
        official_uri=authority_data.get("official_uri"),
        source_record_ids=tuple(str(x) for x in authority_data.get("source_record_ids", [])),
        source_sha256=authority_data.get("source_sha256"),
        # A matching SHA-256 and source-record join prove byte integrity and
        # provenance only. They do not authenticate the instrument or its legal
        # authority; that status must come from the separately adjudicated record.
        authentication_status=str(
            authority_data.get("authentication_status") or "UNVERIFIED"
        ),
    )
    temporal = TemporalQualification(
        publication_date=_as_date(temporal_data.get("publication_date")),
        commencement_date=_as_date(temporal_data.get("commencement_date")),
        effective_from=_as_date(temporal_data.get("effective_from")),
        effective_to_exclusive=_as_date(temporal_data.get("effective_to_exclusive")),
        interval_status=str(temporal_data.get("interval_status") or "UNRESOLVED"),
        rationale=str(temporal_data.get("rationale") or ""),
    )
    return QualifiedLegalProposition(
        rule_id=str(row["rule_id"]),
        revision=int(row["revision"]),
        schema_version=str(row.get("schema_version") or "1.0"),
        proposition_text=row.get("proposition_text"),
        validation_state=row.get("validation_state", "REVIEW_REQUIRED"),
        authority=authority,
        applicability=row.get("applicability") or {},
        conditions=tuple(row.get("conditions") or []),
        dependencies=tuple(row.get("dependencies") or []),
        dependency_mapping_status=str(row.get("dependency_mapping_status") or "NOT_ADJUDICATED"),
        temporal=temporal,
        exceptions=tuple(row.get("exceptions") or []),
        interpretive_uncertainty=tuple(row.get("interpretive_uncertainty") or []),
        uncertainty_assessment_status=str(row.get("uncertainty_assessment_status") or "OPEN"),
        evidence_links=tuple(
            _evidence_link(item) for item in row.get("evidence_links", [])
        ),
        contradictory_evidence=tuple(
            _evidence_link(item) for item in row.get("contradictory_evidence", [])
        ),
        contradiction_assessment_status=str(row.get("contradiction_assessment_status") or "NOT_ASSESSED"),
        adjudication=adjudication,
        scoring_release_eligible=False,
        temporal_versions=tuple(row.get("temporal_versions") or []),
        event_date_mapping=row.get("event_date_mapping") or {},
        required_fact_keys=tuple(str(x) for x in row.get("required_fact_keys", [])),
        required_evidence_roles=tuple(str(x) for x in row.get("required_evidence_roles", [])),
    )


async def acquire_runtime_legal_proposition_snapshot(session: AsyncSession) -> None:
    """Acquire the transaction-wide barrier and mark this process as compatible.

    This must run outside the proposition-query SAVEPOINT. If the subsequent
    read fails, rolling back that SAVEPOINT must not release the barrier or
    erase the compatibility marker before the fail-closed evaluation is stored.
    """
    await session.execute(text("SET LOCAL lock_timeout = '5s'"))
    await session.execute(
        text("SELECT public.nlc_lock_runtime_legal_propositions()")
    )
    await session.execute(text("SET LOCAL lock_timeout = '0'"))


async def _source_authentication_is_current(
    session: AsyncSession, payload: dict[str, Any]
) -> bool:
    """Require separately recorded, current source authentication for every artifact.

    Proposition JSON labels and byte hashes are not trusted as authentication.
    A latest append-only database record must authenticate the exact source/hash,
    and its authenticator must differ from the source creator, legal reviewer
    and reviewer-qualification verifier.
    """
    authority = payload.get("authority") or {}
    adjudication = payload.get("adjudication") or {}
    pairs: set[tuple[str, str]] = set()
    authority_hash = str(authority.get("source_sha256") or "").lower()
    for source_ref in authority.get("source_record_ids") or []:
        if source_ref and authority_hash:
            pairs.add((str(source_ref), authority_hash))
    for version in payload.get("temporal_versions") or []:
        if not isinstance(version, dict):
            return False
        source_ref = str(version.get("source_record_id") or "")
        digest = str(version.get("source_sha256") or "").lower()
        if not source_ref or not digest:
            return False
        pairs.add((source_ref, digest))
    if not pairs:
        return False

    blocked_actor_ids = {
        "source_creator_id": str(payload.get("created_by") or ""),
        "legal_reviewer_id": str(adjudication.get("reviewer_id") or ""),
        "qualification_verifier_id": str(
            adjudication.get("reviewer_qualification_verified_by") or ""
        ),
    }
    for source_ref, digest in sorted(pairs):
        result = await session.execute(
            text(
                "SELECT count(DISTINCT ls.id) "
                "FROM public.legal_sources AS ls "
                "JOIN LATERAL ("
                " SELECT sa.authentication_status, sa.authenticated_by "
                " FROM public.legal_source_authentications AS sa "
                " WHERE sa.source_id = ls.id "
                "   AND lower(sa.artifact_sha256) = lower(:digest) "
                " ORDER BY sa.created_at DESC, sa.id DESC LIMIT 1"
                ") AS latest_auth ON TRUE "
                "WHERE (ls.id::text = :source_ref OR ls.source_key = :source_ref) "
                "  AND lower(coalesce(ls.artifact_sha256, '')) = lower(:digest) "
                "  AND latest_auth.authentication_status IN "
                "      ('VERIFIED_PRIMARY_SOURCE', 'AUTHENTICATED') "
                "  AND latest_auth.authenticated_by::text <> :source_creator_id "
                "  AND latest_auth.authenticated_by::text <> :legal_reviewer_id "
                "  AND latest_auth.authenticated_by::text <> :qualification_verifier_id"
            ),
            {
                "source_ref": source_ref,
                "digest": digest,
                **blocked_actor_ids,
            },
        )
        if result.scalar_one() != 1:
            return False
    return True


async def load_runtime_legal_propositions(
    session: AsyncSession,
    *,
    lock_acquired: bool = False,
) -> tuple[dict[str, QualifiedLegalProposition], frozenset[str]]:
    """Return latest DB revisions over candidate defaults and verified reviewers.

    The database function deliberately returns the latest revision even when
    it is a candidate/review-required revision. Thus a later unapproved revision
    blocks an older approved revision instead of silently falling back to it.
    """
    registry = dict(QUALIFIED_LEGAL_PROPOSITION_REGISTRY)
    reviewer_ids: set[str] = set()
    # Compliance evaluation acquires this barrier before entering its
    # SAVEPOINT so a failed proposition SELECT cannot release the compatibility
    # marker or permit a stale pre-upgrade writer to commit.
    if not lock_acquired:
        await acquire_runtime_legal_proposition_snapshot(session)
    result = await session.execute(
        text(
            "SELECT proposition, reviewer_qualification_verified, "
            "source_artifacts_verified "
            "FROM public.nlc_get_runtime_legal_propositions()"
        )
    )
    for row in result.mappings().all():
        payload = row["proposition"]
        if not isinstance(payload, dict):
            continue
        rule_id = str(payload.get("rule_id") or "")
        if rule_id not in registry:
            continue
        reviewer_verified = row["reviewer_qualification_verified"] is True
        source_verified = (
            row["source_artifacts_verified"] is True
            and await _source_authentication_is_current(session, payload)
        )
        try:
            proposition = _build_proposition(
                payload,
                reviewer_verified=reviewer_verified,
                source_verified=source_verified,
            )
        except (KeyError, TypeError, ValueError):
            # A malformed latest revision is not allowed to fall back to an
            # older approved record. The candidate default remains unauthorized.
            continue
        registry[rule_id] = proposition
        if reviewer_verified and proposition.adjudication.get("reviewer_id"):
            reviewer_ids.add(str(proposition.adjudication["reviewer_id"]))
    return registry, frozenset(reviewer_ids)
