"""RJSC Forms tests."""

import asyncio
import uuid
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

class TestRJSCForms:
    def test_form_reference_has_all_forms(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        assert len(RJSC_FORMS_REFERENCE) == 15

    def test_form_reference_includes_key_forms(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        codes = [f["form_code"] for f in RJSC_FORMS_REFERENCE]
        assert "FORM_XII" in codes
        assert "FORM_XV" in codes
        assert "FORM_117" in codes
        assert "FORM_VIII" in codes
        assert "FORM_XVIII" in codes
        assert "FORM_XIX" in codes
        assert "FORM_XXVIII" in codes
        assert "FORM_X" in codes
        assert "FORM_23B" in codes

    def test_form_viii_is_special_resolution_not_charge_creation(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        form = next(f for f in RJSC_FORMS_REFERENCE if f["form_code"] == "FORM_VIII")
        assert form["section"] == "Section 88(1)"
        assert form["deadline_days"] == 15

    def test_charge_forms_have_distinct_legal_functions(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        forms = {f["form_code"]: f for f in RJSC_FORMS_REFERENCE}
        assert forms["FORM_XVIII"]["section"] == "Section 159(1)"
        assert forms["FORM_XIX"]["section"] == "Section 167(3)"
        assert forms["FORM_XXVIII"]["section"] == "Section 172"

    def test_each_form_has_rule_mapping_or_is_explicitly_reference_only(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        reference_only = {"FORM_I", "FORM_X", "FORM_XIX", "FORM_23B"}
        for form in RJSC_FORMS_REFERENCE:
            if form["form_code"] in reference_only:
                assert form.get("rule_id") is None
            else:
                assert form.get("rule_id"), f"Form {form['form_code']} missing rule_id"


    def test_incorporation_forms_match_rjsc_official_requirements(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        forms = {f["form_code"]: f for f in RJSC_FORMS_REFERENCE}
        assert forms["FORM_I"]["section"] == "Section 25"
        assert forms["FORM_X"]["section"] == "Section 92"
        assert forms["FORM_X"]["rule_id"] is None

    def test_form_23b_is_separate_from_company_first_auditor_appointment(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        form = next(f for f in RJSC_FORMS_REFERENCE if f["form_code"] == "FORM_23B")
        assert form["section"] == "Section 210(2)"
        assert form["rule_id"] is None
        assert form["deadline_days"] is None

    def test_each_form_has_section_reference(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        for form in RJSC_FORMS_REFERENCE:
            assert form.get("section"), f"Form {form['form_code']} missing section"

    def test_model_has_correct_tablename(self):
        from app.models.rjsc_forms import RJSCFormFiling
        assert RJSCFormFiling.__tablename__ == "rjsc_form_filings"

    def test_model_has_required_fields(self):
        from app.models.rjsc_forms import RJSCFormFiling
        cols = {c.name for c in RJSCFormFiling.__table__.columns}
        assert "company_id" in cols
        assert "form_code" in cols
        assert "filing_status" in cols

    def test_deadline_days_present(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
        for form in RJSC_FORMS_REFERENCE:
            assert "deadline_days" in form

    def test_form_ix_separates_statutory_deadline_from_rjsc_form_cross_reference(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE

        form = next(f for f in RJSC_FORMS_REFERENCE if f["form_code"] == "FORM_IX")
        assert form["section"].startswith("Section 92")
        assert "statutory_deadline_section" not in form
        assert form["deadline_anchor"] == "UNRESOLVED_PENDING_SOURCE_AUTHENTICATION"
        assert form["deadline_days"] is None

    def test_new_company_initialization_does_not_guess_event_deadlines(self):
        from app.services.rjsc_form_service import RJSCFormService

        db = Mock()
        db.flush = AsyncMock()
        db.add = Mock()
        from app.models.enums import CompanyType
        db.execute = AsyncMock(return_value=Mock(
            scalar_one_or_none=Mock(return_value=Mock(company_type=CompanyType.PRIVATE_LIMITED))
        ))
        service = RJSCFormService(db)
        filings = asyncio.run(
            service.initialize_forms_for_new_company(
                company_id=str(uuid.uuid4()),
                incorporation_date=date(2026, 1, 1),
            )
        )
        form_ix = next(f for f in filings if f.form_code == "FORM_IX")
        form_xii = next(f for f in filings if f.form_code == "FORM_XII")
        assert form_ix.due_date is None
        assert form_xii.due_date is None
        assert form_ix.section_reference.startswith("Section 92")
        assert "statutory deadline" not in form_ix.section_reference.lower()


    def test_form_ix_deadline_is_disabled_while_legal_anchor_is_unresolved(self):
        from app.models.rjsc_forms import RJSC_FORMS_REFERENCE

        form = next(f for f in RJSC_FORMS_REFERENCE if f["form_code"] == "FORM_IX")
        assert form["deadline_days"] is None
        assert form["deadline_anchor"] == "UNRESOLVED_PENDING_SOURCE_AUTHENTICATION"

    def test_create_form_filing_rejects_caller_supplied_due_date(self):
        from app.services.rjsc_form_service import RJSCFormService

        db = Mock()
        service = RJSCFormService(db)
        with pytest.raises(ValueError, match="Caller-supplied due dates"):
            asyncio.run(service.create_form_filing(
                company_id=str(uuid.uuid4()),
                form_code="FORM_XII",
                due_date=date(2026, 12, 1),
            ))

    def test_create_request_rejects_client_supplied_due_date(self):
        from pydantic import ValidationError
        from app.api.rjsc_forms import CreateFormFilingRequest

        with pytest.raises(ValidationError):
            CreateFormFilingRequest(
                form_code="FORM_XII",
                due_date=date(2026, 12, 1),
            )

    def test_service_rejects_one_person_company(self):
        from app.models.enums import CompanyType
        from app.services.rjsc_form_service import RJSCFormService

        db = Mock()
        db.execute = AsyncMock(return_value=Mock(
            scalar_one_or_none=Mock(return_value=Mock(company_type=CompanyType.ONE_PERSON))
        ))
        service = RJSCFormService(db)
        with pytest.raises(ValueError, match="PRIVATE_LIMITED"):
            asyncio.run(service.create_form_filing(
                company_id=str(uuid.uuid4()),
                form_code="FORM_XII",
            ))

    def test_integration_form_ix_reference_does_not_assert_a_deadline(self):
        from app.integrations.rjsc_forms_registry import RJSC_FORMS_REGISTRY

        form = RJSC_FORMS_REGISTRY["FORM_IX"]
        assert "unresolved" in form.purpose.lower()
        assert "30 days" not in form.purpose.lower()
        assert form.related_rules == ["DIR-007"]

    def test_clients_cannot_supply_filing_verification_identity_or_status(self):
        from pydantic import ValidationError
        from app.api.rjsc_forms import MarkFiledRequest, VerifyFiledRequest

        with pytest.raises(ValidationError):
            MarkFiledRequest(
                filed_date=date(2026, 12, 1),
                filing_status="VERIFIED_FILED",
                filing_verified_by=str(uuid.uuid4()),
            )
        with pytest.raises(ValidationError):
            VerifyFiledRequest(
                evidence_document_id=uuid.uuid4(),
                verified_by=str(uuid.uuid4()),
                filing_status="VERIFIED_FILED",
            )

    def test_all_rjsc_read_paths_enforce_private_limited_boundary(self):
        from app.services.rjsc_form_service import RJSCFormService

        for method_name in ("get_forms_for_company", "get_pending_forms", "get_overdue_forms", "update_overdue_status"):
            db = Mock()
            service = RJSCFormService(db)
            service.require_private_limited_company = AsyncMock(
                side_effect=ValueError("RJSC filing workflows are restricted to PRIVATE_LIMITED companies.")
            )
            with pytest.raises(ValueError, match="PRIVATE_LIMITED"):
                asyncio.run(getattr(service, method_name)(str(uuid.uuid4())))
            db.execute.assert_not_called()

    def test_mark_filed_rejects_future_filing_date(self):
        from datetime import timedelta
        from types import SimpleNamespace
        from app.services.rjsc_form_service import RJSCFormService

        db = Mock()
        service = RJSCFormService(db)
        service.get_by_id = AsyncMock(return_value=SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="PENDING",
            filed_date=None,
            filed_by=None,
            rjsc_receipt_number=None,
            notes=None,
        ))
        service.require_private_limited_company = AsyncMock(return_value=Mock())
        with pytest.raises(ValueError, match="cannot be in the future"):
            asyncio.run(service.mark_filed(
                form_id=str(uuid.uuid4()),
                filed_date=date.today() + timedelta(days=1),
                filed_by=str(uuid.uuid4()),
            ))

    def test_reporter_cannot_verify_their_own_rjsc_filing(self):
        from types import SimpleNamespace
        from app.services.rjsc_form_service import RJSCFormService

        actor = str(uuid.uuid4())
        db = Mock()
        filing = SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="REPORTED_FILED",
            filed_by=actor,
        )
        db.execute = AsyncMock(return_value=Mock(
            scalar_one_or_none=Mock(return_value=filing)
        ))
        service = RJSCFormService(db)
        service.require_private_limited_company = AsyncMock(return_value=Mock())
        with pytest.raises(ValueError, match="cannot independently verify"):
            asyncio.run(service.verify_filed(
                form_id=str(uuid.uuid4()),
                evidence_document_id=str(uuid.uuid4()),
                verified_by=actor,
            ))
        db.execute.assert_awaited_once()

    def test_reported_filing_cannot_be_re_reported_or_replace_reporter(self):
        from types import SimpleNamespace
        from app.services.rjsc_form_service import RJSCFormService

        original_reporter = str(uuid.uuid4())
        filing = SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="REPORTED_FILED",
            filed_date=date(2026, 12, 1),
            filed_by=original_reporter,
            rjsc_receipt_number="ORIGINAL-RECEIPT",
            notes=None,
        )
        service = RJSCFormService(Mock())
        service.get_by_id = AsyncMock(return_value=filing)
        service.require_private_limited_company = AsyncMock(return_value=Mock())

        with pytest.raises(ValueError, match="reported filing is immutable"):
            asyncio.run(service.mark_filed(
                form_id=str(uuid.uuid4()),
                filed_date=date(2026, 12, 2),
                rjsc_receipt_number="REPLACEMENT-RECEIPT",
                filed_by=str(uuid.uuid4()),
            ))
        assert filing.filed_by == original_reporter
        assert filing.rjsc_receipt_number == "ORIGINAL-RECEIPT"

    def test_reporter_cannot_approve_receipt_used_for_filing_verification(self):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        from app.services.rjsc_form_service import RJSCFormService

        reporter = uuid.uuid4()
        reviewer = uuid.uuid4()
        filing = SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="REPORTED_FILED",
            filed_by=str(reporter),
            filed_date=date(2026, 12, 1),
        )
        document = SimpleNamespace(
            document_type="STATUTORY_NOTICE",
            checksum_sha256="a" * 64,
            s3_key="receipts/one.pdf",
            file_size_bytes=100,
            ai_generated=False,
            human_approved=True,
            approved_by=reporter,
            approved_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )
        db = Mock()
        db.execute = AsyncMock(side_effect=[
            Mock(scalar_one_or_none=Mock(return_value=filing)),
            Mock(scalar_one_or_none=Mock(return_value=document)),
        ])
        service = RJSCFormService(db)
        service.get_by_id = AsyncMock(return_value=filing)
        service.require_private_limited_company = AsyncMock(return_value=Mock())

        with pytest.raises(ValueError, match="reporter cannot approve"):
            asyncio.run(service.verify_filed(
                form_id=str(uuid.uuid4()),
                evidence_document_id=str(uuid.uuid4()),
                verified_by=str(reviewer),
            ))

    def test_receipt_approver_cannot_also_verify_and_approval_must_not_precede_filing(self):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        from app.services.rjsc_form_service import RJSCFormService

        reviewer = uuid.uuid4()
        filing = SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="REPORTED_FILED",
            filed_by=str(uuid.uuid4()),
            filed_date=date(2026, 12, 2),
        )
        document = SimpleNamespace(
            document_type="STATUTORY_NOTICE",
            checksum_sha256="b" * 64,
            s3_key="receipts/two.pdf",
            file_size_bytes=100,
            ai_generated=False,
            human_approved=True,
            approved_by=reviewer,
            approved_at=datetime(2026, 12, 3, tzinfo=timezone.utc),
        )
        db = Mock()
        db.execute = AsyncMock(side_effect=[
            Mock(scalar_one_or_none=Mock(return_value=filing)),
            Mock(scalar_one_or_none=Mock(return_value=document)),
        ])
        service = RJSCFormService(db)
        service.get_by_id = AsyncMock(return_value=filing)
        service.require_private_limited_company = AsyncMock(return_value=Mock())

        with pytest.raises(ValueError, match="approver cannot independently verify"):
            asyncio.run(service.verify_filed(
                form_id=str(uuid.uuid4()),
                evidence_document_id=str(uuid.uuid4()),
                verified_by=str(reviewer),
            ))

        document.approved_by = uuid.uuid4()
        document.approved_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
        db.execute = AsyncMock(side_effect=[
            Mock(scalar_one_or_none=Mock(return_value=filing)),
            Mock(scalar_one_or_none=Mock(return_value=document)),
        ])
        with pytest.raises(ValueError, match="approved on or after"):
            asyncio.run(service.verify_filed(
                form_id=str(uuid.uuid4()),
                evidence_document_id=str(uuid.uuid4()),
                verified_by=str(uuid.uuid4()),
            ))

    def test_independent_approved_receipt_can_verify_the_reported_filing(self):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        from app.services.rjsc_form_service import RJSCFormService

        reporter = uuid.uuid4()
        approver = uuid.uuid4()
        reviewer = uuid.uuid4()
        filing = SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="REPORTED_FILED",
            filed_by=str(reporter),
            filed_date=date(2026, 12, 1),
            filing_evidence_document_id=None,
        )
        document_id = uuid.uuid4()
        document = SimpleNamespace(
            document_type="STATUTORY_NOTICE",
            checksum_sha256="c" * 64,
            s3_key="receipts/independent.pdf",
            file_size_bytes=100,
            ai_generated=False,
            human_approved=True,
            approved_by=approver,
            approved_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        )
        db = Mock()
        db.execute = AsyncMock(side_effect=[
            Mock(scalar_one_or_none=Mock(return_value=filing)),
            Mock(scalar_one_or_none=Mock(return_value=document)),
        ])
        db.flush = AsyncMock()
        service = RJSCFormService(db)
        service.get_by_id = AsyncMock(return_value=filing)
        service.require_private_limited_company = AsyncMock(return_value=Mock())

        result = asyncio.run(service.verify_filed(
            form_id=str(uuid.uuid4()),
            evidence_document_id=str(document_id),
            verified_by=str(reviewer),
        ))

        assert result is filing
        assert filing.filing_status == "VERIFIED_FILED"
        assert filing.filing_evidence_document_id == document_id
        assert filing.filing_verified_by == reviewer
        db.flush.assert_awaited_once()

        from sqlalchemy.dialects import postgresql
        filing_lock = db.execute.await_args_list[0].args[0]
        evidence_lock = db.execute.await_args_list[1].args[0]
        assert "FOR UPDATE" in str(filing_lock.compile(dialect=postgresql.dialect()))
        assert filing_lock.get_execution_options()["populate_existing"] is True
        assert "FOR SHARE" in str(evidence_lock.compile(dialect=postgresql.dialect()))


    def test_verification_requires_a_recorded_reporter_before_document_lookup(self):
        from types import SimpleNamespace
        from app.services.rjsc_form_service import RJSCFormService

        filing = SimpleNamespace(
            company_id=str(uuid.uuid4()),
            filing_status="REPORTED_FILED",
            filed_by=None,
            filed_date=date(2026, 12, 1),
        )
        db = Mock()
        db.execute = AsyncMock(return_value=Mock(
            scalar_one_or_none=Mock(return_value=filing)
        ))
        service = RJSCFormService(db)
        service.require_private_limited_company = AsyncMock(return_value=Mock())

        with pytest.raises(ValueError, match="reporter identity is required"):
            asyncio.run(service.verify_filed(
                form_id=str(uuid.uuid4()),
                evidence_document_id=str(uuid.uuid4()),
                verified_by=str(uuid.uuid4()),
            ))
        db.execute.assert_awaited_once()

    def test_database_migration_binds_and_freezes_verified_receipt_evidence(self):
        migration = (
            Path(__file__).resolve().parents[2]
            / "alembic"
            / "versions"
            / "0152_immutable_rjsc_filing_verification.py"
        ).read_text(encoding="utf-8")
        assert "trg_rjsc_filing_verification_integrity" in migration
        assert "trg_prevent_verified_rjsc_evidence_mutation" in migration
        assert "FOR SHARE" in migration
        assert "evidence.company_id IS DISTINCT FROM NEW.company_id" in migration
        assert "NEW.filing_evidence_sha256" in migration
        assert "NEW.filed_by IS NULL" in migration
        assert "Verified RJSC filing evidence and provenance are immutable" in migration
        assert "Reported or verified RJSC filing records cannot be deleted" in migration
        assert "nlc_current_user_id()" in migration
        assert "trg_enforce_document_human_approval_actor" in migration
        assert "Document approver must match the signed runtime actor" in migration

    def test_receipt_document_is_unique_to_one_filing_in_model_and_migration(self):
        from app.models.rjsc_forms import RJSCFormFiling

        constraints = {
            constraint.name
            for constraint in RJSCFormFiling.__table__.constraints
        }
        assert "uq_rjsc_form_filing_evidence_document" in constraints

        migration = (
            Path(__file__).resolve().parents[2]
            / "alembic"
            / "versions"
            / "0150_rjsc_filing_verification_provenance.py"
        ).read_text(encoding="utf-8")
        assert "op.create_unique_constraint(" in migration
        assert '"uq_rjsc_form_filing_evidence_document"' in migration

    def test_database_migration_enforces_private_limited_scope_and_status_provenance(self):
        migration = (
            Path(__file__).resolve().parents[2]
            / "alembic"
            / "versions"
            / "0150_rjsc_filing_verification_provenance.py"
        ).read_text(encoding="utf-8")
        assert "trg_rjsc_form_private_limited_company" in migration
        assert "trg_company_type_rjsc_filing_boundary" in migration
        assert "company_type::text IS DISTINCT FROM 'PRIVATE_LIMITED'" in migration
        assert "ck_rjsc_form_filing_status" in migration
        assert "ck_rjsc_form_verified_filing_provenance" in migration
        assert "trg_rjsc_form_report_provenance_immutable" in migration
        assert "prevent_rjsc_filing_report_rewrite" in migration
        assert "legacy_unverified_due_date = due_date" in migration
        assert "filing_status = 'REPORTED_FILED'" in migration
