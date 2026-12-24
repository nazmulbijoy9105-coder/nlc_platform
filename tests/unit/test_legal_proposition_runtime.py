import pytest

from app.services.legal_proposition_runtime import load_runtime_legal_propositions
from canonical_architecture.legal_proposition import proposition_authorization_status
from canonical_architecture.legal_proposition import (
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
            "mapping_id": "MAP-AGM-001",
            "provision_citation": "Synthetic s.1",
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
            "approved_rule_id": "AGM-001",
            "approved_by": "reviewer-1",
            "approved_mapping_id": "MAP-AGM-001",
            "approved_provision_citation": "Synthetic s.1",
            "approved_source_sha256": "a" * 64,
            "approved_effective_from": "1994-12-01",
            "approved_effective_to_exclusive": None,
            "approved_temporal_versions": [{
                "version_id": "v1",
                "source_record_id": "source-2",
                "source_sha256": "c" * 64,
                "effective_from": "1994-12-01",
                "effective_to_exclusive": None,
            }],
            "approval_reference": "legal-approval:AGM-001:revision-2",
            "approved_at": "2026-12-01T00:00:00+00:00",
            "amendment_chain_status": "COMPLETE",
            "rationale": "Synthetic test fixture.",
            "expires_at": "2099-12-31T23:59:59+00:00",
        },
        "temporal_versions": [{
            "version_id": "v1",
            "source_record_id": "source-2",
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
    def __init__(self, rows, scalar="2s"):
        self._rows = rows
        self._scalar = scalar

    def scalar_one(self):
        return self._scalar

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _Session:
    def __init__(self, rows, auth_results=None, lock_result=True):
        self.rows = rows
        self.sql = None
        self.statements = []

    async def execute(self, statement):
        self.sql = str(statement)
        self.statements.append(self.sql)
        self.auth_results = list(auth_results or [])
        self.lock_result = lock_result
        self.sql = []
        self.params = []

    async def execute(self, statement, params=None):
        sql = str(statement)
        self.sql.append(sql)
        self.params.append(params)
        if "nlc_is_legal_source_artifact_authenticated" in sql:
            value = self.auth_results.pop(0) if self.auth_results else True
            return _Result([], scalar=value)
        if "current_setting('lock_timeout')" in sql:
            return _Result([], scalar="2s")
        if "nlc_lock_runtime_legal_propositions" in sql:
            return _Result([], scalar=self.lock_result)
        return _Result(self.rows)


@pytest.mark.asyncio
async def test_latest_database_candidate_overrides_candidate_registry_and_blocks_fallback():
    session = _Session([{
        "proposition": _persisted_row(validation_state="CANDIDATE"),
        "reviewer_qualification_verified": False,
        "source_artifacts_verified": False,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert "nlc_lock_runtime_legal_propositions" in session.statements[0]
    assert "nlc_get_runtime_legal_propositions" in session.statements[1]
    assert "nlc_lock_runtime_legal_propositions" in session.sql[0]
    assert "nlc_get_runtime_legal_propositions" in session.sql[1]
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
    gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=reviewer_ids,
        proposition_registry=registry,
        require_persisted=True,
    )
    assert gate["authorized"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("reviewer_verified", [True, False])
async def test_runtime_gate_accepts_qualified_internal_reviewer_without_external_signoff(
    reviewer_verified,
):
    row = _persisted_row()
    reviewer_id = "internal-practitioner-test-only"
    row["adjudication"]["reviewer_id"] = reviewer_id
    session = _Session([{
        "proposition": row,
        "reviewer_qualification_verified": reviewer_verified,
        "source_artifacts_verified": True,
    }])

    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    gate = proposition_authorization_status(
        row["rule_id"],
        qualified_legal_reviewer_ids=reviewer_ids,
        proposition_registry=registry,
        require_persisted=True,
    )

    assert reviewer_ids == (frozenset({reviewer_id}) if reviewer_verified else frozenset())
    assert gate["authorized"] is reviewer_verified


@pytest.mark.asyncio
async def test_invalid_latest_persisted_row_is_absent_not_replaced_by_candidate():
    row = _persisted_row()
    row["revision"] = "not-an-integer"
    session = _Session([{
        "proposition": row,
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert "AGM-001" not in registry
    assert registry == {}
    assert reviewer_ids == frozenset()


@pytest.mark.asyncio
async def test_empty_persisted_register_returns_no_candidate_propositions():
    session = _Session([])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert registry == {}
    assert reviewer_ids == frozenset()


@pytest.mark.asyncio
async def test_empty_explicit_persisted_registry_does_not_fall_back_to_candidates():
    gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=frozenset(),
        proposition_registry={},
        require_persisted=True,
    )
    assert gate["authorized"] is False
    assert gate["status"] == "MISSING_PROPOSITION"
    missing_snapshot_gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=frozenset(),
        proposition_registry=None,
        require_persisted=True,
    )
    assert missing_snapshot_gate["authorized"] is False
    assert missing_snapshot_gate["reason"] == "PERSISTED_PROPOSITION_MISSING"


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
    ("expiry", "revoked_at"),
    [
        ("2000-01-01T00:00:00+00:00", None),
        ("2099-12-31T23:59:59+00:00", "2026-12-02T00:00:00+00:00"),
    ],
    ids=["expired-approval", "revoked-approval"],
)
async def test_expired_or_revoked_persisted_approval_is_not_authorized(expiry, revoked_at):
    row = _persisted_row()
    row["adjudication"]["expires_at"] = expiry
    row["adjudication"]["revoked_at"] = revoked_at
    session = _Session([{
        "proposition": row,
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=reviewer_ids,
        proposition_registry=registry,
        require_persisted=True,
    )
    assert gate["authorized"] is False

@pytest.mark.asyncio
async def test_source_hash_match_does_not_promote_legal_authentication():
    row = _persisted_row()
    row["authority"]["authentication_status"] = "UNVERIFIED"
    session = _Session([{
        "proposition": row,
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    proposition = registry["AGM-001"]
    assert proposition.authority.authentication_status == "UNVERIFIED"
    gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=reviewer_ids,
        proposition_registry=registry,
        require_persisted=True,
    )
    assert gate["authorized"] is False

def test_empty_persisted_registry_does_not_fall_back_to_candidate_registry():
    gate = proposition_authorization_status(
        "AGM-001",
        proposition_registry={},
        require_persisted=True,
    )
    assert gate["authorized"] is False
    assert gate["status"] == "MISSING_PROPOSITION"
    assert gate["reason"] == "RULE_HAS_NO_CANONICAL_LEGAL_PROPOSITION"


@pytest.mark.asyncio
async def test_missing_or_revoked_source_authentication_blocks_persisted_approval():
    session = _Session([{
        "proposition": _persisted_row(),
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }], auth_results=[True, False])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    proposition = registry["AGM-001"]
    assert proposition.adjudication["_runtime_source_artifacts_verified"] is False
    assert reviewer_ids == frozenset({"reviewer-1"})
    gate = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=reviewer_ids,
        proposition_registry=registry,
        require_persisted=True,
    )
    assert gate["authorized"] is False
    assert len([sql for sql in session.sql if "nlc_is_legal_source_artifact_authenticated" in sql]) == 2
    auth_params = [
        params for sql, params in zip(session.sql, session.params)
        if "nlc_is_legal_source_artifact_authenticated" in sql
    ]
    assert all(
        params["source_creator_id"] == "00000000-0000-0000-0000-000000000001"
        and params["legal_reviewer_id"] == "reviewer-1"
        and params["qualification_verifier_id"] == "verifier-1"
        for params in auth_params
    )


@pytest.mark.asyncio
async def test_current_source_authentication_is_required_for_every_temporal_artifact():
    session = _Session([{
        "proposition": _persisted_row(),
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }], auth_results=[True, True])
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert registry["AGM-001"].adjudication["_runtime_source_artifacts_verified"] is True
    assert reviewer_ids == frozenset({"reviewer-1"})
    assert len([sql for sql in session.sql if "nlc_is_legal_source_artifact_authenticated" in sql]) == 2


@pytest.mark.asyncio
async def test_empty_database_snapshot_returns_no_candidate_propositions():
    registry, reviewer_ids = await load_runtime_legal_propositions(_Session([]))
    assert registry == {}
    assert reviewer_ids == frozenset()


@pytest.mark.asyncio
async def test_lock_timeout_returns_empty_persisted_snapshot_without_querying_propositions():
    session = _Session([{
        "proposition": _persisted_row(),
        "reviewer_qualification_verified": True,
        "source_artifacts_verified": True,
    }], lock_result=False)
    registry, reviewer_ids = await load_runtime_legal_propositions(session)
    assert registry == {}
    assert reviewer_ids == frozenset()
    assert any("nlc_lock_runtime_legal_propositions" in sql for sql in session.sql)
    assert not any("nlc_get_runtime_legal_propositions" in sql for sql in session.sql)
