"""Executable contracts for structured legal rule traceability."""
from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api import legal_traceability as api
from app.api.legal_traceability import (
    AmendmentCreate,
    ApplicabilityCondition,
    ExceptionCondition,
    ProvisionCreate,
    add_provision_amendment,
    create_rule_provision,
    get_rule_traceability,
    router,
)


def _valid_provision(**overrides):
    payload = {
        "rule_id": "AGM-001",
        "source_id": uuid4(),
        "mapping_role": "PRIMARY_BASIS",
        "legal_proposition": "The company must hold its annual general meeting within the statutory period.",
        "section_number": "81",
        "subsection_number": "1",
        "exact_text": "A general meeting of every company shall be held once at least in every calendar year.",
        "language": "en",
        "effective_from": date(1994, 9, 12),
        "applicability_conditions": [{
            "fact_key": "company_is_active",
            "operator": "EQ",
            "expected_value": True,
            "rationale": "The company must be active during the relevant period.",
        }],
        "exceptions": [],
    }
    payload.update(overrides)
    return payload


def test_provision_requires_exact_locator_and_exact_text():
    provision = ProvisionCreate(**_valid_provision())
    assert provision.section_number == "81"
    assert provision.legal_proposition
    assert provision.exact_text

    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(section_number=None, subsection_number=None))

    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(exact_text=""))


def test_provision_effective_interval_is_half_open_and_validated():
    ProvisionCreate(**_valid_provision(
        effective_from=date(1994, 9, 12),
        effective_to=date(2020, 1, 1),
    ))
    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(
            effective_from=date(2020, 1, 1),
            effective_to=date(1994, 9, 12),
        ))
    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(
            effective_from=None,
            effective_to=date(2020, 1, 1),
        ))
    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(
            effective_from=date(2020, 1, 1),
            effective_to=date(2020, 1, 1),
        ))


def test_provision_cannot_self_assign_legal_approval():
    provision = ProvisionCreate(**_valid_provision())
    assert "legal_status" not in provision.model_fields
    assert "verified" not in provision.model_fields


def test_amendment_preserves_unknown_commencement_and_effective_dates():
    amendment = AmendmentCreate(
        amendment_source_id=uuid4(),
        amendment_type="SUBSTITUTED",
        amendment_citation="Companies (Amendment) Act, 2020, section 4",
        previous_text="Previous statutory wording.",
        amended_text="Replacement statutory wording.",
    )
    assert amendment.commencement_date is None
    assert amendment.effective_from is None


def test_amendment_rejects_inverted_and_zero_width_effective_intervals():
    with pytest.raises(ValidationError):
        AmendmentCreate(
            amendment_source_id=uuid4(),
            amendment_type="SUBSTITUTED",
            amendment_citation="Companies (Amendment) Act, 2020, section 4",
            effective_from=date(2021, 1, 1),
            effective_to=date(2020, 1, 1),
        )
    with pytest.raises(ValidationError):
        AmendmentCreate(
            amendment_source_id=uuid4(),
            amendment_type="SUBSTITUTED",
            amendment_citation="Companies (Amendment) Act, 2020, section 4",
            effective_from=date(2021, 1, 1),
            effective_to=date(2021, 1, 1),
        )


def test_predicate_expected_value_must_match_operator():
    with pytest.raises(ValidationError):
        ApplicabilityCondition(
            fact_key="member_count",
            operator="GT",
            expected_value=None,
            rationale="More than two members must be present.",
        )
    with pytest.raises(ValidationError):
        ApplicabilityCondition(
            fact_key="company_class",
            operator="IN",
            expected_value="PRIVATE_LIMITED",
            rationale="The duty applies to listed issuers only.",
        )
    with pytest.raises(ValidationError):
        ApplicabilityCondition(
            fact_key="audited",
            operator="EXISTS",
            expected_value=True,
            rationale="An audited statement must exist.",
        )
    with pytest.raises(ValidationError):
        ExceptionCondition(
            fact_key="company_class",
            operator="NOT_IN",
            expected_value="PUBLIC",
            effect="EXEMPT",
            rationale="Public issuers are exempt from this duty.",
        )
    assert ApplicabilityCondition(
        fact_key="member_count",
        operator="GT",
        expected_value=2,
        rationale="More than two members must be present.",
    )
    assert ApplicabilityCondition(
        fact_key="company_class",
        operator="IN",
        expected_value=["PRIVATE_LIMITED", "PUBLIC"],
        rationale="The duty applies to these company classes.",
    )
    assert ApplicabilityCondition(
        fact_key="audited",
        operator="NOT_EXISTS",
        expected_value=None,
        rationale="No audited statement exists.",
    )


