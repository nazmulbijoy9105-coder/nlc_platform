"""
app/api/documents.py — Documents Router
NEUM LEX COUNSEL

Endpoints:
  POST  /documents/generate              Request AI document generation (async)
  GET   /documents/{company_id}          List documents for a company
  GET   /documents/{document_id}         Get document detail + download URL
  POST  /documents/{document_id}/approve Mark document as human-approved (LEGAL_STAFF+)
  POST  /documents/{document_id}/release Release approved document to client
  GET   /documents/{document_id}/pdf     Get pre-signed S3 URL for PDF download
  GET   /documents/templates             List available document templates

AI Constitution Article 3 compliance:
  - AI-generated documents are NEVER auto-sent to clients
  - human_approved=FALSE by default, must be set TRUE by LEGAL_STAFF
  - auto_sent_blocked=TRUE always — enforced at service layer
  - Documents must be approved BEFORE they can be released to the client
  - All document access is logged to document_access_log
  - All AI calls are logged to ai_output_log (prompt_hash only — no PII)
"""


import uuid
from datetime import date
from typing import Any

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.entitlement import require_entitlement
from app.core.legal_gate_messages import RESTRICTED_LEGAL_DOCUMENT_WITHHELD
from app.core.company_authorization import ensure_staff_company_scope
from app.core.dependencies import (
    get_current_user,
    get_db_for_user,
    require_company_access,
    require_roles,
)
from app.models.enums import DocumentType
from app.models.user import User
from app.services.document_service import DocumentService, PromptTemplateService
from app.services.company_fact_service import CompanyFactService, fact_response
from app.services.notification_service import ActivityService

logger = structlog.get_logger(__name__)
router = APIRouter()


def _require_document_legal_release(document_type: DocumentType) -> None:
    """Hold restricted AI legal documents while product scoring release is disabled."""
    from app.rule_engine.engine import legal_score_is_released

    restricted_types = {
        DocumentType.RESCUE_PLAN,
        DocumentType.DUE_DILIGENCE,
        DocumentType.STATUTORY_NOTICE,
    }
    if document_type in restricted_types and not legal_score_is_released():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=RESTRICTED_LEGAL_DOCUMENT_WITHHELD,
        )


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class DocumentGenerateRequest(BaseModel):
    company_id: uuid.UUID
    document_type: DocumentType
    template_name: str = Field(description="e.g. AGM_MINUTES_STANDARD")
    template_params: dict = Field(
        default_factory=dict,
        description="Key-value pairs substituted into the prompt template placeholders",
    )
    notes: str | None = None


class DocumentApproveRequest(BaseModel):
    approval_note: str | None = None


class DocumentReleaseRequest(BaseModel):
    release_note: str | None = None
    notify_client: bool = True


class DocumentResponse(BaseModel):
    document_id: str
    company_id: str
    document_type: str
    template_name: str | None
    title: str | None
    # AI Constitution flags
    human_approved: bool
    in_review_queue: bool
    auto_sent_blocked: bool
    is_client_visible: bool
    # Status
    status: str
    approved_by_id: str | None
    approved_at: str | None
    client_released_at: str | None
    # File
    has_pdf: bool
    created_at: str
    notes: str | None


class TemplateResponse(BaseModel):
    template_name: str
    document_type: str
    description: str | None
    required_placeholders: list[str]
    optional_placeholders: list[str] | None
    is_active: bool


class GenerateJobResponse(BaseModel):
    """Returned immediately — generation is async."""
    job_queued: bool = True
    document_id: str | None = None
    message: str
    estimated_seconds: int = 15


class MessageResponse(BaseModel):
    message: str
    success: bool = True
    document_id: str | None = None


# ---------------------------------------------------------------------------
# Serialiser
# ---------------------------------------------------------------------------

def _doc_to_response(doc) -> DocumentResponse:
    return DocumentResponse(
        document_id=str(doc.id),
        company_id=str(doc.company_id),
        document_type=doc.document_type,
        template_name=getattr(doc, "template_name", None),
        title=doc.title,
        human_approved=doc.human_approved,
        in_review_queue=doc.in_review_queue,
        auto_sent_blocked=doc.auto_sent_blocked,
        is_client_visible=doc.is_client_visible,
        status=("IN_REVIEW" if getattr(doc, "in_review_queue", False) else "RELEASED" if getattr(doc, "is_client_visible", False) else "DRAFT"),
        approved_by_id=str(getattr(doc, "approved_by", None)) if getattr(doc, "approved_by", None) else None,
        approved_at=doc.approved_at.isoformat() if doc.approved_at else None,
        client_released_at=doc.client_released_at.isoformat() if doc.client_released_at else None,
        has_pdf=bool(doc.s3_key),
        created_at=doc.created_at.isoformat(),
        notes=doc.notes,
    )



