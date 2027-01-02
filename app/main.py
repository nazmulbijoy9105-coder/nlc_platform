"""
app/main.py — NEUM LEX COUNSEL
FastAPI application entry point.

Responsibilities:
  - App factory (create_app)
  - Middleware: CORS, request ID, structured logging, rate limiting, security headers
  - Router registration: all 9 routers mounted under /api/v1
  - Startup/shutdown lifespan events
  - Global exception handlers
  - OpenAPI schema customisation

AI Constitution compliance:
  - All routes require authentication (no public endpoints except /health and /auth)
  - Request IDs on every response for audit trail correlation
  - Structured logs include user_id, company_id, request_id on every line
"""

from __future__ import annotations

import os as _os
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import structlog
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import (
    admin,
    auth,
    calendar,
    commercial,
    companies,
    documents,
    filings,
    finance,
    health,
    legal_provenance,
    mcp,
    legal_traceability,
    notifications,
    portfolio_compliance,
    rescue,
    rjsc_forms,
    rules,
    subscriptions,
    webhooks,
)
from app.core.config import get_settings
from app.core.sentry import sentry_before_send
from app.tasks.scheduler import start_scheduler, stop_scheduler

if TYPE_CHECKING:
    from collections.abc import Callable

logger = structlog.get_logger(__name__)
settings = get_settings()

# ---------------------------------------------------------------------------
# Lifespan — startup & shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: verify DB connectivity, warm rule engine singleton, log ready.
    Shutdown: flush structlog, close DB pool.
    """
    # ---- STARTUP ----
    logger.info(
        "nlc_api_starting",
        version=settings.app_version,
        environment=settings.environment,
        debug=(settings.environment == "development"),
    )

    # Verify DB is reachable
    try:
        from app.models.database import engine
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        from app.models.database import verify_runtime_database_role
        await verify_runtime_database_role()
        from app.models.database import AsyncSessionLocal, set_catalog_context
        from app.rule_engine.deadline_repository import load_deadline_registry
        deadline_as_of = datetime.now(ZoneInfo("Asia/Dhaka")).date()
        async with AsyncSessionLocal() as deadline_session:
            await set_catalog_context(deadline_session)
            deadline_definitions = await load_deadline_registry(
                deadline_session, as_of=deadline_as_of
            )
        logger.info(
            "deadline_registry_ready",
            definitions=len(deadline_definitions),
        )
        logger.info("db_connectivity_ok", runtime_role_verified=True)
    except Exception as e:
        logger.error("db_connectivity_failed", error=str(e))
        raise RuntimeError(f"Cannot connect to database on startup: {e}")


    # Schema changes and legal-rule seeding are explicit release operations.
    # The API runtime role has no DDL privileges and must never mutate the
    # statutory corpus or reset administrator credentials at process startup.

    # Verify Redis/Celery broker is reachable (non-fatal — workers may not be up yet)
    try:
        import redis.asyncio as aioredis
        r = aioredis.from_url(settings.redis_url, socket_connect_timeout=3)
        await r.ping()
        await r.aclose()
        logger.info("redis_connectivity_ok")
    except Exception as e:
        logger.warning("redis_connectivity_failed", error=str(e), note="Celery tasks will fail until Redis is available")

    # Verify the rule-engine factory can construct an isolated evaluator.
    # Per-request instances are required because NLCRuleEngine stores mutable
    # evaluation state and must never be shared across concurrent companies.
    try:
        from app.core.dependencies import get_rule_engine
        engine_instance = get_rule_engine()
        logger.info("rule_engine_factory_ready", engine=type(engine_instance).__name__)
    except Exception as e:
        logger.warning("rule_engine_factory_init_failed", error=str(e))

    # Start the scheduler inside the application lifespan. FastAPI ignores
    # legacy on_event handlers when a lifespan context is configured.
    await start_scheduler()
    logger.info("nlc_api_ready", host="0.0.0.0", port=8000)

    yield  # application runs here

    # ---- SHUTDOWN ----
    logger.info("nlc_api_shutting_down")
    try:
        await stop_scheduler()
        logger.info("scheduler_stopped")
    except Exception as e:
        logger.warning("scheduler_stop_error", error=str(e))
    try:
        from app.models.database import engine
        await engine.dispose()
        logger.info("db_pool_closed")
    except Exception as e:
        logger.warning("db_pool_close_error", error=str(e))

    logger.info("nlc_api_stopped")


# ---------------------------------------------------------------------------
# Middleware: Request ID injection
# ---------------------------------------------------------------------------

class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Inject a unique X-Request-ID on every request/response.
    Used to correlate logs, user_activity_logs, and error reports.
    Accepts client-supplied X-Request-ID if present, otherwise generates one.
    """
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id

        # Bind to structlog context for this request
        structlog.contextvars.bind_contextvars(request_id=request_id)

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id

        structlog.contextvars.unbind_contextvars("request_id")
        return response  # type: ignore


# ---------------------------------------------------------------------------
# Middleware: Access logging
# ---------------------------------------------------------------------------