def test_traceability_migration_is_linear_after_current_head_and_append_only():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    migration = (
        root / "alembic" / "versions" / "0129_legal_rule_traceability.py"
    ).read_text(encoding="utf-8")
    assert 'revision = "0129_legal_rule_traceability"' in migration
    assert 'down_revision = "0128_agm001_calendar_month_definition"' in migration
    assert "FORCE ROW LEVEL SECURITY" in migration
    assert "nlc_current_user_is_super_admin()" in migration
    assert "BEFORE UPDATE OR DELETE" in migration
    assert "RULE_PROVISION_MAPPED" in migration
    assert "PROVISION_AMENDMENT_RECORDED" in migration
    assert "nlc_validate_legal_rule_provision_identity" in migration
    assert "superseded provision must belong to the same canonical identity" in migration


def test_traceability_hardening_migration_enforces_review_contract():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    migration = (
        root / "alembic" / "versions" / "0151_legal_traceability_hardening.py"
    ).read_text(encoding="utf-8")
    assert 'revision = "0151_legal_traceability_hardening"' in migration
    assert 'down_revision = "0150_rescue_evaluation_lineage"' in migration
    # An end date requires a start date on both tables.
    assert "effective_to IS NULL OR (effective_from IS NOT NULL" in migration
    assert "AND effective_to > effective_from)" in migration
    assert migration.count("effective_to IS NULL OR (effective_from IS NOT NULL") == 2
    # Locators must contain non-whitespace text.
    assert "length(btrim(section_number)) > 0" in migration
    # Provisions are created UNRESOLVED only.
    assert "legal_status = 'UNRESOLVED'" in migration
    # JSONB evidence columns must be arrays.
    assert "jsonb_typeof(applicability_conditions) = 'array'" in migration
    assert "jsonb_typeof(exceptions) = 'array'" in migration
    assert "jsonb_typeof(transitional_provisions) = 'array'" in migration
    assert "jsonb_typeof(savings_provisions) = 'array'" in migration
    # Amendment text and digest are a pair.
    assert "(amended_text IS NULL) = (amended_text_sha256 IS NULL)" in migration
    # Digests are computed by the database, not trusted from any writer.
    assert "nlc_compute_legal_provision_text_hash" in migration
    assert "nlc_compute_legal_amendment_text_hash" in migration
    assert "encode(sha256(convert_to(NEW.exact_text, 'UTF8')), 'hex')" in migration
    assert "encode(sha256(convert_to(NEW.amended_text, 'UTF8')), 'hex')" in migration
    # TRUNCATE cannot erase append-only evidence, and nlc_app_role is
    # re-granted only SELECT+INSERT after a full revoke.
    assert migration.count("BEFORE TRUNCATE ON") == 2
    assert "REVOKE ALL PRIVILEGES ON TABLE public.legal_rule_provisions," in migration
    assert "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role" in migration
    assert "GRANT SELECT, INSERT ON TABLE public.legal_rule_provisions," in migration
    assert "public.legal_provision_amendments TO nlc_app_role" in migration
    # Stable chronology and idempotency keys exist for deterministic reads and
    # retry-safe writes.
    assert "GENERATED ALWAYS AS IDENTITY" in migration
    assert "idempotency_key_sha256" in migration
    for index_name in (
        "ix_legal_rule_provisions_sequence",
        "ix_legal_provision_amendments_sequence",
        "ix_legal_rule_provisions_idempotency",
        "ix_legal_provision_amendments_idempotency",
    ):
        assert index_name in migration


