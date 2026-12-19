from contextlib import asynccontextmanager

import pytest

from app.services.legal_proposition_runtime import load_runtime_legal_propositions
from canonical_architecture.legal_proposition import (
    QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
    proposition_authorization_status,
)


def _persisted_row(*, validation_state="VALIDATED"):
    return {
        "id": "00000000-0000-0000-0000-000000000010",
        "rule_id": "AGM-001",
        "revision": 2,
        "schema_version": "1.0",
        "proposition_text": "Synthetic test proposition; not Bangladesh law.",
        "validation_state": validation_state,
        "authority": {
            "jurisdiction": "BD",
            "instrument_title": "Synthetic source",
            "citation": "Synthetic s.1",
            "official_uri": "https://example.test/source",
            "source_record_ids": ["source-1"],
            "source_sha256": "a" * 64,
            "authentication_status": "VERIFIED_PRIMARY_SOURCE",
        },
        "applicability": {"mapping_status": "RESOLVED", "company_classes": ["PRIVATE"]},
        "conditions": [{"fact_key": "agm_held", "status": "ADJUDICATED"}],
        "dependencies": [],
        "dependency_mapping_status": "RESOLVED",
        "temporal": {
            "publication_date": "1994-01-01",
            "commencement_date": "1994-12-01",
            "effective_from": "1994-12-01",
            "effective_to_exclusive": None,
            "interval_status": "RESOLVED",
            "rationale": "Synthetic fixture.",
        },
        "exceptions": [{"fact_key": "court_order", "status": "ADJUDICATED"}],
        "interpretive_uncertainty": [],
        "uncertainty_assessment_status": "RESOLVED",
        "evidence_links": [],
        "contradictory_evidence": [],
        "contradiction_assessment_status": "ASSESSED",
        "adjudication": {
            "status": "APPROVED" if validation_state == "VALIDATED" else "PENDING",
            "reviewer_id": "reviewer-1",
            "reviewer_qualification_evidence_ref": "qualification-1",
            "reviewer_qualification_verified": True,
            "reviewer_qualification_verified_by": "verifier-1",
            "reviewer_qualification_verified_at": "2026-12-01T00:00:00+00:00",
            "reviewer_qualification_source_sha256": "b" * 64,
            "amendment_chain_status": "COMPLETE",
            "rationale": "Synthetic test fixture.",
        },
        "temporal_versions": [{
            "version_id": "v1",
            "source_record_id": "source-1",
            "official_uri": "https://example.test/source",
            "source_sha256": "c" * 64,
            "effective_from": "1994-12-01",
            "effective_to_exclusive": None,
            "transitional_status": "RESOLVED",
            "legal_effect_status": "CONFIRMED_APPLIES",
            "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
        }],
        "event_date_mapping": {
            "status": "RESOLVED",
            "candidate_fact_keys": ["last_agm_date"],
            "selected_fact_key": "last_agm_date",
        },
        "required_fact_keys": ["last_agm_date"],
        "required_evidence_roles": [],
        "created_by": "00000000-0000-0000-0000-000000000001",
        "created_at": "2026-12-01T00:00:00+00:00",
    }


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _Session:
    def __init__(self, rows, *, fail_on=None):
        self.rows = rows
        self.fail_on = fail_on
        self.calls = []
        self.in_savepoint = False

    @asynccontextmanager
    async def begin_nested(self):
        self.calls.append("begin")
        self.in_savepoint = True
        try:
            yield
        except Exception:
            self.calls.append("rollback to savepoint")
            raise
        else:
            self.calls.append("release savepoint")
        finally:
            self.in_savepoint = False

    async def execute(self, statement):
        assert self.in_savepoint
        statement = str(statement)
        self.calls.append(statement)
        if self.fail_on is not None and self.fail_on in statement:
            raise RuntimeError("database function unavailable")
        return _Result(self.rows)


@pytest.mark.asyncio
async def test_latest_database_candidate_overrides_candidate_registry_and_blocks_fallback():
    session = _Session([{
        "proposition": _persisted_row(validation_state="CANDIDATE"),
        "reviewer_qualification_verified": False,
        "source_artifacts_verified": False,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert session.calls[0] == "begin"
    assert session.calls[1] == "SELECT public.nlc_lock_runtime_legal_propositions()"
    assert "FROM public.nlc_get_runtime_legal_propositions()" in session.calls[2]
    assert session.calls[3:] == ["release savepoint"]
    assert registry["AGM-001"].revision == 2
    assert registry["AGM-001"].validation_state == "CANDIDATE"
    assert reviewer_ids == frozenset()


@pytest.mark.asyncio
async def test_verified_persisted_revision_carries_database_proof_markers():
    session = _Session([{
        "proposition": _persisted_row(),
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    proposition = registry["AGM-001"]
    assert proposition.revision == 2
    assert proposition.adjudication["_runtime_persisted"] is True
    assert proposition.adjudication["_runtime_latest_revision"] is True
    assert proposition.adjudication["_runtime_reviewer_qualification_verified"] is True
    assert proposition.adjudication["_runtime_source_artifacts_verified"] is True
    assert reviewer_ids == frozenset({"reviewer-1"})


@pytest.mark.asyncio
async def test_invalid_latest_persisted_row_does_not_replace_candidate_with_approval():
    row = _persisted_row()
    row["revision"] = "not-an-integer"
    session = _Session([{
        "proposition": row,
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert registry["AGM-001"] is QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    assert reviewer_ids == frozenset()


@pytest.mark.asyncio
async def test_persisted_contradictory_evidence_survives_loader_and_blocks_authorization():
    row = _persisted_row()
    row["contradictory_evidence"] = [{
        "evidence_id": "cross-reference-conflict",
        "evidence_kind": "STATUTORY_CROSS_REFERENCE_CONFLICT",
        "source_reference": "https://example.test/conflict",
        "source_date": None,
        "issuer": "Synthetic issuer",
        "verification_status": "VERIFIED",
        "polarity": "CONTRADICTS",
        "notes": "Synthetic conflict fixture.",
    }]
    session = _Session([{
        "proposition": row,
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    proposition = registry["AGM-001"]
    assert proposition.contradictory_evidence[0].polarity == "CONTRADICTS"
    gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=reviewer_ids,
        proposition_registry=registry,
        require_persisted=True,
    )
    assert gate["authorized"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fail_on, expect_authorization_read",
    [("nlc_lock_runtime_legal_propositions", False),
     ("nlc_get_runtime_legal_propositions", True)],
)
async def test_database_failure_rolls_back_savepoint_and_exposes_no_approvals(
    fail_on, expect_authorization_read,
):
    session = _Session([{
        "proposition": _persisted_row(),
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }], fail_on=fail_on)

    with pytest.raises(RuntimeError, match="database function unavailable"):
        await load_runtime_legal_propositions(session)

    assert session.calls[-1] == "rollback to savepoint"
    assert any("nlc_get_runtime_legal_propositions" in call
               for call in session.calls) is expect_authorization_read