class AccessLogMiddleware(BaseHTTPMiddleware):
    """
    Structured access log on every request: method, path, status, duration_ms.
    Skips /health to avoid log noise.
    """
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path.startswith("/api/v1/health/live"):
            return await call_next(request)  # type: ignore

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
            request_id=getattr(request.state, "request_id", "-"),
        )
        return response  # type: ignore


# ---------------------------------------------------------------------------
# Middleware: Security headers
# ---------------------------------------------------------------------------

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Adds security headers to every response:
      - Strict-Transport-Security (HSTS)
      - X-Content-Type-Options: nosniff
      - X-Frame-Options: DENY
      - Referrer-Policy: strict-origin-when-cross-origin
      - Content-Security-Policy (API only — no browser rendering)
      - Cache-Control: no-store for API responses (avoid caching sensitive data)
    """
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        if settings.is_production_runtime:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
        return response  # type: ignore




class RedactedUnhandledExceptionMiddleware:
    """Catch unexpected HTTP exceptions before the ASGI server logs frame locals.

    ServerErrorMiddleware/ASGI server tracebacks can include request scope locals,
    including Authorization and Cookie headers. Keep the application log minimal;
    Sentry receives the exception only through the configured scrubber.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        except Exception as exc:
            state = scope.get("state") or {}
            request_id = state.get("request_id") or str(uuid.uuid4())
            logger.error(
                "unhandled_exception",
                path=scope.get("path", ""),
                method=scope.get("method", ""),
                request_id=request_id,
                error_type=type(exc).__name__,
            )
            try:
                import sentry_sdk
                sentry_sdk.capture_exception(exc)
            except Exception:
                # Error reporting must never replace the safe HTTP response.
                pass

            headers = {
                "X-Request-ID": request_id,
                "Cache-Control": "no-store, no-cache, must-revalidate",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "strict-origin-when-cross-origin",
            }
            if settings.is_production_runtime:
                headers["Strict-Transport-Security"] = (
                    "max-age=31536000; includeSubDomains; preload"
                )
            response = JSONResponse(
                status_code=500,
                content={
                    "error": True,
                    "status_code": 500,
                    "detail": (
                        "An unexpected error occurred. Please contact NLC support "
                        "with your request ID."
                    ),
                    "request_id": request_id,
                },
                headers=headers,
            )
            await response(scope, receive, send)



# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