def test_traceability_write_routes_are_super_admin_only():
    write_paths = {
        "/legal-traceability/provisions",
        "/legal-traceability/provisions/{provision_id}/amendments",
    }
    for route in router.routes:
        if getattr(route, "path", None) in write_paths:
            assert route.dependant.dependencies
            assert any(
                getattr(dependency.call, "__name__", "") == "role_checker"
                or "require_roles" in getattr(dependency.call, "__qualname__", "")
                for dependency in route.dependant.dependencies
            )


def test_rule_traceability_read_route_requires_authenticated_user():
    from app.core.dependencies import get_current_user

    route = next(
        item for item in router.routes
        if getattr(item, "path", None) == "/legal-traceability/rules/{rule_id}"
    )
    assert get_current_user in {
        dependency.call for dependency in route.dependant.dependencies
    }



class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.value


class _FakeSession:
    def __init__(self, results):
        self.results = list(results)
        self.added = []

    async def execute(self, statement):
        return self.results.pop(0)

    def add(self, value):
        self.added.append(value)

    async def flush(self):
        return None


@pytest.mark.asyncio
async def test_create_rule_provision_persists_hash_and_unresolved_status(monkeypatch):
    identity = SimpleNamespace(id=uuid4())
    rule = SimpleNamespace(rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="BD",
        version_label="companies-act-base",
        artifact_sha256=None,
        artifact_uri=None,
    )
    db = _FakeSession([
        _ScalarResult(identity),
        _ScalarResult(rule),
        _ScalarResult(source),
        _ScalarResult(None),
    ])
    event = SimpleNamespace(id=uuid4(), event_hash="e" * 64)

    async def append_event(*args, **kwargs):
        assert kwargs["event_type"] == "RULE_PROVISION_MAPPED"
        assert kwargs["metadata"]["legal_status"] == "UNRESOLVED"
        return event

    monkeypatch.setattr(api, "_append_event", append_event)
    body = ProvisionCreate(**_valid_provision())
    result = await create_rule_provision(body, db, SimpleNamespace(id=uuid4()))

    assert result["legal_status"] == "UNRESOLVED"
    assert result["idempotent_replay"] is False
    assert result["legal_approval_created"] is False
    assert result["source_evidence_state"] == "OFFICIAL_REFERENCE_ONLY"
    assert len(db.added) == 1
    assert db.added[0].canonical_rule_identity_id == identity.id
    assert db.added[0].exact_text_sha256 == result["exact_text_sha256"]
    assert db.added[0].idempotency_key_sha256


@pytest.mark.asyncio
async def test_create_rule_provision_rejects_non_bd_source():
    identity = SimpleNamespace(id=uuid4())
    rule = SimpleNamespace(rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="SG",
        version_label="foreign-instrument",
        artifact_sha256=None,
        artifact_uri=None,
    )
    db = _FakeSession([
        _ScalarResult(identity),
        _ScalarResult(rule),
        _ScalarResult(source),
    ])
    body = ProvisionCreate(**_valid_provision(source_id=source.id))

    with pytest.raises(HTTPException) as exc_info:
        await create_rule_provision(body, db, SimpleNamespace(id=uuid4()))

    assert exc_info.value.status_code == 422
    assert "jurisdiction" in exc_info.value.detail
    assert db.added == []


@pytest.mark.asyncio
async def test_create_rule_provision_retry_replays_original_result(monkeypatch):
    identity = SimpleNamespace(id=uuid4())
    rule = SimpleNamespace(rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="BD",
        version_label="companies-act-base",
        artifact_sha256=None,
        artifact_uri=None,
    )
    existing_provision = SimpleNamespace(
        id=uuid4(),
        rule_id="AGM-001",
        source_id=source.id,
        exact_text_sha256="e" * 64,
        legal_status="UNRESOLVED",
    )
    original_event = SimpleNamespace(id=uuid4(), event_hash="f" * 64)
    db = _FakeSession([
        _ScalarResult(identity),
        _ScalarResult(rule),
        _ScalarResult(source),
        _ScalarResult(existing_provision),
        _ScalarResult(original_event),
    ])
    body = ProvisionCreate(**_valid_provision(source_id=source.id))

    result = await create_rule_provision(body, db, SimpleNamespace(id=uuid4()))

    assert result["idempotent_replay"] is True
    assert result["provision_id"] == str(existing_provision.id)
    assert result["event_id"] == str(original_event.id)
    assert result["event_hash"] == original_event.event_hash
    assert result["legal_approval_created"] is False
    assert db.added == []


