"""RJSC Forms API — manage statutory form filings

Endpoints:
  GET    /rjsc-forms/{company_id}          List all forms for company
  GET    /rjsc-forms/{company_id}/pending   List pending forms
  GET    /rjsc-forms/{company_id}/overdue   List overdue forms
  POST   /rjsc-forms/{company_id}           Create form filing
  PATCH  /rjsc-forms/{form_id}/filed        Record user-reported filing
  PATCH  /rjsc-forms/{form_id}/verify       Verify filed receipt evidence
  GET    /rjsc-forms/reference              Get all RJSC form types
"""
from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.entitlement import require_entitlement
from app.core.company_authorization import ensure_staff_company_scope
from app.core.dependencies import (
    get_current_user,
    get_db_for_user,
    require_company_access,
    require_roles,
)
from app.models.rjsc_forms import RJSC_FORMS_REFERENCE
from app.services.rjsc_form_service import RJSCFormService


async def _assert_rjsc_entitlement(company_id: uuid.UUID, current_user, db: AsyncSession) -> None:
    role = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role in ("SUPER_ADMIN", "ADMIN_STAFF"):
        return
    if role == "LEGAL_STAFF":
        await ensure_staff_company_scope(company_id, current_user, db)
    else:
        from sqlalchemy import select
        from app.models.company import CompanyUserAccess

        membership = await db.execute(
            select(CompanyUserAccess.company_id).where(
                CompanyUserAccess.company_id == company_id,
                CompanyUserAccess.user_id == current_user.id,
                CompanyUserAccess.is_active.is_(True),
            ).limit(1)
        )
        if membership.scalar_one_or_none() is None:
            raise HTTPException(status_code=403, detail="Active company membership is required.")
    from app.services.subscription_service import SubscriptionService

    if not await SubscriptionService(db).has_entitlement(
        company_id=company_id,
        feature_code="compliance_package",
    ):
        raise HTTPException(status_code=402, detail="This company does not have an active compliance-package entitlement.")

router = APIRouter()


class FormFilingResponse(BaseModel):
    id: str
    company_id: str
    form_code: str
    form_number: str
    form_name: str
    section_reference: str
    related_rule_id: str | None
    filing_status: str
    due_date: str | None
    filed_date: str | None
    rjsc_receipt_number: str | None
    filing_evidence_document_id: str | None = None
    filing_evidence_sha256: str | None = None
    filing_verified_at: str | None = None
    filing_verified_by: str | None = None
    notes: str | None
    financial_year: str | None


class CreateFormFilingRequest(BaseModel):
    model_config = {"extra": "forbid"}

    form_code: str
    financial_year: str | None = None


class MarkFiledRequest(BaseModel):
    model_config = {"extra": "forbid"}

    filed_date: date
    rjsc_receipt_number: str | None = None
    notes: str | None = None


class VerifyFiledRequest(BaseModel):
    model_config = {"extra": "forbid"}

    evidence_document_id: uuid.UUID


@router.get("/reference", dependencies=[Depends(require_roles("SUPER_ADMIN"))])
async def get_form_reference():
    """Get all RJSC form types with section references."""
    return {"forms": RJSC_FORMS_REFERENCE, "total": len(RJSC_FORMS_REFERENCE)}


@router.get("/{company_id}", response_model=list[FormFilingResponse],
            dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))],
            summary="List all RJSC form filings for a company")
async def list_forms(company_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(uuid.UUID(company_id), current_user, db)
    svc = RJSCFormService(db)
    forms = await svc.get_forms_for_company(company_id)
    return [FormFilingResponse(
        id=str(f.id), company_id=str(f.company_id), form_code=f.form_code,
        form_number=f.form_number, form_name=f.form_name,
        section_reference=f.section_reference, related_rule_id=f.related_rule_id,
        filing_status=f.filing_status, due_date=f.due_date.isoformat() if f.due_date else None,
        filed_date=f.filed_date.isoformat() if f.filed_date else None,
        rjsc_receipt_number=f.rjsc_receipt_number,
        filing_evidence_document_id=(str(f.filing_evidence_document_id) if f.filing_evidence_document_id else None),
        filing_evidence_sha256=f.filing_evidence_sha256,
        filing_verified_at=(f.filing_verified_at.isoformat() if f.filing_verified_at else None),
        filing_verified_by=(str(f.filing_verified_by) if f.filing_verified_by else None),
        notes=f.notes,
        financial_year=f.financial_year,
    ) for f in forms]


@router.get("/{company_id}/pending", response_model=list[FormFilingResponse],
            dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))],
            summary="List pending RJSC forms")
