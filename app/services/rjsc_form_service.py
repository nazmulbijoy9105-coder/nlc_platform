"""RJSC Form Service — manages statutory form filings"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select

from app.models.company import Company
from app.models.enums import CompanyType
from app.models.rjsc_forms import RJSC_FORMS_REFERENCE, RJSCFormFiling
from app.services.base import BaseService


class RJSCFormService(BaseService[RJSCFormFiling]):
    model = RJSCFormFiling

    async def _require_private_limited_company(self, company_id: str) -> Company:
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
        """Get all RJSC form filings for a company."""
        result = await self.db.execute(
            select(RJSCFormFiling)
            .where(RJSCFormFiling.company_id == company_id)
            .order_by(RJSCFormFiling.form_code)
        )
        return list(result.scalars().all())

    async def get_pending_forms(self, company_id: str) -> list[RJSCFormFiling]:
        """Get forms that are pending (not yet overdue or filed)."""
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
        """Get forms that are overdue (status=OVERDUE or PENDING past due_date)."""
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
        await self._require_private_limited_company(company_id)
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
        filing = await self.get_by_id(form_id)  # type: ignore
        if not filing:
            return None
        await self._require_private_limited_company(str(filing.company_id))
        filing.filing_status = "REPORTED_FILED"
        filing.filed_date = filed_date
        filing.rjsc_receipt_number = rjsc_receipt_number
        filing.filed_by = filed_by
        if notes:
            filing.notes = notes
        self.db.add(filing)
        await self.db.flush()
        return filing

    async def initialize_forms_for_new_company(
        self,
        company_id: str,
        incorporation_date: date,
    ) -> list[RJSCFormFiling]:
        """Create initial tasks only for a supported private-limited company."""
        await self._require_private_limited_company(company_id)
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
        """Update PENDING forms to OVERDUE if past due date. Returns count updated."""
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