@pytest.mark.asyncio
async def test_create_rule_provision_replay_without_event_is_rejected():
    identity = SimpleNamespace(id=uuid4())
    rule = SimpleNamespace(rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="BD",
        version_label="companies-act-base",
        artifact_sha256=None,
        artifact_uri=None,
    )
    existing_provision = SimpleNamespace(
        id=uuid4(),
        rule_id="AGM-001",
        source_id=source.id,
        exact_text_sha256="e" * 64,
        legal_status="UNRESOLVED",
    )
    db = _FakeSession([
        _ScalarResult(identity),
        _ScalarResult(rule),
        _ScalarResult(source),
        _ScalarResult(existing_provision),
        _ScalarResult(None),
    ])
    body = ProvisionCreate(**_valid_provision(source_id=source.id))

    with pytest.raises(HTTPException) as exc_info:
        await create_rule_provision(body, db, SimpleNamespace(id=uuid4()))

    assert exc_info.value.status_code == 409
    assert db.added == []


@pytest.mark.asyncio
async def test_add_amendment_keeps_unknown_effective_date_and_hashes_text(monkeypatch):
    provision = SimpleNamespace(id=uuid4(), rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="BD",
        artifact_sha256="a" * 64,
        artifact_uri="https://storage.example.test/act.pdf",
    )
    db = _FakeSession([
        _ScalarResult(provision),
        _ScalarResult(source),
        _ScalarResult(None),
    ])
    event = SimpleNamespace(id=uuid4(), event_hash="f" * 64)

    async def append_event(*args, **kwargs):
        assert kwargs["event_type"] == "PROVISION_AMENDMENT_RECORDED"
        assert kwargs["metadata"]["effective_from"] is None
        return event

    monkeypatch.setattr(api, "_append_event", append_event)
    body = AmendmentCreate(
        amendment_source_id=source.id,
        amendment_type="SUBSTITUTED",
        amendment_citation="Companies (Amendment) Act, 2020, section 4",
        amended_text="Replacement provision wording.",
    )
    result = await add_provision_amendment(provision.id, body, db, SimpleNamespace(id=uuid4()))

    assert result["effective_from"] is None
    assert result["idempotent_replay"] is False
    assert result["source_evidence_state"] == "ARTIFACT_HASH_RECORDED_NOT_INDEPENDENTLY_VALIDATED"
    assert db.added[0].amended_text_sha256
    assert len(db.added[0].amended_text_sha256) == 64
    assert db.added[0].idempotency_key_sha256


@pytest.mark.asyncio
async def test_add_provision_amendment_rejects_non_bd_source():
    provision = SimpleNamespace(id=uuid4(), rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="GB",
        artifact_sha256=None,
        artifact_uri=None,
    )
    db = _FakeSession([_ScalarResult(provision), _ScalarResult(source)])
    body = AmendmentCreate(
        amendment_source_id=source.id,
        amendment_type="SUBSTITUTED",
        amendment_citation="Foreign Companies (Amendment) Act, section 4",
        amended_text="Foreign wording.",
    )

    with pytest.raises(HTTPException) as exc_info:
        await add_provision_amendment(provision.id, body, db, SimpleNamespace(id=uuid4()))

    assert exc_info.value.status_code == 422
    assert db.added == []


@pytest.mark.asyncio
async def test_add_provision_amendment_retry_replays_original_result(monkeypatch):
    provision = SimpleNamespace(id=uuid4(), rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        jurisdiction="BD",
        artifact_sha256="a" * 64,
        artifact_uri="https://storage.example.test/act.pdf",
    )
    existing_amendment = SimpleNamespace(
        id=uuid4(),
        provision_id=provision.id,
        amendment_type="SUBSTITUTED",
        effective_from=None,
    )
    original_event = SimpleNamespace(id=uuid4(), event_hash="b" * 64)
    db = _FakeSession([
        _ScalarResult(provision),
        _ScalarResult(source),
        _ScalarResult(existing_amendment),
        _ScalarResult(original_event),
    ])
    body = AmendmentCreate(
        amendment_source_id=source.id,
        amendment_type="SUBSTITUTED",
        amendment_citation="Companies (Amendment) Act, 2020, section 4",
        amended_text="Replacement provision wording.",
    )

    result = await add_provision_amendment(provision.id, body, db, SimpleNamespace(id=uuid4()))

    assert result["idempotent_replay"] is True
    assert result["amendment_id"] == str(existing_amendment.id)
    assert result["event_id"] == str(original_event.id)
    assert db.added == []


