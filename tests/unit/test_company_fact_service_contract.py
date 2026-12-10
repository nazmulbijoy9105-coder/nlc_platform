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


def test_fact_tip_resolution_preserves_verified_court_order_until_successor_is_verified():
    from types import SimpleNamespace
    from uuid import uuid4
    from app.compliance.fact_provenance import resolve_company_fact_tips
    verified_id, successor_id = uuid4(), uuid4()
    verified = SimpleNamespace(id=verified_id, fact_key="agm_court_order_evidence", supersedes_fact_id=None, verification_status="VERIFIED")
    successor = SimpleNamespace(id=successor_id, fact_key="agm_court_order_evidence", supersedes_fact_id=verified_id, verification_status="UNVERIFIED")
    assert resolve_company_fact_tips([verified, successor])["agm_court_order_evidence"] is verified


def test_fact_tip_resolution_rejects_branched_profile_history():
    import pytest
    from types import SimpleNamespace
    from uuid import uuid4
    from app.compliance.fact_provenance import resolve_company_fact_tips
    root_id = uuid4()
    root = SimpleNamespace(id=root_id, fact_key="member_count", supersedes_fact_id=None, verification_status="VERIFIED")
    left = SimpleNamespace(id=uuid4(), fact_key="member_count", supersedes_fact_id=root_id, verification_status="UNVERIFIED")
    right = SimpleNamespace(id=uuid4(), fact_key="member_count", supersedes_fact_id=root_id, verification_status="UNVERIFIED")
    with pytest.raises(ValueError, match="ambiguous"):
        resolve_company_fact_tips([root, left, right], profile_field_names={"member_count"})


def test_compliance_and_rescue_use_the_same_fact_tip_resolver():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    assert "resolve_company_fact_tips(" in (root / "app/services/compliance_service.py").read_text()
    assert "resolve_company_fact_tips(" in (root / "app/api/rescue.py").read_text()


def test_document_fact_ingestion_rechecks_and_locks_source_after_company_lock():
    import inspect
    from app.services.company_fact_service import CompanyFactService
    source = inspect.getsource(CompanyFactService.record_document_fact)
    company_lock = source.index("select(Company.id)")
    document_lock = source.index("select(Document)", company_lock)
    assert document_lock > company_lock
    assert ".with_for_update()" in source[document_lock:]
    assert "locked_document.is_active" in source
    assert "locked_document.ai_generated" in source
    assert "locked_document.created_by is None" in source
    assert "locked_document.created_at is None" in source