async def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Standardised error envelope for all HTTPExceptions."""
    request_id = getattr(request.state, "request_id", None)
    logger.warning(
        "http_exception",
        status=exc.status_code,  # type: ignore
        detail=exc.detail,  # type: ignore
        path=request.url.path,
        request_id=request_id,
    )
    return JSONResponse(
        status_code=exc.status_code,  # type: ignore
        content={
            "error": True,
            "status_code": exc.status_code,  # type: ignore
            "detail": exc.detail,  # type: ignore
            "request_id": request_id,
        },
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Pydantic v2 validation errors — flatten into readable list."""
    request_id = getattr(request.state, "request_id", None)
    errors = []
    for error in exc.errors():
        errors.append({
            "field": " → ".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        })
    logger.info(
        "validation_error",
        path=request.url.path,
        errors=errors,
        request_id=request_id,
    )
    return JSONResponse(
        status_code=422,
        content={
            "error": True,
            "status_code": 422,
            "detail": "Request validation failed",
            "errors": errors,
            "request_id": request_id,
        },
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unexpected 500s. Never leaks stack traces to client."""
    request_id = getattr(request.state, "request_id", None)
    # Do not emit exception locals: request scope locals can contain
    # Authorization/Cookie headers. Sentry retains a separately scrubbed trace.
    logger.error(
        "unhandled_exception",
        path=request.url.path,
        method=request.method,
        request_id=request_id,
        error_type=type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "status_code": 500,
            "detail": "An unexpected error occurred. Please contact NLC support with your request ID.",
            "request_id": request_id,
        },
    )


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


# ── Sentry Error Monitoring ──────────────────────────────────────
_sentry_dsn = _os.environ.get("SENTRY_DSN", "")
if _sentry_dsn:
    try:
        import sentry_sdk
        sentry_sdk.init(
            dsn=_sentry_dsn,
            environment=_os.environ.get("ENVIRONMENT", "development"),
            traces_sample_rate=0.1,
            send_default_pii=False,
            before_send=sentry_before_send,
        )
        print("Sentry initialized")
    except Exception as _sentry_err:
        print(f"Sentry disabled: {_sentry_err}")

def create_app() -> FastAPI:
    app = FastAPI(
        title="Neum Lex Counsel — RJSC Compliance Intelligence Platform",
        description=(
            "Bangladesh Companies Act 1994 compliance engine. "
            "ILRMF rule-based scoring, AI-assisted document drafting, "
            "corporate rescue management, and revenue pipeline tracking."
        ),
        version=settings.app_version,
        openapi_url=None if settings.is_production_runtime else "/api/v1/openapi.json",
        docs_url=None if settings.is_production_runtime else "/api/v1/docs",
        redoc_url=None if settings.is_production_runtime else "/api/v1/redoc",
        lifespan=lifespan,
        contact={
            "name": "Neum Lex Counsel",
            "email": "tech@neumlexcounsel.com",
        },
        license_info={"name": "Proprietary — NLC Internal Use Only"},
    )

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # CORS — allow all nlc-frontend Vercel deployments + localhost dev
    # ------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Requested-With", "MCP-Protocol-Version"],
        expose_headers=["X-Request-ID", "X-Total-Count", "X-Page", "X-Page-Size", "MCP-Protocol-Version"],
        max_age=3600,
    )

    # ------------------------------------------------------------------
    # Custom middleware (order matters — outermost = last added)
    # ------------------------------------------------------------------
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    # Catch unexpected errors before the ASGI server can emit frame locals.
    app.add_middleware(RedactedUnhandledExceptionMiddleware)
    # ------------------------------------------------------------------
    # Exception handlers
    # ------------------------------------------------------------------
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore
    app.add_exception_handler(Exception, unhandled_exception_handler)
    # Rate limiting (audit finding F-02): publish the shared auth limiter on
    # app.state and convert breaches into 429 responses with Retry-After
    # headers instead of unhandled 500s.
    app.state.limiter = auth.limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # ------------------------------------------------------------------
    # Routers
    # ------------------------------------------------------------------
    API_PREFIX = "/api/v1"

    # Health — no auth required
    app.include_router(health.router, prefix=API_PREFIX, tags=["Health"])

    # MCP — authenticated, stateless, read-only legal-rule catalogue tools.
    app.include_router(mcp.router, prefix=API_PREFIX, tags=["MCP"])

    # Auth — no auth on login endpoints, 2FA endpoints are semi-protected
    app.include_router(auth.router, prefix=f"{API_PREFIX}/auth", tags=["Authentication"])

    # Protected routes — all require valid JWT
    app.include_router(companies.router,  prefix=f"{API_PREFIX}/companies",  tags=["Companies"])
    app.include_router(portfolio_compliance.router, prefix=API_PREFIX, tags=["Portfolio Compliance"])
    app.include_router(filings.router,    prefix=f"{API_PREFIX}/filings",    tags=["Filings"])
    app.include_router(rescue.router,     prefix=f"{API_PREFIX}/rescue",     tags=["Corporate Rescue"])
    app.include_router(documents.router,  prefix=f"{API_PREFIX}/documents",  tags=["Documents"])
    app.include_router(commercial.router, prefix=f"{API_PREFIX}/commercial", tags=["Commercial"])
    app.include_router(finance.router, prefix=f"{API_PREFIX}/finance", tags=["Finance & Billing"])
    app.include_router(subscriptions.router, prefix=f"{API_PREFIX}/subscriptions", tags=["Subscriptions & Entitlements"])
    app.include_router(rjsc_forms.router, prefix=f"{API_PREFIX}/rjsc-forms", tags=["RJSC Forms"])
    app.include_router(calendar.router, prefix=API_PREFIX, tags=["Compliance Calendar"])
    app.include_router(legal_provenance.router, prefix=API_PREFIX, tags=["Legal Source Provenance"])
    app.include_router(legal_traceability.router, prefix=API_PREFIX, tags=["Legal Rule Traceability"])
    app.include_router(rules.router,      prefix=f"{API_PREFIX}/rules",      tags=["Legal Rules"])
    app.include_router(admin.router,      prefix=f"{API_PREFIX}/admin",      tags=["Admin"])
    app.include_router(notifications.router, prefix=f"{API_PREFIX}/notifications", tags=["Notifications"])
    app.include_router(webhooks.router, prefix=f"{API_PREFIX}/webhooks", tags=["Webhooks"])

    # ------------------------------------------------------------------
    # Root service descriptor. HEAD is registered explicitly: FastAPI's
    # @app.get does not auto-answer HEAD, so platform port-scan probes
    # (Render "No open ports detected, continuing to scan...") and any
    # uptime monitor defaulting to HEAD see 405 and retry with GET,
    # delaying open-port detection on every deploy.
    # ------------------------------------------------------------------
    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def root():
        return {
            "service": "Neum Lex Counsel API",
            "version": settings.app_version,
            "docs": "/api/v1/docs" if not settings.is_production_runtime else "disabled in production",
            "health": "/api/v1/health/live",
        }

    # Metrics are intentionally unavailable in production until an
    # authenticated metrics gateway is implemented. Non-production opt-in only.
    metrics_enabled = settings.METRICS_ENABLED
    if metrics_enabled and not settings.is_production_runtime:
        try:
            from prometheus_fastapi_instrumentator import Instrumentator
            Instrumentator().instrument(app).expose(app, endpoint="/metrics")
        except ImportError:
            pass  # prometheus not installed

    return app


# ---------------------------------------------------------------------------
# WSGI/ASGI entrypoint
# ---------------------------------------------------------------------------
app = create_app()