@pytest.mark.asyncio
async def test_get_rule_traceability_returns_provision_amendment_and_source_evidence():
    identity_id = uuid4()
    provision_id = uuid4()
    amendment_id = uuid4()
    base_source_id = uuid4()
    amendment_source_id = uuid4()
    provision = SimpleNamespace(
        id=provision_id,
        rule_id="AGM-001",
        source_id=base_source_id,
        mapping_role="PRIMARY_BASIS",
        legal_proposition="Annual general meeting must be held within the statutory period.",
        section_number="81",
        subsection_number="1",
        clause_number=None,
        rule_number=None,
        schedule_name=None,
        paragraph_number=None,
        exact_text="Exact statutory wording.",
        language="en",
        source_locator="Official Gazette, page 12",
        exact_text_sha256="b" * 64,
        effective_from=date(1994, 9, 12),
        effective_to=None,
        applicability_conditions=[{"fact_key": "company_is_active", "operator": "EQ", "expected_value": True}],
        exceptions=[],
        legal_status="UNRESOLVED",
        supersedes_provision_id=None,
    )
    amendment = SimpleNamespace(
        id=amendment_id,
        provision_id=provision_id,
        amendment_source_id=amendment_source_id,
        amendment_type="SUBSTITUTED",
        amendment_citation="Amendment Act, section 4",
        publication_date=date(2020, 1, 1),
        commencement_date=None,
        effective_from=None,
        effective_to=None,
        previous_text="Old wording.",
        amended_text="New wording.",
        amended_text_sha256="c" * 64,
        transitional_provisions=[],
        savings_provisions=[],
        source_locator="Gazette page 2",
    )
    base_source = SimpleNamespace(
        id=base_source_id,
        source_key="BD-CA-1994",
        citation="Act XVIII of 1994",
        created_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        instrument_title="Companies Act, 1994",
        instrument_type="ACT",
        issuing_authority="Government of Bangladesh",
        version_label="base-text",
        official_url="https://bdlaws.minlaw.gov.bd/act-print-788.html",
        publication_date=date(1994, 9, 12),
        effective_from=date(1994, 9, 12),
        effective_to=None,
        artifact_sha256=None,
        artifact_uri=None,
    )
    amendment_source = SimpleNamespace(
        id=amendment_source_id,
        source_key="BD-CA-AMEND-2020",
        citation="Amendment Act, 2020",
        created_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        instrument_title="Companies (Amendment) Act, 2020",
        instrument_type="ACT",
        issuing_authority="Government of Bangladesh",
        version_label="amendment-2020",
        official_url="https://bdlaws.minlaw.gov.bd/act-print-1308.html",
        artifact_sha256="d" * 64,
        artifact_uri="https://storage.example.test/amendment.pdf",
    )
    db = _FakeSession([
        _ScalarResult(SimpleNamespace(id=identity_id)),
        _ScalarResult([provision]),
        _ScalarResult([amendment]),
        _ScalarResult([base_source, amendment_source]),
    ])

    result = await get_rule_traceability("AGM-001", db, SimpleNamespace(id=uuid4()))

    assert result["canonical_identity_id"] == str(identity_id)
    assert result["provision_count"] == 1
    row = result["provisions"][0]
    assert row["exact_locator"]["section"] == "81"
    assert row["amendment_history_state"] == "RECORDED"
    assert row["amendments"][0]["commencement_date"] is None
    assert row["instrument"]["source_evidence_state"] == "OFFICIAL_REFERENCE_ONLY"
    assert row["applicability_state"] == "DECLARED_NOT_EXECUTED"