async def list_pending_forms(company_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(uuid.UUID(company_id), current_user, db)
    svc = RJSCFormService(db)
    await svc.update_overdue_status(company_id)
    forms = await svc.get_pending_forms(company_id)
    return [FormFilingResponse(
        id=str(f.id), company_id=str(f.company_id), form_code=f.form_code,
        form_number=f.form_number, form_name=f.form_name,
        section_reference=f.section_reference, related_rule_id=f.related_rule_id,
        filing_status=f.filing_status, due_date=f.due_date.isoformat() if f.due_date else None,
        filed_date=f.filed_date.isoformat() if f.filed_date else None,
        rjsc_receipt_number=f.rjsc_receipt_number,
        filing_evidence_document_id=(str(f.filing_evidence_document_id) if f.filing_evidence_document_id else None),
        filing_evidence_sha256=f.filing_evidence_sha256,
        filing_verified_at=(f.filing_verified_at.isoformat() if f.filing_verified_at else None),
        filing_verified_by=(str(f.filing_verified_by) if f.filing_verified_by else None),
        notes=f.notes,
        financial_year=f.financial_year,
    ) for f in forms]


@router.get("/{company_id}/overdue", response_model=list[FormFilingResponse],
            dependencies=[Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))],
            summary="List overdue RJSC forms")
async def list_overdue_forms(company_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db_for_user)):
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(uuid.UUID(company_id), current_user, db)
    svc = RJSCFormService(db)
    forms = await svc.get_overdue_forms(company_id)
    return [FormFilingResponse(
        id=str(f.id), company_id=str(f.company_id), form_code=f.form_code,
        form_number=f.form_number, form_name=f.form_name,
        section_reference=f.section_reference, related_rule_id=f.related_rule_id,
        filing_status=f.filing_status, due_date=f.due_date.isoformat() if f.due_date else None,
        filed_date=f.filed_date.isoformat() if f.filed_date else None,
        rjsc_receipt_number=f.rjsc_receipt_number,
        filing_evidence_document_id=(str(f.filing_evidence_document_id) if f.filing_evidence_document_id else None),
        filing_evidence_sha256=f.filing_evidence_sha256,
        filing_verified_at=(f.filing_verified_at.isoformat() if f.filing_verified_at else None),
        filing_verified_by=(str(f.filing_verified_by) if f.filing_verified_by else None),
        notes=f.notes,
        financial_year=f.financial_year,
    ) for f in forms]


@router.post("/{company_id}", response_model=FormFilingResponse, status_code=201,
             dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF")),
                           Depends(require_company_access("company_id")), Depends(require_entitlement("compliance_package"))],
             summary="Create RJSC form filing")
