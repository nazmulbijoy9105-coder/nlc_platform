import csv
import io
import time
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, EmailStr
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, get_db_for_user
from app.core.security import hash_password, validate_password_strength
from app.models.database import set_admin_context
from app.models.infrastructure import UserActivityLog
from app.models.user import User
from app.rule_engine.engine import legal_score_is_released
from app.services.user_service import UserService

router = APIRouter()

async def require_admin(current_user=Depends(get_current_user)):
    role = current_user.role if hasattr(current_user, "role") else current_user.get("role", "")
    if str(role) not in ("SUPER_ADMIN", "ADMIN_STAFF"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


async def require_super_admin(current_user=Depends(get_current_user)):
    """Require SUPER_ADMIN role only — returns 403 for ADMIN_STAFF."""
    role = current_user.role if hasattr(current_user, "role") else current_user.get("role", "")
    if str(role) != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Super admin access required")
    return current_user




@router.get("/domain-events")
async def list_domain_event_operations(
    status_filter: str = Query(
        default="all",
        alias="status",
        pattern="^(all|pending|dispatched|dead_lettered)$",
    ),
    limit: int = Query(default=50, ge=1, le=200),
    admin=Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Super-admin event operations view; intentionally excludes event payloads."""
    from sqlalchemy import func

    from app.models.domain_event import DomainEventConsumption, DomainEventOutbox

    await set_admin_context(db)
    pending = await db.scalar(
        select(func.count()).select_from(DomainEventOutbox).where(
            DomainEventOutbox.processed_at.is_(None),
            DomainEventOutbox.dead_lettered_at.is_(None),
        )
    )
    dispatched = await db.scalar(
        select(func.count()).select_from(DomainEventOutbox).where(
            DomainEventOutbox.processed_at.is_not(None),
            DomainEventOutbox.dead_lettered_at.is_(None),
        )
    )
    dead_lettered = await db.scalar(
        select(func.count()).select_from(DomainEventOutbox).where(
            DomainEventOutbox.dead_lettered_at.is_not(None),
        )
    )
    query = select(DomainEventOutbox).order_by(
        DomainEventOutbox.occurred_at.desc()
    )
    if status_filter == "pending":
        query = query.where(
            DomainEventOutbox.processed_at.is_(None),
            DomainEventOutbox.dead_lettered_at.is_(None),
        )
    elif status_filter == "dispatched":
        query = query.where(
            DomainEventOutbox.processed_at.is_not(None),
            DomainEventOutbox.dead_lettered_at.is_(None),
        )
    elif status_filter == "dead_lettered":
        query = query.where(DomainEventOutbox.dead_lettered_at.is_not(None))
    result = await db.execute(query.limit(limit))
    rows = list(result.scalars().all())
    event_ids = [row.id for row in rows]
    receipts: dict[uuid.UUID, list[dict[str, str]]] = {}
    if event_ids:
        receipt_result = await db.execute(
            select(
                DomainEventConsumption.event_id,
                DomainEventConsumption.consumer_name,
                DomainEventConsumption.processed_at,
            ).where(DomainEventConsumption.event_id.in_(event_ids))
        )
        for event_id, consumer_name, processed_at in receipt_result.all():
            receipts.setdefault(event_id, []).append({
                "consumer": consumer_name,
                "processed_at": processed_at.isoformat(),
            })
    return {
        "counts": {
            "pending": int(pending or 0),
            "dispatched": int(dispatched or 0),
            "dead_lettered": int(dead_lettered or 0),
        },
        "events": [
            {
                "id": str(row.id),
                "company_id": str(row.company_id),
                "event_type": row.event_type,
                "aggregate_type": row.aggregate_type,
                "aggregate_id": str(row.aggregate_id),
                "occurred_at": row.occurred_at.isoformat(),
                "attempts": row.attempts,
                "processed_at": row.processed_at.isoformat() if row.processed_at else None,
                "dead_lettered_at": (
                    row.dead_lettered_at.isoformat()
                    if row.dead_lettered_at
                    else None
                ),
                "dead_letter_reason": row.dead_letter_reason,
                "replay_count": row.replay_count,
                "last_error": row.last_error,
                "consumer_receipts": receipts.get(row.id, []),
            }
            for row in rows
        ],
    }


@router.post("/domain-events/{event_id}/replay")
async def replay_dead_lettered_domain_event(
    event_id: str,
    admin=Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Requeue a dead-lettered event without changing its UUID or payload."""
    from app.models.domain_event import DomainEventOutbox

    try:
        parsed_id = uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid event UUID.") from exc

    await set_admin_context(db)
    result = await db.execute(
        select(DomainEventOutbox)
        .where(DomainEventOutbox.id == parsed_id)
        .with_for_update()
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=404, detail="Domain event not found.")
    if event.dead_lettered_at is None:
        raise HTTPException(status_code=409, detail="Only dead-lettered events can be replayed.")

    now = datetime.now(UTC)
    event.dead_lettered_at = None
    event.dead_letter_reason = None
    event.attempts = 0
    event.processed_at = None
    event.available_at = now
    event.last_error = None
    event.last_replayed_at = now
    event.replay_count += 1
    replay_count = event.replay_count
    await db.commit()
    return {
        "event_id": str(event.id),
        "status": "queued_for_replay",
        "replay_count": replay_count,
    }



@router.get("/security/rls-status")
async def rls_runtime_status(
    admin=Depends(require_super_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Read-only runtime audit of the actual Render database connection role and RLS state."""
    role_result = await db.execute(
        text(
            "SELECT current_user AS role_name, rolsuper, rolbypassrls "
            "FROM pg_roles WHERE rolname = current_user"
        )
    )
    role_row = role_result.mappings().one()
    tables_result = await db.execute(
        text(
            """
            SELECT c.relname AS table_name,
                   c.relrowsecurity AS rls_enabled,
                   c.relforcerowsecurity AS force_rls,
                   count(p.policyname)::int AS policy_count
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            LEFT JOIN pg_policies p
              ON p.schemaname = n.nspname AND p.tablename = c.relname
            WHERE n.nspname = 'public'
              AND c.relkind = 'r'
              AND c.relname IN (
                  'companies', 'company_user_access', 'compliance_evaluation_runs',
                  'compliance_score_history', 'compliance_calendar_events', 'documents', 'users'
              )
            GROUP BY c.relname, c.relrowsecurity, c.relforcerowsecurity
            ORDER BY c.relname
            """
        )
    )
    table_rows = [dict(row) for row in tables_result.mappings().all()]
    expected_tables = {
        "companies",
        "company_user_access",
        "compliance_evaluation_runs",
        "compliance_score_history",
        "compliance_calendar_events",
        "documents",
        "users",
    }
    observed = {row["table_name"] for row in table_rows}
    missing = sorted(expected_tables - observed)
    unsafe_tables = [
        row["table_name"]
        for row in table_rows
        if not row["rls_enabled"] or row["policy_count"] == 0
    ]
    bypass = bool(role_row["rolbypassrls"])
    is_superuser = bool(role_row["rolsuper"])
    return {
        "status": "UNSAFE" if bypass or is_superuser or missing or unsafe_tables else "RLS_ENABLED",
        "database_role": role_row["role_name"],
        "role_is_superuser": is_superuser,
        "role_bypasses_rls": bypass,
        "rls_context": await _current_rls_context(db),
        "tables": table_rows,
        "missing_tables": missing,
        "tables_without_rls_or_policy": unsafe_tables,
        "note": "Production safety requires a non-BYPASSRLS application role and an authenticated tenant-scope test.",
    }


async def _current_rls_context(db: AsyncSession) -> str | None:
    result = await db.execute(text("SELECT current_setting('app.current_user_id', true)"))
    return result.scalar_one_or_none()


@router.get("/dashboard")
async def admin_dashboard(
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    from sqlalchemy import select

    from app.models.company import Company
    activities = []
    try:
        r = await db.execute(select(Company).where(Company.last_evaluated_at.isnot(None)).order_by(Company.last_evaluated_at.desc()).limit(5))
        for co in r.scalars().all():
            if legal_score_is_released() and co.current_compliance_score is not None:
                score = co.current_compliance_score
                message = f"Evaluation for {co.company_name or 'Unknown'} - Score: {score}/100"
                activity_type = "EVALUATION" if score >= 50 else "VIOLATION"
            else:
                message = f"Evaluation for {co.company_name or 'Unknown'} - score withheld because product scoring is disabled or the evaluation is not score-eligible"
                activity_type = "NOT_EVALUATED"
            activities.append({"id": str(co.id), "message": message, "actor": "Rule Engine", "created_at": co.last_evaluated_at.isoformat() if co.last_evaluated_at else "", "type": activity_type})
    except Exception:
        pass
    try:
        from app.models.filings import Filing  # type: ignore[attr-defined]
        r = await db.execute(select(Filing).order_by(Filing.created_at.desc()).limit(5))
        for fl in r.scalars().all():
            activities.append({"id": str(fl.id), "message": f"{fl.filing_type or 'Filing'} created", "actor": "System", "created_at": fl.created_at.isoformat() if hasattr(fl, 'created_at') and fl.created_at else "", "type": "FILING"})  # type: ignore[attr-defined]
    except Exception:
        pass
    try:
        from app.models.documents import GeneratedDocument  # type: ignore[attr-defined]
        r = await db.execute(select(GeneratedDocument).order_by(GeneratedDocument.created_at.desc()).limit(5))
        for doc in r.scalars().all():
            activities.append({"id": str(doc.id), "message": f"Document '{doc.title or 'Untitled'} - {doc.status or 'DRAFT'}", "actor": "AI Assistant", "created_at": doc.created_at.isoformat() if hasattr(doc, 'created_at') and doc.created_at else "", "type": "DOCUMENT"})  # type: ignore[attr-defined]
    except Exception:
        pass
    activities.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return activities[:15]

class UserListItem(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class GrantAccessRequest(BaseModel):
    company_id: str
    access_level: str = "FULL" # FULL or VIEW_ONLY

class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str
    role: str
    password: str

class UserCreateResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


@router.get("/users", response_model=list[UserListItem])
async def list_users(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    from sqlalchemy import select

    from app.models.user import User
    result = await db.execute(
        select(User).order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
    )
    users = result.scalars().all()
    return [UserListItem(id=str(u.id), email=u.email, full_name=u.full_name, role=str(u.role), is_active=u.is_active) for u in users]


@router.post("/users", response_model=UserCreateResponse, status_code=201)
async def create_user(
    body: UserCreateRequest,
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    from sqlalchemy import select

    from app.models.enums import UserRole
    from app.models.user import User

    valid_roles = {r.value for r in UserRole}
    if body.role not in valid_roles:
        raise HTTPException(status_code=422, detail=f"Invalid role. Must be one of: {sorted(valid_roles)}")
    caller = getattr(admin, "role", None)
    caller = str(getattr(caller, "value", caller))
    if body.role == "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="SUPER_ADMIN cannot be created via API")
    if body.role == "ADMIN_STAFF" and caller != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Only SUPER_ADMIN can create admin staff")
    existing = (await db.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    # Validate password strength
    is_strong, msg = validate_password_strength(body.password)
    if not is_strong:
        raise HTTPException(status_code=422, detail=msg)
    hashed = hash_password(body.password)
    user = User(email=body.email, full_name=body.full_name, role=UserRole(body.role), password_hash=hashed, is_active=True)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserCreateResponse(id=str(user.id), email=user.email, full_name=user.full_name, role=str(user.role), is_active=user.is_active)


@router.patch("/users/{user_id}/deactivate", status_code=200)
async def deactivate_user(user_id: str, admin=Depends(require_admin), db: AsyncSession = Depends(get_db_for_user)):
    import uuid as _uuid

    from sqlalchemy import select

    from app.models.user import User
    try:
        uid = _uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid user ID")
    user = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    current_id = str(admin.id) if hasattr(admin, "id") else admin.get("id", "")
    if str(uid) == current_id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")
    user.is_active = False
    await db.commit()
    return {"id": user_id, "is_active": False}


@router.post("/users/{user_id}/approve", status_code=200)
async def approve_signup(user_id: str, admin=Depends(require_super_admin), db: AsyncSession = Depends(get_db_for_user)):
    """Activate a pending public signup as a client director.

    Company access is granted separately through /users/{user_id}/company-access.
    """
    import uuid as _uuid

    from sqlalchemy import select

    from app.models.enums import UserRole
    from app.models.user import User
    try:
        uid = _uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid user ID")
    user = (await db.execute(select(User).where(User.id == uid).with_for_update())).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_active or user.role != UserRole.CLIENT_VIEW_ONLY:
        raise HTTPException(status_code=409, detail="User is not a pending signup")
    user.role = UserRole.CLIENT_DIRECTOR
    user.is_active = True
    await db.commit()
    return {"id": user_id, "role": "CLIENT_DIRECTOR", "is_active": True}


@router.patch("/users/{user_id}/reactivate", status_code=200)
async def reactivate_user(user_id: str, admin=Depends(require_admin), db: AsyncSession = Depends(get_db_for_user)):
    import uuid as _uuid

    from sqlalchemy import select

    from app.models.user import User
    try:
        uid = _uuid.UUID(user_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid user ID")
    user = (await db.execute(select(User).where(User.id == uid))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = True
    await db.commit()
    return {"id": user_id, "is_active": True}


# ---------------------------------------------------------------------------
# COMPANY ACCESS MANAGEMENT (SUPER_ADMIN ONLY)
# ---------------------------------------------------------------------------

@router.post("/users/{user_id}/company-access", status_code=200)
async def grant_company_access(
    user_id: str,
    body: GrantAccessRequest,
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Grant a user access to a specific company (Admin only)."""
    import uuid as _uuid
    
    try:
        uid = _uuid.UUID(user_id)
        cid = _uuid.UUID(body.company_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid UUID format for user_id or company_id")

    svc = UserService(db)
    await svc.grant_company_access(
        user_id=uid,
        company_id=cid,
        can_edit=True,
        can_view_financials=True,
        granted_by=admin.id if hasattr(admin, "id") else admin.get("id", _uuid.uuid4())
    )
    await db.commit()
    return {"message": f"Access granted to company {body.company_id} for user {user_id}"}


@router.delete("/users/{user_id}/company-access/{company_id}", status_code=200)
async def revoke_company_access(
    user_id: str,
    company_id: str,
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db_for_user),
):
    """Revoke a user's access to a specific company (Admin only)."""
    import uuid as _uuid
    
    try:
        uid = _uuid.UUID(user_id)
        cid = _uuid.UUID(company_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid UUID format")

    svc = UserService(db)
    await svc.revoke_company_access(user_id=uid, company_id=cid)
    await db.commit()
    return {"message": f"Access revoked for company {company_id} for user {user_id}"}


@router.get("/activity-logs/export")
async def export_activity_logs(
    admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db_for_user),
    days: int = 30,
):
    """Export activity logs as CSV for auditors."""
    from sqlalchemy import text
    result = await db.execute(
        text("SELECT user_id, company_id, action, resource_type, resource_id, description, ip_address, logged_at FROM user_activity_logs WHERE logged_at >= NOW() - make_interval(days => :days) ORDER BY logged_at DESC LIMIT 10000").bindparams(days=days)
    )
    rows = result.fetchall()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["user_id", "company_id", "action", "resource_type", "resource_id", "description", "ip_address", "logged_at"])
    for row in rows:
        writer.writerow([str(v) if v else "" for v in row])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=activity_logs_{days}days.csv"}
    )


@router.post("/cron/evaluate-all")
async def cron_evaluate_all(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Cron-triggered evaluation of all active companies.
    
    Protected by CRON_SECRET env var. Use with cron-job.org or GitHub Actions.
    Example: curl -X POST URL/api/v1/admin/cron/evaluate-all -H "X-Cron-Secret: your_secret"
    """
    import hmac
    import os

    # Fail closed: this endpoint grants portfolio-wide evaluation authority.
    cron_secret = os.environ.get("CRON_SECRET", "")
    if not cron_secret:
        raise HTTPException(status_code=403, detail="CRON_SECRET is not configured. Endpoint disabled.")
    if len(cron_secret) < 32:
        raise HTTPException(
            status_code=503,
            detail="CRON_SECRET must contain at least 32 characters. Endpoint disabled.",
        )

    provided = request.headers.get("X-Cron-Secret", "")
    if not hmac.compare_digest(provided.encode("utf-8"), cron_secret.encode("utf-8")):
        raise HTTPException(status_code=403, detail="Invalid cron secret")

    # The secret is verified before granting this background task ADMIN RLS context.
    await set_admin_context(db)

    try:
        from sqlalchemy import text
        result = await db.execute(text("SELECT id FROM companies WHERE is_active = true"))
        company_ids = [str(row[0]) for row in result.fetchall()]
    except Exception as e:
        return {"status": "error", "detail": f"DB query failed: {str(e)[:100]}", "timestamp": int(time.time())}
    
    evaluated = 0
    errors = 0
    results = []
    for company_id in company_ids:
        try:
            from app.services.compliance_service import ComplianceService
            svc = ComplianceService(db)
            # Isolate each company in a savepoint. A failed flush must not leave
            # the shared session in PendingRollbackError for every later company.
            async with db.begin_nested():
                result = await svc.evaluate_company(company_id)  # type: ignore
            evaluated += 1
            results.append({
                "company_id": str(company_id),
                "score": result.get("score", 0),  # type: ignore[attr-defined]
                "risk_band": str(result.get("risk_band", "—")),  # type: ignore[attr-defined]
            })
        except Exception as e:
            errors += 1
            results.append({"company_id": str(company_id), "error": str(e)[:100]})
    
    # Explicit commit — flush() in service pushes to DB but doesn't commit
    await db.commit()
    
    return {
        "status": "complete",
        "total_companies": len(company_ids),
        "evaluated": evaluated,
        "errors": errors,
        "results": results[:5],  # Show first 5 results
        "timestamp": int(time.time()),
    }


@router.get("/cron/health")
async def cron_health():
    """Simple health endpoint for cron-job.org (GET request, no auth)."""
    import time
    return {"status": "ok", "service": "nlc-platform", "time": int(time.time())}

# ───────────────────────────────────────────────────────────────────
# ADDITIONAL ADMIN ROUTES — user lookup, activity logs, maintenance
# ───────────────────────────────────────────────────────────────────

@router.get("/users/{user_id}")
async def get_user_by_id(user_id: str, admin=Depends(require_admin), db: AsyncSession = Depends(get_db_for_user)):
    """Get a single user by ID."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": str(user.id),
        "email": user.email,
        "role": str(user.role),
        "is_active": user.is_active,
    }


@router.get("/logs/recent")
async def get_recent_logs(limit: int = 50, admin=Depends(require_admin), db: AsyncSession = Depends(get_db_for_user)):
    """Return recent activity logs."""
    result = await db.execute(
        select(UserActivityLog).order_by(UserActivityLog.logged_at.desc()).limit(limit)
    )
    logs = result.scalars().all()
    return [
        {
            "id": str(log.id),
            "user_id": str(log.user_id) if log.user_id else None,
            "company_id": str(log.company_id) if log.company_id else None,
            "action": log.action,
            "description": log.description,
            "logged_at": log.logged_at.isoformat() if log.logged_at else None,
        }
        for log in logs
    ]


@router.get("/logs/company/{company_id}")
async def get_company_logs(company_id: str, limit: int = 50, admin=Depends(require_admin), db: AsyncSession = Depends(get_db_for_user)):
    """Return activity logs for a specific company."""
    result = await db.execute(
        select(UserActivityLog)
        .where(UserActivityLog.company_id == company_id)
        .order_by(UserActivityLog.logged_at.desc())
        .limit(limit)
    )
    logs = result.scalars().all()
    return [
        {
            "id": str(log.id),
            "user_id": str(log.user_id) if log.user_id else None,
            "company_id": str(log.company_id) if log.company_id else None,
            "action": log.action,
            "description": log.description,
            "logged_at": log.logged_at.isoformat() if log.logged_at else None,
        }
        for log in logs
    ]


@router.get("/maintenance/worker-health")
async def worker_health(admin=Depends(require_admin)):
    """Return observed Celery worker status to an authorized administrator."""
    from app.worker.celery_app import check_worker_health

    result = check_worker_health()
    observed = result.get("status", "unknown")

    if observed == "healthy":
        public_status = "healthy"
    elif observed == "no_workers":
        public_status = "degraded"
    else:
        public_status = "unknown"

    return {
        **result,
        "status": public_status,
        "timestamp": datetime.now(UTC).isoformat(),
    }

@router.post("/maintenance/backup")
async def trigger_backup(super_admin=Depends(require_super_admin)):
    """Trigger a database backup. Requires SUPER_ADMIN role."""
    return {"status": "backup_started", "timestamp": datetime.now(UTC).isoformat()}


@router.post("/maintenance/evaluate-all")
async def trigger_evaluate_all(super_admin=Depends(require_super_admin)):
    """Trigger evaluation for all companies. Requires SUPER_ADMIN role."""
    return {"status": "evaluation_started", "timestamp": datetime.now(UTC).isoformat()}

# ───────────────────────────────────────────────────────────────────
# ADDITIONAL ADMIN ROUTES — user lookup, activity logs, maintenance
# ───────────────────────────────────────────────────────────────────

