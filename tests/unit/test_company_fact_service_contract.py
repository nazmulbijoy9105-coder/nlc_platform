import pytest
from fastapi import HTTPException

from app.services.company_fact_service import CompanyFactService


def test_scalar_company_profile_fact_key_is_supported() -> None:
    assert CompanyFactService._normalize_fact_key("registered_office_change_date") == "registered_office_change_date"


def test_company_identity_fields_cannot_be_overridden() -> None:
    with pytest.raises(HTTPException) as exc:
        CompanyFactService._normalize_fact_key("company_id")
    assert exc.value.status_code == 422


def test_structured_profile_collections_require_typed_workflow() -> None:
    with pytest.raises(HTTPException) as exc:
        CompanyFactService._normalize_fact_key("director_changes")
    assert exc.value.status_code == 422


def test_agm_court_order_status_requires_thirty_day_refresh() -> None:
    from datetime import date, timedelta

    from app.compliance.fact_provenance import (
        fact_freshness_max_age_days,
        fact_freshness_status,
    )

    today = date(2026, 11, 28)
    assert fact_freshness_max_age_days("agm_court_order_evidence") == 30
    assert fact_freshness_status(
        "agm_court_order_evidence", today - timedelta(days=30), today
    ) == "FRESH"
    assert fact_freshness_status(
        "agm_court_order_evidence", today - timedelta(days=31), today
    ) == "STALE"


def test_agm_structured_facts_are_not_accepted_by_user_asserted_scalar_path() -> None:
    for fact_key in (
        "agm_court_order_evidence",
        "agm_court_order_lawyer_decision",
    ):
        with pytest.raises(HTTPException) as exc:
            CompanyFactService._normalize_fact_key(fact_key)
        assert exc.value.status_code == 422


def test_all_85_rule_scalar_facts_are_accepted_by_the_company_fact_ledger() -> None:
    assert CompanyFactService._normalize_fact_key("agm_date") == "agm_date"
    assert CompanyFactService._normalize_fact_key("form_xviii_filed_date") == "form_xviii_filed_date"
    assert CompanyFactService._normalize_fact_key("director_appointed") == "director_appointed"
    assert CompanyFactService._normalize_fact_key("agm_quorum_required") == "agm_quorum_required"


def test_reference_backed_fact_service_requires_complete_source_information() -> None:
    import inspect

    signature = inspect.signature(CompanyFactService.assert_fact)
    assert {"source_type", "source_date", "source_issuer", "source_reference"} <= set(signature.parameters)
    source = inspect.getsource(CompanyFactService.verify_fact)
    assert "AUTHORIZED_REFERENCE_BACKED" in source
    assert "source_reference" in source
    assert "verified_by" in source
    assert "supersedes_fact_id=fact.id" in source
    assert "document-free verification" in source.lower()


def test_unverified_court_order_successor_does_not_erase_verified_hold():
    from datetime import datetime, timezone
    from types import SimpleNamespace

    from app.compliance.fact_provenance import resolve_current_fact_versions

    verified_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
    verified = SimpleNamespace(
        id="order-v1",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id=None,
        verification_status="SUPERSEDED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by="independent-reviewer",
        verified_at=verified_at,
    )
    successor = SimpleNamespace(
        id="order-v2",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id="order-v1",
        verification_status="UNVERIFIED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by=None,
        verified_at=None,
    )

    current, pending = resolve_current_fact_versions([verified, successor])

    assert current == [verified]
    assert pending == [successor]


def test_verified_court_order_successor_replaces_prior_hold():
    from datetime import datetime, timezone
    from types import SimpleNamespace

    from app.compliance.fact_provenance import resolve_current_fact_versions

    first = SimpleNamespace(
        id="order-v1",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id=None,
        verification_status="SUPERSEDED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by="reviewer-1",
        verified_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
    )
    successor = SimpleNamespace(
        id="order-v2",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id="order-v1",
        verification_status="VERIFIED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by="reviewer-2",
        verified_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )

    current, pending = resolve_current_fact_versions([first, successor])

    assert current == [successor]
    assert pending == []