async def create_form_filing(
    company_id: str,
    body: CreateFormFilingRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(uuid.UUID(company_id), current_user, db)
    svc = RJSCFormService(db)
    try:
        await svc.require_private_limited_company(company_id)
        filing = await svc.create_form_filing(
            company_id=company_id,
            form_code=body.form_code,
            financial_year=body.financial_year,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return FormFilingResponse(
        id=str(filing.id), company_id=str(filing.company_id), form_code=filing.form_code,
        form_number=filing.form_number, form_name=filing.form_name,
        section_reference=filing.section_reference, related_rule_id=filing.related_rule_id,
        filing_status=filing.filing_status, due_date=filing.due_date.isoformat() if filing.due_date else None,
        filed_date=None, rjsc_receipt_number=None, notes=None,
        financial_year=filing.financial_year,
    )


@router.patch("/{form_id}/filed", response_model=FormFilingResponse,
              dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF"))],
              summary="Record a user-reported RJSC filing; verification is separate")
async def mark_form_filed(
    form_id: uuid.UUID,
    body: MarkFiledRequest,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = RJSCFormService(db)
    # Verify the filing belongs to a company the user can access
    filing_check = await svc.get_by_id(form_id)
    if not filing_check:
        raise HTTPException(status_code=404, detail="Form filing not found")
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(filing_check.company_id, current_user, db)
    await _assert_rjsc_entitlement(filing_check.company_id, current_user, db)
    # RJSC-001: verify user has access to this company's filing
    if current_user.role in ("CLIENT_DIRECTOR", "CLIENT_VIEW_ONLY"):
        from sqlalchemy import select as _sel

        from app.models.company import CompanyUserAccess as _CMA
        _access = await db.execute(_sel(_CMA).where(_CMA.user_id == current_user.id, _CMA.company_id == filing_check.company_id))
        if not _access.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Access denied — filing belongs to another company")
    try:
        await svc.require_private_limited_company(str(filing_check.company_id))
        filing = await svc.mark_filed(
            form_id=str(form_id),
            filed_date=body.filed_date,
            rjsc_receipt_number=body.rjsc_receipt_number,
            filed_by=str(current_user.id),
            notes=body.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if not filing:
        raise HTTPException(status_code=404, detail="Form filing not found")
    return FormFilingResponse(
        id=str(filing.id), company_id=str(filing.company_id), form_code=filing.form_code,
        form_number=filing.form_number, form_name=filing.form_name,
        section_reference=filing.section_reference, related_rule_id=filing.related_rule_id,
        filing_status=filing.filing_status, due_date=filing.due_date.isoformat() if filing.due_date else None,
        filed_date=filing.filed_date.isoformat() if filing.filed_date else None,
        rjsc_receipt_number=filing.rjsc_receipt_number,
        filing_evidence_document_id=(str(filing.filing_evidence_document_id) if filing.filing_evidence_document_id else None),
        filing_evidence_sha256=filing.filing_evidence_sha256,
        filing_verified_at=(filing.filing_verified_at.isoformat() if filing.filing_verified_at else None),
        filing_verified_by=(str(filing.filing_verified_by) if filing.filing_verified_by else None),
        notes=filing.notes,
        financial_year=filing.financial_year,
    )


@router.patch("/{form_id}/verify", response_model=FormFilingResponse,
              dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF"))],
              summary="Verify a reported RJSC filing against an approved receipt document")
async def verify_form_filed(
    form_id: uuid.UUID,
    body: VerifyFiledRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = RJSCFormService(db)
    filing_check = await svc.get_by_id(form_id)
    if not filing_check:
        raise HTTPException(status_code=404, detail="Form filing not found")
    if current_user.role == "LEGAL_STAFF":
        await ensure_staff_company_scope(filing_check.company_id, current_user, db)
    await _assert_rjsc_entitlement(filing_check.company_id, current_user, db)
    try:
        await svc.require_private_limited_company(str(filing_check.company_id))
        filing = await svc.verify_filed(
            form_id=str(form_id),
            evidence_document_id=str(body.evidence_document_id),
            verified_by=str(current_user.id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if filing is None:
        raise HTTPException(status_code=404, detail="Form filing not found")
    return FormFilingResponse(
        id=str(filing.id), company_id=str(filing.company_id), form_code=filing.form_code,
        form_number=filing.form_number, form_name=filing.form_name,
        section_reference=filing.section_reference, related_rule_id=filing.related_rule_id,
        filing_status=filing.filing_status,
        due_date=filing.due_date.isoformat() if filing.due_date else None,
        filed_date=filing.filed_date.isoformat() if filing.filed_date else None,
        rjsc_receipt_number=filing.rjsc_receipt_number,
        filing_evidence_document_id=str(filing.filing_evidence_document_id),
        filing_evidence_sha256=filing.filing_evidence_sha256,
        filing_verified_at=filing.filing_verified_at.isoformat() if filing.filing_verified_at else None,
        filing_verified_by=str(filing.filing_verified_by) if filing.filing_verified_by else None,
        notes=filing.notes,
        financial_year=filing.financial_year,
    )
