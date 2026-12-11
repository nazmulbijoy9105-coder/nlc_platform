from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import DBAPIError

from app.rule_engine.canonical_registry_repository import (
    _release_event_chain_is_valid,
    _valid_legal_approval_evidence,
    load_persisted_legal_approval_rule_ids,
    resolve_from_registry,
)
from app.rule_engine.canonical_identity import canonical_definition_hash


NS = "engine-build:abc123"
LEGACY = "INC-001"
CANONICAL = "00000000-0000-0000-0000-000000000001"
REVISION = "00000000-0000-0000-0000-000000000002"
DEFINITION = {"provision": "Companies Act 1994, s. 81", "obligation": "hold_agm"}


def _models():
    alias = SimpleNamespace(
        id="00000000-0000-0000-0000-000000000003",
        source_namespace=NS, historical_rule_id=LEGACY,
        canonical_rule_id=CANONICAL, resolution_status="RESOLVED",
        valid_from=date(2020, 1, 1), valid_to=None,
    )
    identity = SimpleNamespace(
        id=CANONICAL, identity_status="ACTIVE", jurisdiction="BD",
    )
    revision = SimpleNamespace(
        id=REVISION, canonical_rule_id=CANONICAL, revision_number=1,
        effective_from=date(2020, 1, 1), effective_to=None,
        definition_json=DEFINITION,
        definition_hash=canonical_definition_hash(DEFINITION),
        approval_state="REVIEW_REQUIRED",
        evaluator_name="nlc-statutory-evaluator",
        evaluator_version="2.0.0",
        evaluator_artifact_hash="a" * 64,
    )
    return alias, identity, revision


def _session_with_results(*rows):
    session = MagicMock()
    results = []
    for rowset in rows:
        result = MagicMock()
        result.scalars.return_value.all.return_value = list(rowset)
        results.append(result)
    session.execute = AsyncMock(side_effect=results)
    return session


@pytest.mark.asyncio
async def test_repository_resolves_exact_registry_rows_without_writes():
    alias, identity, revision = _models()
    session = _session_with_results([alias], [identity], [revision])

    result = await resolve_from_registry(
        session, source_namespace=NS, historical_rule_id=LEGACY,
        effective_date=date(2026, 1, 1), jurisdiction="BD",
    )

    assert result.status == "RESOLVED"
    assert result.canonical_rule_id == CANONICAL
    assert result.revision_id == REVISION
    assert result.approval_state == "REVIEW_REQUIRED"
    assert session.execute.await_count == 3
    assert not session.commit.called
    assert not session.add.called


@pytest.mark.asyncio
async def test_repository_does_not_query_identity_or_revision_when_alias_missing():
    session = _session_with_results([])

    result = await resolve_from_registry(
        session, source_namespace=NS, historical_rule_id=LEGACY,
        effective_date=date(2026, 1, 1), jurisdiction="BD",
    )

    assert result.status == "UNRESOLVED"
    assert session.execute.await_count == 1


@pytest.mark.asyncio
async def test_repository_rejects_cross_jurisdiction_identity():
    alias, identity, revision = _models()
    identity.jurisdiction = "LK"
    session = _session_with_results([alias], [identity], [revision])

    result = await resolve_from_registry(
        session, source_namespace=NS, historical_rule_id=LEGACY,
        effective_date=date(2026, 1, 1), jurisdiction="BD",
    )

    assert result.status == "JURISDICTION_MISMATCH"


@pytest.mark.asyncio
async def test_repository_treats_rls_hidden_identity_as_registry_unavailable():
    alias, _, _ = _models()
    session = _session_with_results([alias], [], [])

    result = await resolve_from_registry(
        session, source_namespace=NS, historical_rule_id=LEGACY,
        effective_date=date(2026, 1, 1), jurisdiction="BD",
    )

    assert result.status == "REGISTRY_UNAVAILABLE"
    assert session.execute.await_count == 2


@pytest.mark.asyncio
async def test_repository_fails_closed_on_database_permission_error():
    session = MagicMock()
    session.execute = AsyncMock(
        side_effect=DBAPIError("SELECT", {}, Exception("permission denied"))
    )

    result = await resolve_from_registry(
        session, source_namespace=NS, historical_rule_id=LEGACY,
        effective_date=date(2026, 1, 1), jurisdiction="BD",
    )

    assert result.status == "REGISTRY_UNAVAILABLE"
    assert "permission denied" not in result.detail


@pytest.mark.asyncio
async def test_repository_rejects_missing_jurisdiction_before_database_access():
    session = MagicMock()
    session.execute = AsyncMock()

    result = await resolve_from_registry(
        session, source_namespace=NS, historical_rule_id=LEGACY,
        effective_date=date(2026, 1, 1), jurisdiction="",
    )

    assert result.status == "INVALID_LOOKUP_KEY"
    assert not session.execute.called


@pytest.mark.asyncio
async def test_persisted_legal_approval_loader_returns_no_authorizations_for_empty_registry():
    result = MagicMock()
    result.mappings.return_value.all.return_value = []
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)

    approved = await load_persisted_legal_approval_rule_ids(
        session, effective_date=date(2026, 12, 12)
    )

    assert approved == frozenset()
    assert session.execute.await_count == 1


@pytest.mark.asyncio
async def test_persisted_legal_approval_loader_rejects_database_permission_failure():
    session = MagicMock()
    session.execute = AsyncMock(
        side_effect=DBAPIError("SELECT", {}, Exception("RLS denied"))
    )

    approved = await load_persisted_legal_approval_rule_ids(
        session, effective_date=date(2026, 12, 12)
    )

    assert approved == frozenset()
    assert session.execute.await_count == 1


def test_legal_approval_evidence_rejects_product_owner_event_without_counsel_review():
    evidence = {
        "approval_policy": "qualified_bd_legal_practitioner_plus_product_owner_disposition",
        "qualified_legal_review": {},
        "source_evidence": {},
        "product_owner_disposition": {"decision": "APPROVED"},
    }
    assert not _valid_legal_approval_evidence(
        evidence, rule_id="AGM-001", revision={}, event=None
    )


def test_release_event_chain_rejects_broken_predecessor_link():
    event = {
        "sequence_no": 4,
        "previous_event_hash": "not-the-previous-hash",
        "event_hash": "a" * 64,
    }
    assert _release_event_chain_is_valid([event]) is False


def test_self_asserted_reviewer_qualification_never_authorizes_without_trusted_registry_record():
    evidence = {
        "approval_policy": "qualified_bd_legal_practitioner_plus_product_owner_disposition",
        "qualified_legal_review": {
            "reviewer_id": "00000000-0000-4000-8000-000000000001",
            "reviewer_name": "Claimed reviewer",
            "reviewer_qualification": "Claimed advocate",
            "enrolment_number": "CLAIMED-ENROLMENT",
            "reviewed_at": "2026-12-01",
        },
    }
    assert not _valid_legal_approval_evidence(
        evidence,
        rule_id="AGM-001",
        revision={},
        event=None,
        trusted_reviewer_record_verified=False,
    )