# ---------------------------------------------------------------------------
# GET /documents — Portfolio-level document list
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=list[DocumentResponse],
    dependencies=[
        Depends(require_roles("CLIENT_DIRECTOR", "CLIENT_VIEW_ONLY", "LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN")),
        Depends(require_entitlement("document_management")),
    ],
    summary="List all documents across portfolio",
)
async def list_all_documents(
    request: Request,
    company_id: uuid.UUID | None = None,
    document_type: DocumentType | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    from sqlalchemy import or_, select

    from app.models.company import Company, CompanyUserAccess
    from app.models.documents import Document

    client_roles = ("CLIENT_DIRECTOR", "CLIENT_VIEW_ONLY")
    is_client = current_user.role in client_roles

    filters = [Document.is_active]

    if company_id:
        if current_user.role == "LEGAL_STAFF":
            await ensure_staff_company_scope(company_id, current_user, db)
        filters.append(Document.company_id == company_id)  # type: ignore
    if is_client:
        entitled_ids = [
            uuid.UUID(value)
            for value in getattr(request.state, "entitled_company_ids", [])
        ]
        if company_id is not None:
            entitled_ids = [company_id] if company_id in entitled_ids else []
        if not entitled_ids:
            raise HTTPException(status_code=402, detail="No company in this portfolio has an active document-management entitlement.")
        filters.append(Document.company_id.in_(entitled_ids))  # type: ignore
    elif current_user.role == "LEGAL_STAFF":
        from sqlalchemy import or_
        from app.models.company import Company

        entitled_ids = [
            uuid.UUID(value)
            for value in getattr(request.state, "entitled_company_ids", [])
        ]
        assigned_or_accessible = select(Company.id).where(
            or_(
                Company.assigned_staff_id == current_user.id,
                Company.id.in_(
                    select(CompanyUserAccess.company_id).where(
                        CompanyUserAccess.user_id == current_user.id,
                        CompanyUserAccess.is_active.is_(True),
                    )
                ),
            )
        )
        filters.append(Document.company_id.in_(assigned_or_accessible))  # type: ignore
        filters.append(Document.company_id.in_(entitled_ids))  # type: ignore

    if document_type:
        filters.append(Document.document_type == document_type)  # type: ignore

    if is_client:
        filters.append(Document.is_client_visible.is_(True))  # type: ignore

    result = await db.execute(
        select(Document)
        .where(*filters)
        .order_by(Document.created_at.desc())
        .limit(100)
    )
    docs = result.scalars().all()
    return [_doc_to_response(d) for d in docs]


# ---------------------------------------------------------------------------
# GET /documents/templates — List available templates
# ---------------------------------------------------------------------------

@router.get(
    "/templates",
    response_model=list[TemplateResponse],
    dependencies=[
        Depends(require_roles("LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN")),
        Depends(require_entitlement("document_management")),
    ],
    summary="List the non-company-specific AI document template catalogue",
)
async def list_templates(
    document_type: DocumentType | None = None,
    db: AsyncSession = Depends(get_db_for_user),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy import select

    from app.models.documents import AIPromptTemplate

    stmt = select(AIPromptTemplate).where(AIPromptTemplate.is_active)
    if document_type:
        stmt = stmt.where(AIPromptTemplate.document_type == document_type)

    result = await db.execute(stmt)
    templates = result.scalars().all()

    return [
        TemplateResponse(
            template_name=getattr(t, "template_name", None),
            document_type=t.document_type.value if hasattr(t.document_type, "value") else str(t.document_type),
            description=t.description,
            required_placeholders=t.required_placeholders or [],
            optional_placeholders=t.optional_placeholders or [],
            is_active=t.is_active,
        )
        for t in templates
    ]


# ---------------------------------------------------------------------------
# POST /documents/generate — Async AI document generation
# ---------------------------------------------------------------------------

@router.post(
    "/generate",
    response_model=GenerateJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[
        Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN", "LEGAL_STAFF")),
        Depends(require_entitlement("document_management")),
    ],
    summary="Request AI document generation (asynchronous)",
    description=(
        "Queues an AI document generation task. "
        "The document will be in `in_review_queue=True, human_approved=False` state until "
        "a LEGAL_STAFF member approves it. Documents are NEVER released to clients without approval."
    ),
)
async def generate_document(
    body: DocumentGenerateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    activity = ActivityService(db)
    await ensure_staff_company_scope(body.company_id, current_user, db)

    # Validate template exists
    template_svc = PromptTemplateService(db)
    template = await template_svc.get_by_name(body.template_name)
    if not template:
        raise HTTPException(
            status_code=404,
            detail=f"Template '{body.template_name}' not found. Use GET /documents/templates for valid options.",
        )

    if not template.is_active:
        raise HTTPException(
            status_code=422,
            detail=f"Template '{body.template_name}' is currently inactive.",
        )

    # Validate required placeholders
    required = set(template.required_placeholders or [])
    provided = set(body.template_params.keys())
    missing = required - provided
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Missing required template parameters: {sorted(missing)}",
        )

    await activity.log(
        action="DOCUMENT_GENERATION_REQUESTED",
        resource_type="document",
        resource_id="pending",
        description=f"AI document generation requested: {body.template_name} for company {body.company_id}",
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )

    # Dispatch Celery task
    try:
        from app.worker.tasks import generate_ai_document_async
        task = generate_ai_document_async.apply_async(
            kwargs={
                "company_id": str(body.company_id),
                "document_type": body.document_type,
                "template_name": body.template_name,
                "template_params": body.template_params,
                "requested_by": str(current_user.id),
            }
        )
        logger.info("document_generation_queued", task_id=task.id, template=body.template_name)
        return GenerateJobResponse(
            job_queued=True,
            message=(
                "Document generation queued. It will appear in the review queue once complete. "
                "A LEGAL_STAFF member must approve it before it can be released to the client."
            ),
            estimated_seconds=20,
        )
    except Exception as e:
        logger.error("document_generation_dispatch_failed", error=str(e))
        # Fallback: generate synchronously
        doc_svc = DocumentService(db)
        doc = await doc_svc.generate_ai_document(
            company_id=body.company_id,
            document_type=body.document_type,
            template_name=body.template_name,
            parameters=body.template_params,  # FIXED: service expects "parameters", not "template_params"
            requested_by=current_user.id,
        )
        return GenerateJobResponse(
            job_queued=False,
            document_id=str(doc.id),
            message="Document generated synchronously (Celery unavailable). Requires approval before release.",
        )


# ---------------------------------------------------------------------------
# GET /documents/{company_id} — List documents for company
# ---------------------------------------------------------------------------

@router.get(
    "/{company_id}",
    response_model=list[DocumentResponse],
    dependencies=[
        Depends(require_company_access("company_id")),
        Depends(require_entitlement("document_management")),
    ],
    summary="List all documents for a company",
)
async def list_documents(
    company_id: uuid.UUID,
    document_type: DocumentType | None = None,
    approved_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = DocumentService(db)

    # Clients only see released documents
    client_only = current_user.role in ("CLIENT_DIRECTOR", "CLIENT_VIEW_ONLY")

    docs = await svc.get_for_company(  # type: ignore
        company_id=company_id,
        document_type=document_type,
        include_unapproved=not (approved_only or client_only),
        client_visible_only=client_only,
    )
    return [_doc_to_response(d) for d in docs]


# ---------------------------------------------------------------------------

async def _assert_document_entitlement(
    doc, current_user: User, db: AsyncSession
) -> None:
    """Check document company scope and the company's paid entitlement."""
    role = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role in ("SUPER_ADMIN", "ADMIN_STAFF"):
        return

    from sqlalchemy import select
    from app.models.company import CompanyUserAccess
    from app.services.subscription_service import SubscriptionService

    if role == "LEGAL_STAFF":
        await ensure_staff_company_scope(doc.company_id, current_user, db)
    else:
        membership = await db.execute(
            select(CompanyUserAccess.company_id).where(
                CompanyUserAccess.user_id == current_user.id,
                CompanyUserAccess.company_id == doc.company_id,
                CompanyUserAccess.is_active.is_(True),
            ).limit(1)
        )
        if membership.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=403,
                detail="Active company membership is required.",
            )

    if not await SubscriptionService(db).has_entitlement(
        company_id=doc.company_id,
        feature_code="document_management",
    ):
        raise HTTPException(
            status_code=402,
            detail="This company does not have an active document-management entitlement.",
        )


async def _assert_document_company_access(
    doc,
    current_user: User,
    db: AsyncSession,
) -> None:
    """
    After loading a document by ID, verify the caller may access its company.
    Staff roles (LEGAL/ADMIN/SUPER) are allowed; clients must have CompanyUserAccess.
    Prevents IDOR when only document_id is in the path.
    """
    role = current_user.role
    role_val = role.value if hasattr(role, "value") else str(role)
    if role_val in ("SUPER_ADMIN", "ADMIN_STAFF"):
        return
    if role_val == "LEGAL_STAFF":
        await ensure_staff_company_scope(doc.company_id, current_user, db)
        return
    from sqlalchemy import select

    from app.models.company import CompanyUserAccess
    result = await db.execute(
        select(CompanyUserAccess.id).where(
            CompanyUserAccess.user_id == current_user.id,
            CompanyUserAccess.is_active.is_(True),
            CompanyUserAccess.company_id == doc.company_id,
        ).limit(1)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=403, detail="Access denied to this document's company.")


# GET /documents/detail/{document_id} — Get single document
# ---------------------------------------------------------------------------

@router.get(
    "/detail/{document_id}",
    response_model=DocumentResponse,
    summary="Get document detail and record access log",
)
async def get_document(
    document_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = DocumentService(db)

    doc = await svc.get_by_id_or_404(document_id)

    # Explicit company-access check (IDOR defence — path has no company_id)
    await _assert_document_company_access(doc, current_user, db)
    await _assert_document_entitlement(doc, current_user, db)

    # SEC-010: Verify company ownership
    if current_user.role in ("CLIENT_DIRECTOR", "CLIENT_VIEW_ONLY"):
        if not doc.is_client_visible:
            raise HTTPException(status_code=403, detail="This document is not yet available.")
        from sqlalchemy import select as _sel
        from app.models.company import CompanyUserAccess as _CMA
        _access = await db.execute(_sel(_CMA).where(_CMA.user_id == current_user.id, _CMA.company_id == doc.company_id))
        if not _access.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Access denied: document does not belong to your company.")

    # Log access
    await svc.log_access(
        document_id=document_id,
        accessed_by=current_user.id,
        access_type="VIEW",
        ip_address=request.client.host if request.client else None,
    )
    return _doc_to_response(doc)


# ---------------------------------------------------------------------------
# POST /documents/detail/{document_id}/approve — Human approval
# ---------------------------------------------------------------------------

@router.post(
    "/detail/{document_id}/approve",
    response_model=DocumentResponse,
    dependencies=[Depends(require_roles("LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN"))],
    summary="Approve an AI-generated document (sets human_approved=True)",
    description=(
        "AI Constitution Article 3: All AI-generated documents must be reviewed and approved "
        "by a qualified NLC legal professional before release to the client."
    ),
)
async def approve_document(
    document_id: uuid.UUID,
    body: DocumentApproveRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = DocumentService(db)
    activity = ActivityService(db)
    doc_check = await svc.get_by_id_or_404(document_id)
    await ensure_staff_company_scope(doc_check.company_id, current_user, db)

    doc_check = await svc.get_by_id_or_404(document_id)
    await _assert_document_company_access(doc_check, current_user, db)
    doc = await svc.approve_document(  # type: ignore
        document_id=document_id,
        approved_by=current_user.id,
        approval_note=body.approval_note,
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    await activity.log(
        action="DOCUMENT_APPROVED",
        resource_type="document",
        resource_id=str(document_id),
        description=(f"Document approved by {current_user.full_name}" + (f": {body.approval_note.strip()}" if body.approval_note and body.approval_note.strip() else "")),
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )

    logger.info(
        "document_approved",
        document_id=str(document_id),
        approved_by=str(current_user.id),
    )
    return _doc_to_response(doc)


# ---------------------------------------------------------------------------
# POST /documents/detail/{document_id}/release — Release to client
# ---------------------------------------------------------------------------

@router.post(
    "/detail/{document_id}/release",
    response_model=MessageResponse,
    dependencies=[Depends(require_roles("LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN"))],
    summary="Release an approved document to the client",
    description="Document must be human_approved=True before it can be released.",
)
async def release_document(
    document_id: uuid.UUID,
    body: DocumentReleaseRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = DocumentService(db)
    activity = ActivityService(db)

    doc = await svc.get_by_id_or_404(document_id)
    await _assert_document_company_access(doc, current_user, db)
    await ensure_staff_company_scope(doc.company_id, current_user, db)
    _require_document_legal_release(doc.document_type)
    if not doc.human_approved:
        raise HTTPException(
            status_code=422,
            detail=(
                "This document has not been approved yet. "
                "A LEGAL_STAFF member must approve it before it can be released."
            ),
        )

    released_doc = await svc.release_to_client(  # type: ignore
        document_id=document_id,
        released_by=current_user.id,
        release_note=body.release_note,
    )
    if not released_doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    await activity.log(
        action="DOCUMENT_RELEASED",
        resource_type="document",
        resource_id=str(document_id),
        description=(f"Document released to client by {current_user.full_name}" + (f": {body.release_note.strip()}" if body.release_note and body.release_note.strip() else "")),
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )
    return MessageResponse(
        message=("Document released to client successfully. No separate notification was sent." if body.notify_client else "Document released to client successfully."),
        document_id=str(document_id),
    )


# ---------------------------------------------------------------------------
# GET /documents/detail/{document_id}/pdf — Pre-signed PDF URL
# ---------------------------------------------------------------------------

@router.get(
    "/detail/{document_id}/pdf",
    summary="Get a pre-signed S3 URL to download the document PDF",
)
async def get_pdf_url(
    document_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = DocumentService(db)
    ActivityService(db)

    doc = await svc.get_by_id_or_404(document_id)

    # Explicit company-access and paid-entitlement checks (IDOR defence —
    # the route carries document_id rather than its owning company_id).
    await _assert_document_company_access(doc, current_user, db)
    await _assert_document_entitlement(doc, current_user, db)

    # SEC-010: Clients may only download approved documents from their company
    if current_user.role in ("CLIENT_DIRECTOR", "CLIENT_VIEW_ONLY"):
        if not doc.is_client_visible or not doc.human_approved:
            raise HTTPException(status_code=403, detail="This document is not available for download.")
        from sqlalchemy import select as _sel
        from app.models.company import CompanyUserAccess as _CMA
        _access = await db.execute(_sel(_CMA).where(_CMA.user_id == current_user.id, _CMA.company_id == doc.company_id))
        if not _access.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Access denied: document does not belong to your company.")

    if not doc.s3_key:
        # Trigger PDF generation if not yet done
        try:
            from app.worker.tasks import render_pdf
            render_pdf.apply_async(kwargs={"document_id": str(document_id)})
            raise HTTPException(
                status_code=202,
                detail="PDF generation has been queued. Please try again in 30 seconds.",
            )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=404, detail="PDF is not available for this document.")

    presigned_url = await svc.get_presigned_url(document_id)
    await svc.log_access(
        document_id=document_id,
        accessed_by=current_user.id,
        access_type="DOWNLOAD",
        ip_address=request.client.host if request.client else None,
    )

    return {
        "document_id": str(document_id),
        "download_url": presigned_url,
        "expires_in_seconds": 3600,
    }


# ---------------------------------------------------------------------------
# COMPANY FACT PROVENANCE — existing document vault, same tenant authorization
# ---------------------------------------------------------------------------



class CompanyFactAssertionRequest(BaseModel):
    fact_key: str = Field(min_length=1, max_length=120)
    fact_value: Any
    observed_on: date = Field(description="As-of date of the source evidence/observation. For historical event facts, keep the event date in fact_value and set observed_on to the date the current record was checked.")
    source_type: str = Field(min_length=2, max_length=80, description="Source class, e.g. RJSC_PORTAL, BANGLADESH_GAZETTE, NBR, BSEC, BANK, COURT_RECORD, COMPANY_REGISTER.")
    source_reference: str = Field(min_length=1, max_length=1000, description="Filing number, register entry, order number or other traceable source identifier; no attachment is required.")
    source_date: date = Field(description="Date shown by the source record.")
    source_issuer: str = Field(min_length=2, max_length=255, description="Issuing authority or record custodian.")


class CompanyFactDocumentRequest(BaseModel):
    fact_key: str = Field(min_length=1, max_length=120)
    fact_value: Any
    observed_on: date = Field(description="As-of date of the source evidence/observation. For historical event facts, keep the event date in fact_value and set observed_on to the date the current record was checked.")


class CompanyFactVerificationRequest(BaseModel):
    decision: str = Field(pattern="^(VERIFIED|REJECTED)$")
    note: str | None = None


@router.post(
    "/facts/company/{company_id}",
    dependencies=[
        Depends(require_roles("CLIENT_DIRECTOR", "LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN")),
        Depends(require_company_access("company_id")),
    ],
    summary="Record a structured-information company fact without a document upload",
)
async def create_user_asserted_company_fact(
    company_id: uuid.UUID,
    body: CompanyFactAssertionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    fact = await CompanyFactService(db).assert_fact(
        company_id=company_id,
        fact_key=body.fact_key,
        fact_value=body.fact_value,
        actor_id=current_user.id,
        observed_on=body.observed_on,
        source_reference=body.source_reference,
        source_type=body.source_type,
        source_date=body.source_date,
        source_issuer=body.source_issuer,
    )
    await ActivityService(db).log(
        action="COMPANY_FACT_ASSERTED",
        resource_type="company_fact",
        resource_id=str(fact.id),
        description=f"User-asserted company fact {fact.fact_key} recorded for company {company_id}.",
        actor_user_id=current_user.id,
    )
    return fact_response(fact)


@router.post(
    "/facts/document/{document_id}",
    dependencies=[
        Depends(require_roles("CLIENT_DIRECTOR", "LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN")),
    ],
    summary="Attach a company fact to an existing document-vault record",
)
async def create_document_backed_company_fact(
    document_id: uuid.UUID,
    body: CompanyFactDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    doc = await DocumentService(db).get_by_id_or_404(document_id)
    await _assert_document_company_access(doc, current_user, db)
    await _assert_document_entitlement(doc, current_user, db)
    fact = await CompanyFactService(db).record_document_fact(
        document_id=document_id,
        fact_key=body.fact_key,
        fact_value=body.fact_value,
        actor_id=current_user.id,
        observed_on=body.observed_on,
    )
    await ActivityService(db).log(
        action="COMPANY_FACT_DOCUMENT_LINKED",
        resource_type="company_fact",
        resource_id=str(fact.id),
        description=(
            f"Company fact {fact.fact_key} linked to existing vault document "
            f"{document_id} for company {fact.company_id}; verification remains UNVERIFIED."
        ),
        actor_user_id=current_user.id,
    )
    return fact_response(fact)


@router.get(
    "/facts/company/{company_id}",
    dependencies=[
        Depends(require_company_access("company_id")),
    ],
    summary="List current company facts with structured source provenance",
)
async def list_company_facts(
    company_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_for_user),
):
    facts = await CompanyFactService(db).list_current(company_id)
    return [fact_response(fact) for fact in facts]


@router.post(
    "/facts/{fact_id}/verify",
    dependencies=[Depends(require_roles("LEGAL_STAFF", "ADMIN_STAFF", "SUPER_ADMIN"))],
    summary="Record a staff decision on document or structured source-reference provenance",
)
async def verify_company_fact(
    fact_id: uuid.UUID,
    body: CompanyFactVerificationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    from sqlalchemy import select
    from app.models.company_fact import CompanyFact

    result = await db.execute(select(CompanyFact).where(CompanyFact.id == fact_id))
    fact = result.scalar_one_or_none()
    if fact is None:
        raise HTTPException(status_code=404, detail="Company fact not found.")
    await ensure_staff_company_scope(fact.company_id, current_user, db)
    updated = await CompanyFactService(db).verify_fact(
        fact_id=fact_id,
        reviewer_id=current_user.id,
        decision=body.decision,
        note=body.note,
    )
    await ActivityService(db).log(
        action=f"COMPANY_FACT_{body.decision}",
        resource_type="company_fact",
        resource_id=str(updated.id),
        description=(
            f"Company fact {updated.fact_key} marked {body.decision} "
            f"by authorized reviewer for company {updated.company_id}."
        ),
        actor_user_id=current_user.id,
    )
    return fact_response(updated)
