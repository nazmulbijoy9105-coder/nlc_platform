"""RJSC Form Service — manages statutory form filings"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select

from app.models.company import Company
from app.models.documents import Document
from app.models.enums import CompanyType, DocumentType
from app.models.rjsc_forms import RJSC_FORMS_REFERENCE, RJSCFormFiling
from app.services.base import BaseService


class RJSCFormService(BaseService[RJSCFormFiling]):
    model = RJSCFormFiling

    async def require_private_limited_company(self, company_id: str) -> Company:
        """Enforce the RJSC product boundary at the service layer."""
        try:
            company_uuid = uuid.UUID(str(company_id))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("A valid company ID is required for RJSC filing workflows.") from exc
        result = await self.db.execute(
            select(Company).where(Company.id == company_uuid).limit(1)
        )
        company = result.scalar_one_or_none()
        if company is None:
            raise ValueError("Company not found.")
        company_type = getattr(company.company_type, "value", company.company_type)
        if company_type != CompanyType.PRIVATE_LIMITED.value:
            raise ValueError("RJSC filing workflows are restricted to PRIVATE_LIMITED companies.")
        return company

    async def get_forms_for_company(self, company_id: str) -> list[RJSCFormFiling]:
        """Get all RJSC form filings for a supported private-limited company."""
        await self.require_private_limited_company(company_id)
        result = await self.db.execute(
            select(RJSCFormFiling)
            .where(RJSCFormFiling.company_id == company_id)
            .order_by(RJSCFormFiling.form_code)
        )
        return list(result.scalars().all())

    async def get_pending_forms(self, company_id: str) -> list[RJSCFormFiling]:
        """Get tasks awaiting filing or verification for a private-limited company."""
        await self.require_private_limited_company(company_id)
        result = await self.db.execute(
            select(RJSCFormFiling)
            .where(
                RJSCFormFiling.company_id == company_id,
                RJSCFormFiling.filing_status.in_(["PENDING", "REPORTED_FILED"]),
            )
            .order_by(RJSCFormFiling.due_date)
        )
        return list(result.scalars().all())

    async def get_overdue_forms(self, company_id: str) -> list[RJSCFormFiling]:
        """Get overdue tasks only where an established due date is present."""
        await self.require_private_limited_company(company_id)
        today = date.today()
        result = await self.db.execute(
            select(RJSCFormFiling)
            .where(
                RJSCFormFiling.company_id == company_id,
                RJSCFormFiling.filing_status.in_(["OVERDUE", "PENDING"]),
                RJSCFormFiling.due_date < today,
            )
            .order_by(RJSCFormFiling.due_date)
        )
        return list(result.scalars().all())

    async def create_form_filing(
        self,
        company_id: str,
        form_code: str,
        due_date: date | None = None,
        financial_year: str | None = None,
    ) -> RJSCFormFiling:
        """Create a filing task without accepting caller-authoritative deadlines."""
        if due_date is not None:
            raise ValueError("Caller-supplied due dates are not accepted; a deadline requires a verified triggering event and approved deadline definition.")
        await self.require_private_limited_company(company_id)
        form_ref = next((f for f in RJSC_FORMS_REFERENCE if f["form_code"] == form_code), None)
        if not form_ref:
            raise ValueError(f"Unknown form code: {form_code}")

        filing = RJSCFormFiling(
            id=str(uuid.uuid4()),
            company_id=company_id,
            form_code=form_ref["form_code"],
            form_number=form_ref["form_number"],
            form_name=form_ref["form_name"],
            section_reference=(
                f'{form_ref["section"]} (form reference); statutory deadline: '
                f'{form_ref["statutory_deadline_section"]}'
                if form_ref.get("statutory_deadline_section")
                else form_ref["section"]
            ),
            related_rule_id=form_ref["rule_id"],
            filing_status="PENDING",
            # No deadline is assigned until a verified triggering event and
            # approved deadline definition are bound by a dedicated workflow.
            due_date=None,
            financial_year=financial_year,
        )
        self.db.add(filing)
        await self.db.flush()
        return filing

    async def mark_filed(
        self,
        form_id: str,
        filed_date: date,
        rjsc_receipt_number: str | None = None,
        filed_by: str | None = None,
        notes: str | None = None,
    ) -> RJSCFormFiling | None:
        """Record a user-reported filing; this does not verify RJSC filing."""
        try:
            filing_uuid = uuid.UUID(str(form_id))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("A valid filing ID is required.") from exc
        filing = await self.get_by_id(filing_uuid)
        if not filing:
            return None
        await self.require_private_limited_company(str(filing.company_id))
        if filed_date > date.today():
            raise ValueError("A reported RJSC filing date cannot be in the future.")
        if filing.filing_status == "REPORTED_FILED":
            raise ValueError("A reported filing is immutable; create an audited correction instead.")
        if filing.filing_status not in {"PENDING", "OVERDUE"}:
            raise ValueError("Only pending or overdue filings can be reported.")
        filing.filing_status = "REPORTED_FILED"
        filing.filed_date = filed_date
        filing.rjsc_receipt_number = rjsc_receipt_number
        filing.filed_by = filed_by
        if notes:
            filing.notes = notes
        self.db.add(filing)
        await self.db.flush()
        return filing

    async def verify_filed(
        self,
        form_id: str,
        evidence_document_id: str,
        verified_by: str,
    ) -> RJSCFormFiling | None:
        """Promote a user report only after a same-company receipt is reviewed."""
        try:
            filing_uuid = uuid.UUID(str(form_id))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("A valid filing ID is required.") from exc
        try:
            document_uuid = uuid.UUID(str(evidence_document_id))
            reviewer_uuid = uuid.UUID(str(verified_by))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("Valid evidence document and reviewer IDs are required.") from exc

        # Serialize competing verification attempts. populate_existing ensures
        # a waiter re-reads the committed row after acquiring the lock rather
        # than reusing an earlier identity-map snapshot.
        filing_result = await self.db.execute(
            select(RJSCFormFiling)
            .where(RJSCFormFiling.id == filing_uuid)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        filing = filing_result.scalar_one_or_none()
        if filing is None:
            return None
        await self.require_private_limited_company(str(filing.company_id))
        if filing.filing_status != "REPORTED_FILED":
            raise ValueError("Only REPORTED_FILED records can be verified.")

        if filing.filed_by is None:
            raise ValueError("A recorded reporter identity is required before independent verification.")
        try:
            reporter_uuid = uuid.UUID(str(filing.filed_by))
            company_uuid = uuid.UUID(str(filing.company_id))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("The filing reporter and company identities must be valid UUIDs.") from exc
        if reporter_uuid == reviewer_uuid:
            raise ValueError("The filing reporter cannot independently verify the same filing.")

        document_result = await self.db.execute(
            select(Document).where(
                Document.id == document_uuid,
                Document.company_id == company_uuid,
                Document.is_active.is_(True),
            ).with_for_update(read=True).limit(1)
        )
        document = document_result.scalar_one_or_none()
        if document is None:
            raise ValueError("Filing evidence document was not found for this company.")
        document_type = getattr(document.document_type, "value", document.document_type)
        checksum = document.checksum_sha256 or ""
        if (
            document_type != DocumentType.STATUTORY_NOTICE.value
            or not document.s3_key
            or not document.file_size_bytes
            or document.file_size_bytes <= 0
            or not re.fullmatch(r"[0-9a-fA-F]{64}", checksum)
            or document.ai_generated is not False
            or document.human_approved is not True
            or document.approved_by is None
            or document.approved_at is None
        ):
            raise ValueError(
                "Evidence must be an active, human-approved STATUTORY_NOTICE document "
                "with stored bytes and a valid SHA-256 checksum."
            )

        if uuid.UUID(str(document.approved_by)) == reporter_uuid:
            raise ValueError("The filing reporter cannot approve the evidence used to verify the filing.")
        if uuid.UUID(str(document.approved_by)) == reviewer_uuid:
            raise ValueError("The evidence approver cannot independently verify the same filing.")
        if filing.filed_date is not None and document.approved_at.date() < filing.filed_date:
            raise ValueError("Filing evidence must be approved on or after the reported filing date.")
        if document.approved_at.date() > date.today():
            raise ValueError("Filing evidence cannot have a future approval date.")

        filing.filing_status = "VERIFIED_FILED"
        filing.filing_evidence_document_id = document_uuid
        filing.filing_evidence_sha256 = checksum.lower()
        filing.filing_verified_at = datetime.now(timezone.utc)
        filing.filing_verified_by = reviewer_uuid
        self.db.add(filing)
        await self.db.flush()
        return filing

    async def initialize_forms_for_new_company(
        self,
        company_id: str,
        incorporation_date: date,
    ) -> list[RJSCFormFiling]:
        """Create initial tasks only for a supported private-limited company."""
        await self.require_private_limited_company(company_id)
        # The incorporation date is not the trigger for most RJSC filings:
        # Form IX runs from each director's appointment; Form XII runs from
        # appointment/change; Schedule X runs from the relevant AGM; and share,
        # charge and resolution forms each have their own event. Create records
        # without due dates until the corresponding verified event is supplied.
        filings = []
        for form_ref in RJSC_FORMS_REFERENCE:
            filing = await self.create_form_filing(
                company_id=company_id,
                form_code=form_ref["form_code"],  # type: ignore
                due_date=None,
            )
            filings.append(filing)
        return filings

    async def update_overdue_status(self, company_id: str) -> int:
        """Update only supported-company tasks with an established due date."""
        await self.require_private_limited_company(company_id)
        today = date.today()
        result = await self.db.execute(
            select(RJSCFormFiling)
            .where(
                RJSCFormFiling.company_id == company_id,
                RJSCFormFiling.filing_status == "PENDING",
                RJSCFormFiling.due_date < today,
            )
        )
        overdue_forms = result.scalars().all()
        for form in overdue_forms:
            form.filing_status = "OVERDUE"
            self.db.add(form)
        await self.db.flush()
        return len(overdue_forms)
