"""Executable contracts for structured legal rule traceability."""
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api import legal_traceability as api
from app.api.legal_traceability import (
    AmendmentCreate,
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


def test_amendment_rejects_inverted_effective_interval():
    with pytest.raises(ValidationError):
        AmendmentCreate(
            amendment_source_id=uuid4(),
            amendment_type="SUBSTITUTED",
            amendment_citation="Companies (Amendment) Act, 2020, section 4",
            effective_from=date(2021, 1, 1),
            effective_to=date(2020, 1, 1),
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
        version_label="companies-act-base",
        artifact_sha256=None,
        artifact_uri=None,
    )
    db = _FakeSession([
        _ScalarResult(identity),
        _ScalarResult(rule),
        _ScalarResult(source),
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
    assert result["legal_approval_created"] is False
    assert result["source_evidence_state"] == "OFFICIAL_REFERENCE_ONLY"
    assert len(db.added) == 1
    assert db.added[0].canonical_rule_identity_id == identity.id
    assert db.added[0].exact_text_sha256 == result["exact_text_sha256"]


@pytest.mark.asyncio
async def test_add_amendment_keeps_unknown_effective_date_and_hashes_text(monkeypatch):
    provision = SimpleNamespace(id=uuid4(), rule_id="AGM-001")
    source = SimpleNamespace(
        id=uuid4(),
        artifact_sha256="a" * 64,
        artifact_uri="https://storage.example.test/act.pdf",
    )
    db = _FakeSession([_ScalarResult(provision), _ScalarResult(source)])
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
    assert result["source_evidence_state"] == "ARTIFACT_HASH_RECORDED_NOT_INDEPENDENTLY_VALIDATED"
    assert db.added[0].amended_text_sha256
    assert len(db.added[0].amended_text_sha256) == 64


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


def test_identity_guard_function_uses_valid_postgresql_dollar_quoting():
    root = Path(__file__).resolve().parents[2]
    migration = (root / "alembic/versions/0129_legal_rule_traceability.py").read_text(
        encoding="utf-8"
    )
    assert "AS $function$" in migration
    assert migration.count("$function$") == 2


def test_legal_rule_version_guard_accepts_controlled_pair_or_direct_database_owner():
    root = Path(__file__).resolve().parents[2]
    migration = (root / "alembic/versions/0084_install_legal_rule_version_guard.py").read_text(
        encoding="utf-8"
    )
    assert "session_user = 'nlc_migration_user'" in migration
    assert "current_user = 'nlc_migration_owner'" in migration
    assert "pg_has_role(session_user, 'nlc_migration_owner', 'SET')" in migration
    assert "migration_principal_is_trusted" in migration
    assert "if not migration_principal_is_trusted:" in migration
    assert "migration_role_is_controlled" not in migration
    assert "pg_has_role(session_user, 'pg_database_owner', 'USAGE')" in migration