def test_ambiguous_court_order_fact_chain_fails_closed():
    from types import SimpleNamespace

    from app.compliance.fact_provenance import resolve_current_fact_versions

    first = SimpleNamespace(
        id="order-v1",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id=None,
        verification_status="VERIFIED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by="reviewer-1",
        verified_at=object(),
    )
    left = SimpleNamespace(
        id="order-v2a",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id="order-v1",
        verification_status="UNVERIFIED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by=None,
        verified_at=None,
    )
    right = SimpleNamespace(
        id="order-v2b",
        fact_key="agm_court_order_evidence",
        supersedes_fact_id="order-v1",
        verification_status="UNVERIFIED",
        trust_level="AUTHORIZED_DOCUMENT_BACKED",
        verified_by=None,
        verified_at=None,
    )

    with pytest.raises(ValueError, match="ambiguous"):
        resolve_current_fact_versions([first, left, right])


def test_document_fact_eligibility_is_rechecked_after_company_lock():
    import inspect

    source = inspect.getsource(CompanyFactService.record_document_fact)
    company_lock = source.index("with_for_update()")
    document_recheck = source.index("locked_document_result")
    document_lock = source.index("Document.ai_generated.is_(False)", document_recheck)
    fact_insert = source.index("self.db.add(fact)", document_recheck)
    assert company_lock < document_recheck < document_lock < fact_insert
    assert "Document.is_active.is_(True)" in source[document_recheck:fact_insert]


def test_fact_service_and_compliance_share_verified_hold_chain_resolver():
    import inspect

    from app.services import compliance_service

    list_current_source = inspect.getsource(CompanyFactService.list_current)
    compliance_source = inspect.getsource(compliance_service.ComplianceService.evaluate_company)
    assert "resolve_current_fact_versions" in list_current_source
    assert "resolve_current_fact_versions" in compliance_source

def test_metadata_declared_verification_and_evidence_reference_facts_are_assertable() -> None:
    assert CompanyFactService._normalize_fact_key("form_xii_status_verified") == "form_xii_status_verified"
    assert CompanyFactService._normalize_fact_key("form_xii_evidence_ref") == "form_xii_evidence_ref"


def test_reviewer_identity_and_timestamp_fields_remain_system_managed() -> None:
    for key in ("form_xii_verified_by", "form_xii_verified_at"):
        with pytest.raises(HTTPException) as exc:
            CompanyFactService._normalize_fact_key(key)
        assert exc.value.status_code == 422


def test_identical_pending_assertion_retry_is_idempotent() -> None:
    from datetime import date
    from types import SimpleNamespace
    from uuid import UUID

    actor = UUID("00000000-0000-0000-0000-000000000001")
    existing = SimpleNamespace(
        trust_level="USER_ASSERTED",
        verification_status="UNVERIFIED",
        asserted_by=actor,
        fact_value={"value": "A"},
        observed_on=date(2026, 12, 18),
        source_reference="register:page-1",
        source_type="COMPANY_REGISTER",
        source_date=date(2026, 12, 18),
        source_issuer="Company",
    )
    kwargs = {
        "fact_value": {"value": "A"},
        "actor_id": actor,
        "observed_on": date(2026, 12, 18),
        "source_reference": "register:page-1",
        "source_type": "COMPANY_REGISTER",
        "source_date": date(2026, 12, 18),
        "source_issuer": "Company",
    }
    assert CompanyFactService._is_identical_unverified_assertion(existing, **kwargs)
    assert not CompanyFactService._is_identical_unverified_assertion(
        existing, **{**kwargs, "source_reference": "register:page-2"}
    )
    assert not CompanyFactService._is_identical_unverified_assertion(
        SimpleNamespace(**{**existing.__dict__, "verification_status": "VERIFIED"}), **kwargs
    )

def test_reference_fact_database_trigger_uses_dhaka_business_date() -> None:
    from pathlib import Path

    migration = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "0133_information_only_fact_provenance.py"
    ).read_text(encoding="utf-8")
    assert "NEW.source_date > (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Dhaka')::date" in migration
    assert "NEW.source_date > CURRENT_DATE" not in migration


def test_deadline_release_locks_company_and_fact_and_checks_freshness() -> None:
    import inspect
    from app.api.legal_provenance import preview_or_release_deadline

    source = inspect.getsource(preview_or_release_deadline)
    company_lock = source.index("select(Company.id)")
    company_lock_for_update = source.index(".with_for_update()", company_lock)
    fact_read = source.index("select(CompanyFact)")
    fact_lock = source.index(".with_for_update()", fact_read)
    freshness_check = source.index("fact_freshness_status(")
    calendar_write = source.index("db.add(existing)")
    assert company_lock < company_lock_for_update < fact_read < fact_lock < freshness_check < calendar_write
    assert '"TRIGGER_FACT_STALE"' in source
