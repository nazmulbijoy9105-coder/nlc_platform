"""
tests/conftest.py — Pytest Fixtures
NEUM LEX COUNSEL

Provides fixtures for:
  - Database: async test engine, async session, RLS bypass
  - Auth: JWT tokens for every role (super_admin, admin_staff, legal_staff, client)
  - Factory functions: companies, users, AGMs, audits, compliance flags
  - Rule engine: pre-initialised engine + clean CompanyProfile builder
  - HTTP client: FastAPI TestClient + authenticated async client
  - Mocks: Celery tasks (eager), AI provider, AWS S3, SES

Test database strategy:
  - Uses separate database: nlc_test (must exist before running tests)
  - DATABASE_URL_TEST env var, else local nlc_test (never derived from DATABASE_URL)
  - Each test gets a transaction that is rolled back — no cleanup needed
  - Alembic migrations run once per session (not per test)
  - If local nlc_app_role authentication requires a password, set APP_DATABASE_URL
    to the complete password-authenticated URL; the passwordless default is for
    local trust-authenticated PostgreSQL/CI only.

Usage:
  pytest tests/                            # All tests
  pytest tests/unit/test_rule_engine.py    # Unit tests only
  pytest tests/ -k "test_agm"              # Filter by name
  pytest tests/ -v --tb=short              # Verbose with short tracebacks
  pytest tests/ --co -q                    # List tests without running
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import date, timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from types import SimpleNamespace
import pytest_asyncio
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url as _make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

# Ensure app is importable (adjust sys.path if tests run outside Docker)
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Force test environment before any app imports
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("LOG_LEVEL", "WARNING")

# ---------------------------------------------------------------------------
# Test database URL
# ---------------------------------------------------------------------------

def _get_test_db_url() -> str:
    """Test DB URL. Never derived from DATABASE_URL (it may be production)."""
    return os.getenv(
        "DATABASE_URL_TEST",
        "postgresql+asyncpg://nlc_user:nlc_password@localhost:5432/nlc_test",
    )


TEST_DATABASE_URL = _get_test_db_url()

# All ordinary application/test sessions use the restricted runtime identity.
# The separate TEST_DATABASE_URL is reserved for disposable-cluster bootstrap
# (role creation and idempotent seed setup), never ORM test sessions.
TEST_DATABASE_APP_URL = os.environ.get(
    "APP_DATABASE_URL",
    "postgresql+asyncpg://nlc_app_role@localhost:5432/nlc_test",
).strip()

assert _make_url(TEST_DATABASE_URL).host in ("localhost", "127.0.0.1"), \
    "tests must run against a local database"
_app_test_url = _make_url(TEST_DATABASE_APP_URL)
_admin_test_url = _make_url(TEST_DATABASE_URL)
assert _app_test_url.host in ("localhost", "127.0.0.1"), \
    "application test connection must be local"
assert _app_test_url.database == _admin_test_url.database, \
    "application and bootstrap test connections must target the same database"
assert _app_test_url.username == "nlc_app_role", \
    "ordinary test sessions must use the restricted nlc_app_role identity"
os.environ["DATABASE_URL"] = TEST_DATABASE_APP_URL

# Local-only Alembic migration identity. Never used by the application engine.
# It must be NOSUPERUSER/NOBYPASSRLS and have explicit SET-only membership in
# nlc_migration_owner; migrations assume that NOLOGIN owner role rather than
# making the login a database owner. Validated lazily for pure unit tests.
TEST_DATABASE_MIGRATION_URL = os.environ.get(
    "DATABASE_URL_TEST_MIGRATION", ""
).strip()


def _require_test_migration_url() -> str:
    """Validate the migration identity; DB fixtures call this lazily."""
    if not TEST_DATABASE_MIGRATION_URL:
        raise RuntimeError(
            "DATABASE_URL_TEST_MIGRATION is required for local test migrations"
        )
    _app_url = _make_url(TEST_DATABASE_URL)
    _migration_url = _make_url(TEST_DATABASE_MIGRATION_URL)
    assert _migration_url.host in ("localhost", "127.0.0.1"), (
        "test migration connection must be local"
    )
    assert _migration_url.database == _app_url.database, (
        "application and migration connections must target the same database"
    )
    assert _migration_url.username == "nlc_migration_user", (
        "test migrations must use the restricted nlc_migration_user login"
    )
    assert _migration_url.username != _make_url(TEST_DATABASE_APP_URL).username, (
        "application and migration identities must be separate"
    )
    return TEST_DATABASE_MIGRATION_URL

# Test-only HMAC key. Never use this value in production.
# Keep the exact key used by the CI migration/bootstrap step. Replacing
# it here makes every signed RLS principal unverifiable because PostgreSQL
# stores the original key in nlc_private.rls_signing_key. Local runs get a
# deterministic test-only fallback only when no key was supplied.
TEST_RLS_HMAC_SECRET = os.environ.get(
    "NLC_RLS_HMAC_SECRET",
    "nlc-test-only-hmac-secret-not-for-production-2026",
).strip()
assert len(TEST_RLS_HMAC_SECRET) >= 32
os.environ.setdefault("NLC_RLS_HMAC_SECRET", TEST_RLS_HMAC_SECRET)
os.environ.setdefault("JWT_SECRET_KEY", "ci-only-" + "x" * 40)


# ---------------------------------------------------------------------------
# Event loop (session-scoped for async fixtures)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Session-scoped event loop — required for session-scoped async fixtures."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Database engine (session-scoped — created once)
# ---------------------------------------------------------------------------




@pytest_asyncio.fixture
async def migration_db(test_engine):
    """Transaction-scoped session using the controlled migration-owner identity.

    Migration provenance tables are intentionally not readable by the runtime
    application role. Tests that inspect immutable migration before-images must
    use the dedicated migration login and assume its NOLOGIN owner role.
    """
    migration_url = _require_test_migration_url()
    engine = create_async_engine(migration_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            async with connection.begin():
                identity = await connection.execute(
                    text("SELECT session_user, current_user")
                )
                session_user, current_user = identity.one()
                if session_user != "nlc_migration_user" or current_user != "nlc_migration_user":
                    pytest.fail(
                        "migration_db must log in as nlc_migration_user before SET ROLE; "
                        f"observed {session_user!r}/{current_user!r}"
                    )
                await connection.execute(text("SET LOCAL ROLE nlc_migration_owner"))
                active_role = await connection.scalar(text("SELECT current_user"))
                if active_role != "nlc_migration_owner":
                    pytest.fail(f"migration_db could not assume nlc_migration_owner: {active_role!r}")
                session = AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                try:
                    yield session
                finally:
                    await session.close()
    finally:
        await engine.dispose()


TEST_DATABASE_AUDIT_URL = os.environ.get(
    "DATABASE_URL_TEST_AUDIT",
    "postgresql+asyncpg://nlc_ci_audit_role@localhost:5432/nlc_test",
).strip()


@pytest_asyncio.fixture
async def audit_db(test_engine):
    """Connect as the dedicated read-only audit login, never via app-role SET ROLE."""
    bootstrap_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    try:
        async with bootstrap_engine.connect() as bootstrap:
            role_exists = await bootstrap.scalar(
                text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='nlc_ci_audit_role')")
            )
    finally:
        await bootstrap_engine.dispose()
    if not role_exists:
        if os.getenv("CI", "").lower() == "true":
            pytest.fail("CI must provision nlc_ci_audit_role as a separate login")
        pytest.skip("nlc_ci_audit_role is provisioned by the CI integration database setup")

    audit_url = _make_url(TEST_DATABASE_AUDIT_URL)
    assert audit_url.host in ("localhost", "127.0.0.1"), "audit test connection must be local"
    assert audit_url.database == _make_url(TEST_DATABASE_URL).database
    assert audit_url.username == "nlc_ci_audit_role", "audit tests must connect as the audit identity"
    engine = create_async_engine(TEST_DATABASE_AUDIT_URL, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            async with connection.begin():
                identity = await connection.execute(text("SELECT session_user, current_user"))
                session_user, current_user = identity.one()
                if session_user != "nlc_ci_audit_role" or current_user != "nlc_ci_audit_role":
                    pytest.fail(
                        "audit_db must use the dedicated audit login without role switching; "
                        f"observed {session_user!r}/{current_user!r}"
                    )
                session = AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                try:
                    yield session
                finally:
                    await session.close()
    finally:
        await engine.dispose()


@pytest_asyncio.fixture(scope="session")
async def test_engine(request):
    _require_test_migration_url()
    """
    Async engine pointing at nlc_test database.
    NullPool ensures no connection leaks between tests.
    """
    # Ordinary ORM fixtures use TEST_DATABASE_APP_URL (nlc_app_role), so RLS
    # remains active by default. Alembic and the narrowly-scoped owner-only
    # ALTER TABLE fixture use TEST_DATABASE_MIGRATION_URL and explicitly assume
    # nlc_migration_owner; the bootstrap TEST_DATABASE_URL is never used by ORM sessions.
    engine = create_async_engine(
        TEST_DATABASE_APP_URL,
        echo=False,
        poolclass=NullPool,
    )

    # These files prove tenant authorization and must never silently skip in CI.
    security_test_files = {"test_rjsc_forms_idor.py", "test_service_data_leak.py"}
    security_tests_selected = any(
        getattr(item, "path", None) is not None
        and item.path.name in security_test_files
        for item in request.session.items
    )
    ci_security_run = os.getenv("CI", "").lower() == "true" and security_tests_selected

    # Run migrations on test DB
    try:
        async with engine.begin() as conn:
            # Quick connectivity check
            await conn.execute(text("SELECT 1"))
    except Exception as e:
        message = f"Test database not reachable: {e}. Run: make migrate (test DB)"
        if ci_security_run or (
            os.getenv("CI", "").lower() == "true"
            and os.getenv("DATABASE_URL_TEST")
        ):
            pytest.fail(message, pytrace=False)
        pytest.skip(message)

    # Build/upgrade schema from migrations (idempotent: no-op when already at head).
    # Subprocess avoids event-loop clashes with the async alembic/env.py.
    import subprocess
    import sys
    from pathlib import Path

    db_name = _make_url(TEST_DATABASE_URL).database or ""
    assert db_name.endswith("_test"), f"refusing to migrate non-test DB: {db_name!r}"
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=Path(__file__).resolve().parent.parent,
        env={
            **os.environ,
            "DATABASE_URL": TEST_DATABASE_URL,
            "MIGRATION_DATABASE_URL": TEST_DATABASE_MIGRATION_URL,
            "NLC_RLS_HMAC_SECRET": TEST_RLS_HMAC_SECRET,
            "NLC_ATOMIC_MIGRATION_CHAIN": "0",
        },
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        pytest.fail(f"alembic upgrade head failed:\n{proc.stdout}\n{proc.stderr}", pytrace=False)

    # Prove the isolated test database is at the repository's single Alembic
    # head before loading fixtures or executing integration tests.
    heads_proc = subprocess.run(
        [sys.executable, "-m", "alembic", "heads"],
        cwd=Path(__file__).resolve().parent.parent,
        env={
            **os.environ,
            "DATABASE_URL": TEST_DATABASE_URL,
            "MIGRATION_DATABASE_URL": TEST_DATABASE_MIGRATION_URL,
            "NLC_RLS_HMAC_SECRET": TEST_RLS_HMAC_SECRET,
            "NLC_ATOMIC_MIGRATION_CHAIN": "0",
        },
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if heads_proc.returncode != 0:
        pytest.fail(f"alembic heads failed:\n{heads_proc.stdout}\n{heads_proc.stderr}", pytrace=False)
    head_revisions = [
        line.split()[0]
        for line in heads_proc.stdout.splitlines()
        if "(head)" in line.split()
    ]
    if len(head_revisions) != 1:
        pytest.fail(
            f"Expected exactly one Alembic head, found {head_revisions!r}: "
            f"{heads_proc.stdout}",
            pytrace=False,
        )

    current_proc = subprocess.run(
        [sys.executable, "-m", "alembic", "current"],
        cwd=Path(__file__).resolve().parent.parent,
        env={
            **os.environ,
            "DATABASE_URL": TEST_DATABASE_URL,
            "MIGRATION_DATABASE_URL": TEST_DATABASE_MIGRATION_URL,
            "NLC_RLS_HMAC_SECRET": TEST_RLS_HMAC_SECRET,
            "NLC_ATOMIC_MIGRATION_CHAIN": "0",
        },
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if current_proc.returncode != 0:
        pytest.fail(f"alembic current failed:\n{current_proc.stdout}\n{current_proc.stderr}", pytrace=False)
    if head_revisions[0] not in current_proc.stdout:
        pytest.fail(
            "Test database is not at Alembic head "
            f"{head_revisions[0]!r}: {current_proc.stdout}",
            pytrace=False,
        )

    # Use the repository's existing idempotent seeder, not a parallel fixture
    # implementation. It inserts missing rule IDs and preserves existing
    # catalogue edits; it is scoped to the local *_test database URL above.
    seed_proc = subprocess.run(
        [sys.executable, "scripts/seed_rules.py", "--apply"],
        cwd=Path(__file__).resolve().parent.parent,
        env={
            **os.environ,
            "DATABASE_URL": TEST_DATABASE_URL,
            "NLC_RLS_HMAC_SECRET": TEST_RLS_HMAC_SECRET,
            "NLC_ALLOW_DEVELOPMENT_RULE_SEED": "true",
            "ENVIRONMENT": "test",
        },
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if seed_proc.returncode != 0:
        pytest.fail(
            f"Rule seeding failed:\n{seed_proc.stdout}\n{seed_proc.stderr}",
            pytrace=False,
        )

    # Normalize the legacy AGM table owner in this disposable test database.
    # The early AGM migration predates the dedicated migration-owner role, so
    # replaying its DDL from migration_owner_db otherwise fails with
    # "must be owner of table agms". Use only the isolated bootstrap identity
    # for this one-time test-schema ownership transfer.
    bootstrap_engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=NullPool,
    )
    try:
        async with bootstrap_engine.begin() as bootstrap_connection:
            await bootstrap_connection.execute(
                text("ALTER TABLE public.agms OWNER TO nlc_migration_owner")
            )
    finally:
        await bootstrap_engine.dispose()

    # Model the narrowly scoped migration-owner role for owner-level trigger
    # tests using the dedicated migration login, not the app role.
    migration_engine = create_async_engine(
        TEST_DATABASE_MIGRATION_URL,
        echo=False,
        poolclass=NullPool,
    )
    try:
        async with migration_engine.begin() as owner_connection:
            await owner_connection.execute(text("SET LOCAL ROLE nlc_migration_owner"))
            await owner_connection.execute(
                text("ALTER TABLE public.payment_allocations OWNER TO nlc_migration_owner")
            )
    finally:
        await migration_engine.dispose()

    yield engine
    await engine.dispose()


# ---------------------------------------------------------------------------
# Privileged migration fixtures — only for migration/audit-contract tests.
# Ordinary application tests continue to use nlc_app_role via test_engine.
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="session")
async def migration_test_engine():
    engine = create_async_engine(
        TEST_DATABASE_MIGRATION_URL,
        echo=False,
        poolclass=NullPool,
    )
    yield engine
    await engine.dispose()


# Privileged migration-owner fixtures for schema/trigger contract tests only.
# Ordinary application tests must continue to use db (nlc_app_role).
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def migration_owner_db() -> AsyncGenerator[AsyncSession, None]:
    """Disposable transaction as the dedicated migration owner, never app role."""
    migration_url = _require_test_migration_url()
    engine = create_async_engine(migration_url, echo=False, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        await connection.execute(text("SET LOCAL ROLE nlc_migration_owner"))
        session = AsyncSession(bind=connection, expire_on_commit=False)
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
            if transaction.is_active:
                await transaction.rollback()
    await engine.dispose()


@pytest_asyncio.fixture
async def migration_owner_engine():
    """Separate migration-login engine for concurrency/ownership integration tests."""
    migration_url = _require_test_migration_url()
    engine = create_async_engine(migration_url, echo=False, poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def migration_owner_company(migration_owner_db: AsyncSession) -> Company:
    """Company fixture created by the migration-owner connection for DDL/trigger tests."""
    from app.models.company import Company
    from app.models.enums import CompanyStatus, RiskBand

    today = date.today()
    company = Company(
        id=uuid.uuid4(),
        company_name="Migration Owner Test Company Ltd",
        registration_number=f"C-MIG-{uuid.uuid4().hex[:8].upper()}",
        incorporation_date=today - timedelta(days=365 * 2),
        registered_address="123 Test Street, Dhaka, Bangladesh",
        company_type="PRIVATE_LIMITED",
        member_count=5,
        financial_year_end=date(2025, 12, 31),
        current_compliance_score=85,
        current_risk_band=RiskBand.GREEN,
        company_status=CompanyStatus.ACTIVE,
        is_active=True,
        is_dormant=False,
        is_fdi_registered=False,
    )
    migration_owner_db.add(company)
    await migration_owner_db.flush()
    return company


@pytest_asyncio.fixture
async def migration_owner_user(migration_owner_db: AsyncSession) -> User:
    """User fixture created by the migration-owner connection for FK-backed tests."""
    from app.core.security import hash_password
    from app.models.enums import UserRole
    from app.models.user import User

    user = User(
        id=uuid.uuid4(),
        email=f"migration_owner_{uuid.uuid4().hex[:8]}@nlctest.com",
        full_name="Migration Owner Test User",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.ADMIN_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    migration_owner_db.add(user)
    await migration_owner_db.flush()
    return user


# ---------------------------------------------------------------------------
# Database session (function-scoped — transaction rolled back after each test)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Async DB session wrapped in a transaction.
    Transaction is rolled back after each test — no cleanup needed.
    Ordinary service tests connect as nlc_app_role with a signed service
    principal and RLS enabled. Tenant-boundary tests use db_for_user.
    """
    from app.models.database import set_admin_context

    async with test_engine.connect() as conn:
        await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False)
        # General fixtures use the signed service principal, but still connect
        # as nlc_app_role with RLS enabled. Tenant-boundary tests use db_for_user.
        await set_admin_context(session)

        yield session

        await session.close()
        await conn.rollback()


# ---------------------------------------------------------------------------
# Security helpers (tokens)
# ---------------------------------------------------------------------------

def _role_user_id(role: str) -> uuid.UUID:
    """Stable per-role user id so api_client can seed a matching DB user."""
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"nlc-test-user-{role}")


def _make_token(role: str, user_id: str | None = None, company_ids: list[str] | None = None) -> str:
    """Generate a real JWT token for testing (uses actual security module)."""
    from app.core.security import create_access_token
    uid = user_id or str(_role_user_id(role))
    email = f"test_{role.lower()}@nlctest.com"
    companies = company_ids or []
    return create_access_token({
        "sub": uid,
        "user_id": uid,
        "email": email,
        "role": role,
        "company_ids": companies,
    })


@pytest.fixture(scope="session")
def super_admin_token() -> str:
    return _make_token("SUPER_ADMIN")


@pytest.fixture(scope="session")
def admin_token() -> str:
    return _make_token("ADMIN_STAFF")


@pytest.fixture(scope="session")
def legal_token() -> str:
    return _make_token("LEGAL_STAFF")


@pytest.fixture(scope="session")
def client_token(sample_company_id) -> str:
    return _make_token("CLIENT_DIRECTOR", company_ids=[sample_company_id])


@pytest.fixture(scope="session")
def client_view_token(sample_company_id) -> str:
    return _make_token("CLIENT_VIEW_ONLY", company_ids=[sample_company_id])


@pytest.fixture(scope="session")
def sample_company_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Auth headers helpers
# ---------------------------------------------------------------------------

@pytest.fixture
def super_admin_headers(super_admin_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {super_admin_token}"}


@pytest.fixture
def admin_headers(admin_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def legal_headers(legal_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {legal_token}"}


@pytest.fixture
def client_headers(client_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {client_token}"}


# ---------------------------------------------------------------------------
# HTTP Client (FastAPI TestClient)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def api_client(db) -> AsyncGenerator[AsyncClient, None]:
    """
    Async HTTP client wired to FastAPI app.
    DB session is overridden to use test transaction.
    Celery tasks are mocked to run eagerly (no worker needed).
    """
    from app.core.dependencies import get_db, get_db_for_user
    from app.core.security import decode_token
    from app.main import create_app
    from app.models.database import (
        _set_signed_rls_principal,
        get_db as auth_get_db,
        set_auth_context,
        set_rls_context,
    )
    from app.models.enums import UserRole
    from app.models.user import User

    # Seed one DB user per role so role tokens resolve in get_current_user.
    for _role in UserRole:
        _uid = _role_user_id(_role.value)
        if await db.get(User, _uid) is None:
            db.add(User(
                id=_uid,
                email=f"seed_{_role.value.lower()}@nlctest.com",
                full_name=f"Seed {_role.value}",
                password_hash="!seeded-no-login",
                role=_role,
                is_active=True,
                totp_enabled=False,
            ))
    await db.flush()

    app = create_app()

    # Preserve the production RLS boundary while reusing the test transaction.
    # The old blanket override yielded an unscoped session, so authenticated
    # requests saw no signed principal and returned 401/RLS-denied rows.
    async def _override_user_db(request: Request):
        authorization = request.headers.get("authorization", "")
        token = authorization[7:] if authorization.startswith("Bearer ") else ""
        payload = decode_token(token, expected_type="access") if token else None
        principal = (
            payload.get("sub") or payload.get("user_id")
            if isinstance(payload, dict)
            else None
        )
        if principal:
            await set_rls_context(db, str(principal))
        else:
            await _set_signed_rls_principal(db, "ANONYMOUS")
        yield db

    async def _override_auth_db():
        await set_auth_context(db)
        yield db

    app.dependency_overrides[get_db] = _override_user_db
    app.dependency_overrides[get_db_for_user] = _override_user_db
    app.dependency_overrides[auth_get_db] = _override_auth_db

    # Patch Celery tasks to be no-ops
    with patch("app.worker.tasks.evaluate_company_compliance.apply_async", return_value=MagicMock(id="test-task")), \
         patch("app.worker.tasks.generate_ai_document_async.apply_async", return_value=MagicMock(id="test-task")), \
         patch("app.worker.tasks.render_pdf.apply_async", return_value=MagicMock(id="test-task")):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client


# ---------------------------------------------------------------------------
# Rule Engine
# ---------------------------------------------------------------------------

@pytest.fixture
def rule_engine(monkeypatch):
    """
    Controlled engine fixture for rule-module behaviour tests.

    These tests exercise candidate evaluation/scoring mechanics under an
    explicitly simulated counsel-approved release. Production approval state
    is tested separately and remains empty/fail-closed in the real module.
    """
    import app.rule_engine.engine as engine_module
    import canonical_architecture.legal_proposition as legal_proposition_module

    catalogue = frozenset(engine_module.RJSC_IN_SCOPE_RULE_IDS)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", catalogue)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", catalogue)
    monkeypatch.setattr(
        engine_module, "_TEST_SYNTHETIC_RELEASE_CONTEXT", True, raising=False
    )
    # The evaluator imports these helpers locally at evaluation time. Patch
    # their defining module, not the engine module (which no longer exports
    # incidental aliases). This fixture is test-only; production still uses
    # persisted legal-proposition snapshots and the real approval gate.
    monkeypatch.setattr(
        legal_proposition_module,
        "proposition_authorization_status",
        lambda _rule_id, **_kwargs: {
            "status": "RECONCILE" if _rule_id == "DIR-007" else "AUTHORIZED",
            "authorized": _rule_id != "DIR-007",
            "reason": (
                "CONFLICTING_SECTION_ANCHORS"
                if _rule_id == "DIR-007"
                else "SYNTHETIC_TEST_FIXTURE"
            ),
        },
    )
    monkeypatch.setattr(
        legal_proposition_module,
        "temporal_resolution_for_company_evaluation",
        lambda _proposition, _company: {
            "status": "SELECTED",
            "event_date": "2026-01-01",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        },
    )
    monkeypatch.setattr(
        legal_proposition_module,
        "assess_proposition_application",
        lambda *_args, **_kwargs: {"status": "READY_FOR_RULE_EVALUATION"},
    )
    return engine_module.NLCRuleEngine()


# ---------------------------------------------------------------------------
# CompanyProfile builder (test factory)
# ---------------------------------------------------------------------------

@pytest.fixture
def build_profile():
    """
    Factory fixture: returns a function to build CompanyProfile instances.
    All fields have sensible defaults for a fully-compliant company.
    Override specific fields in each test to trigger rules.

    Usage:
        profile = build_profile(agm_held_this_cycle=False)  # triggers AGM default
    """
    from canonical_architecture.legal_proposition import (
        AuthorityReference,
        QualifiedLegalProposition,
        TemporalQualification,
    )

    try:
        from C_rule_engine import CompanyProfile, DirectorChange, ShareTransfer
    except ModuleNotFoundError:
        from app.rule_engine.engine import CompanyProfile

    def _synthetic_source_backed_proposition(rule_id: str):
        source_record_id = f"SYNTHETIC-SOURCE-{rule_id}"
        source_hash = "a" * 64
        return QualifiedLegalProposition(
            rule_id=rule_id,
            revision=1,
            schema_version="test",
            proposition_text="Synthetic legal proposition for isolated engine tests.",
            validation_state="VALIDATED",
            authority=AuthorityReference(
                jurisdiction="BD",
                instrument_title="Synthetic test instrument",
                citation="Synthetic test citation",
                official_uri="https://example.test/instrument",
                source_record_ids=(source_record_id,),
                source_sha256=source_hash,
                authentication_status="VERIFIED_PRIMARY_SOURCE",
            ),
            applicability={"mapping_status": "RESOLVED"},
            conditions=(),
            dependencies=(),
            dependency_mapping_status="RESOLVED",
            temporal=TemporalQualification(
                publication_date=None,
                commencement_date=None,
                effective_from=None,
                effective_to_exclusive=None,
                interval_status="CURRENT",
                rationale="Synthetic test fixture.",
            ),
            exceptions=(),
            interpretive_uncertainty=(),
            uncertainty_assessment_status="ASSESSED",
            evidence_links=(),
            contradictory_evidence=(),
            contradiction_assessment_status="ASSESSED",
            adjudication={
                "_runtime_persisted": True,
                "_runtime_latest_revision": True,
                "_runtime_source_artifacts_verified": True,
            },
            temporal_versions=(
                {
                    "version_id": "test-v1",
                    "source_record_id": source_record_id,
                    "official_uri": "https://example.test/instrument",
                    "source_sha256": source_hash,
                    "transitional_status": "RESOLVED",
                    "legal_effect_status": "CONFIRMED_APPLIES",
                    "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
                    "effective_from": "2020-01-01",
                    "effective_to_exclusive": None,
                },
            ),
        )

    def _build(**overrides) -> CompanyProfile:
        import app.rule_engine.engine as engine_module

        today = date.today()
        defaults = {
            "company_id": str(uuid.uuid4()),
            "company_name": "Test Company Ltd",
            "company_type": "PRIVATE_LIMITED",
            # Pure-engine fixtures model explicit document-backed verification.
            "verified_fact_context": {
                "trade_license_obtained": {"document_id": "doc-tl", "source_reference": "licence:2026"},
                "trade_license_expiry": {"document_id": "doc-tl", "source_reference": "licence:2026"},
                "registered_office_change_date": {"document_id": "doc-office", "source_reference": "office-change:2026"},
                "form_vi_filed": {"document_id": "doc-office", "source_reference": "office-change:2026"},
                "special_resolution_date": {"document_id": "doc-resolution", "source_reference": "resolution:2026"},
                "special_resolution_filed": {"document_id": "doc-resolution", "source_reference": "resolution:2026"},
                "annual_return_filed": {"document_id": "doc-annual-return", "source_reference": "annual-return:2026"},
                "annual_return_content_complete": {"document_id": "doc-annual-return", "source_reference": "annual-return:2026"},
            },
            "verified_fact_keys": frozenset({
                "trade_license_obtained", "trade_license_expiry", "tin_obtained",
                "company_type", "incorporation_date", "member_count", "current_director_count", "last_agm_date",
                "last_audit_signed_date", "last_return_filed_year",
                "first_auditor_appointed", "annual_return_filed", "annual_return_content_complete", "agm_held_this_cycle",
                "members_present_at_agm", "agm_quorum_required",
                "register_of_members_maintained", "register_of_directors_maintained",
                "register_of_charges_maintained", "minutes_book_agm_maintained",
                "minutes_book_board_maintained",
            }),
            "directors_verified": True,
            "directors_verification_evidence_ref": "DIRECTOR-COUNT-TEST",
            "audit_completion_verified": True,
            "audit_completion_evidence_ref": "AUDIT-TEST",
            "annual_return_filing_status_verified": True,
            "annual_return_filing_status_evidence_ref": "RETURN-TEST",
            "register_of_members_maintained": True,
            "register_of_directors_maintained": True,
            "register_of_charges_maintained": True,
            "minutes_book_agm_maintained": True,
            "minutes_book_board_maintained": True,
            # Incorporated 3 years ago — old enough for all deadlines
            "incorporation_date": today - timedelta(days=365 * 3),
            "financial_year_end": date(today.year - 1, 12, 31),
            # AGM — fully compliant
            "agm_count": 3,
            "agm_history_verified": True,
            "agm_history_evidence_ref": "AGM-HISTORY-TEST",
            "agm_history_verified_at": today,
            "agm_history_verified_by": "reviewer-001",
            "last_agm_date": today - timedelta(days=60),
            "agm_held_this_cycle": True,
            "agm_attendance_verified": True,
            "agm_attendance_evidence_ref": "AGM-MINUTES-TEST",
            "agm_quorum_required": 2,
            "agm_quorum_basis_verified": True,
            "agm_quorum_evidence_ref": "AOA-QUORUM-TEST",
            "agm_scheduled_date": None,
            "notice_sent_date": today - timedelta(days=84),  # 21+ days before AGM
            "members_present_at_agm": 3,
            "auditor_reappointed_at_agm": True,
            "auditor_reappointment_verified": True,
            "auditor_reappointment_evidence_ref": "AGM-AUDITOR-TEST",
            "accounts_adopted_at_agm": True,
            # Audit — fully compliant
            "audit_complete": True,
            "last_audit_signed_date": today - timedelta(days=90),
            "audit_in_progress": False,
            # Annual return — fully compliant
            "last_return_filed_year": today.year - 1,
            "unfiled_returns_count": 0,
            "annual_return_filed": True,
            "annual_return_content_complete": True,
            "annual_return_filed_date": today - timedelta(days=30),
            # Directors — no changes pending
            "director_changes": [],
            # Shareholders — no changes
            "shareholder_change_date": None,
            "form_xv_filed": True,
            # Transfers — none
            "share_transfers": [],
            # Office — no change
            "registered_office_change_date": None,
            "form_vi_filed": True,
            # Corporate structure
            "aoa_transfer_restriction": True,
            "has_foreign_shareholder": False,
            "is_dormant": False,
            "is_fdi_registered": False,
            # Registers & certificates
            "maintained_registers": ["members", "directors", "charges", "transfers", "debentures", "minutes_agm", "minutes_board"],
            "agm_minutes_prepared": True,
            "tax_return_filed_for_current_fy": True,
            "advance_tax_q1_paid": True,
            "advance_tax_q2_paid": True,
            "advance_tax_q3_paid": True,
            "advance_tax_q4_paid": True,
            "vat_annual_return_filed_for_fy": True,
            "tin_number": "TIN-TEST-001",
            "trade_license_expiry": today + timedelta(days=200),
            "last_tax_return_filed_year": today.year - 1,
            "last_allotment_date": None,
            # Capital
            "capital_increase_date": None,
            "capital_increase_resolution": True,
            "first_auditor_appointed": True,
            "first_auditor_appointment_date": today - timedelta(days=365 * 3) + timedelta(days=15),
            "first_auditor_appointment_verified": True,
            "first_auditor_appointment_evidence_ref": "FIRST-AUDITOR-APPOINTMENT-TEST",
            "first_auditor_appointment_verified_at": today,
            "first_auditor_appointment_verified_by": "reviewer-001",
            "tin_obtained": True,
            "vat_registered": True,
            "trade_license_obtained": True,
            "form_iii_filed": True,
            "form_iv_filed": True,
            "moa_aoa_filed": True,
            "share_certificates_issued": True,
            "minimum_directors_met": True,
            "paid_up_ge_authorized": True,
            "register_of_directors_interests": True,
            "register_of_contracts": True,
            "worker_compensation_filed": True,
            "bsec_quarterly_report_filed": True,
            "cg_certificate_obtained": True,
            "board_independent_director": True,
            "audit_committee_established": True,
            "current_director_count": 3,
            "factory_license_obtained": True,
            # New fields (Section 95/96/89/181/183/190/93/104/110/222/150)
            "last_board_meeting_date": date.today() - timedelta(days=30),
            "board_meeting_notice_given": True,
            "board_minutes_prepared": True,
            "financial_statements_presented": True,
            "financial_statements_filed": True,
            "books_of_account_kept": True,
            "director_consent_filed": True,
            "director_office_of_profit": False,
            "member_count": 5,
            "business_commencement_declaration_filed": True,
        }
        defaults.update(overrides)
        # Keep fixture appointment evidence consistent with any overridden
        # registration date unless a test explicitly supplies its own date.
        if "first_auditor_appointment_date" not in overrides:
            if defaults.get("first_auditor_appointed") is True and defaults.get("incorporation_date"):
                defaults["first_auditor_appointment_date"] = (
                    defaults["incorporation_date"] + timedelta(days=15)
                )
            else:
                defaults["first_auditor_appointment_date"] = None
        if getattr(engine_module, "_TEST_SYNTHETIC_RELEASE_CONTEXT", False):
            rule_ids = frozenset(engine_module.PRODUCT_SCORING_RULE_IDS)
            if "legal_proposition_registry" not in overrides:
                defaults["legal_proposition_registry"] = {
                    rule_id: _synthetic_source_backed_proposition(rule_id)
                    for rule_id in rule_ids
                }
            if "qualified_legal_reviewer_ids" not in overrides:
                defaults["qualified_legal_reviewer_ids"] = frozenset(
                    {"synthetic-test-reviewer"}
                )
            if "verified_fact_context" not in overrides:
                contexts = dict(defaults.get("verified_fact_context", {}) or {})
                for fact_key in defaults.get("verified_fact_keys", frozenset()) or ():
                    contexts.setdefault(
                        fact_key,
                        {
                            "document_id": f"TEST-EVIDENCE-{fact_key}",
                            "source_reference": f"test://verified/{fact_key}",
                        },
                    )
                defaults["verified_fact_context"] = contexts
        return CompanyProfile(**defaults)

    return _build


@pytest.fixture
def compliant_profile(build_profile):
    """A perfectly compliant company profile — engine should produce 0 flags."""
    return build_profile()


@pytest.fixture
def black_band_profile(build_profile):
    """A maximally non-compliant profile — should trigger BLACK band."""
    today = date.today()
    return build_profile(
        incorporation_date=today - timedelta(days=365 * 5),
        agm_held_this_cycle=False,
        agm_count=0,
        last_agm_date=None,
        audit_complete=False,
        first_auditor_appointed=False,
        first_auditor_appointment_date=None,
        unfiled_returns_count=3,
        annual_return_filed=False,
        agm_held_without_audit=True,
    )


# ---------------------------------------------------------------------------
# DirectorChange and ShareTransfer factory helpers
# ---------------------------------------------------------------------------

@pytest.fixture
def make_director_change():
    """Factory for DirectorChange test objects."""
    try:
        from C_rule_engine import DirectorChange
    except ModuleNotFoundError:
        from app.rule_engine.engine import DirectorChange

    def _make(
        event_type: str = "appointment",
        days_ago: int = 400,
        form_filed: bool | None = False,
        form_filed_days_ago: int | None = None,
        form_filed_verified: bool = True,
        form_filed_evidence_ref: str | None = "evidence://test/form-xii",
        consent_filed: bool | None = None,
        consent_filed_days_ago: int | None = None,
        consent_verified: bool = False,
        consent_evidence_ref: str | None = None,
    ) -> DirectorChange:
        today = date.today()
        filed_date = today - timedelta(days=form_filed_days_ago) if form_filed and form_filed_days_ago else None
        consent_date = today - timedelta(days=consent_filed_days_ago) if consent_filed and consent_filed_days_ago else None
        return DirectorChange(
            director_id=str(uuid.uuid4()),
            event_type=event_type,
            event_date=today - timedelta(days=days_ago),
            form_filed=form_filed,
            form_filed_date=filed_date,
            form_filed_verified=form_filed_verified,
            form_filed_evidence_ref=form_filed_evidence_ref,
            consent_filed=consent_filed,
            consent_filed_date=consent_date,
            consent_verified=consent_verified,
            consent_evidence_ref=consent_evidence_ref,
        )

    return _make


@pytest.fixture
def make_share_transfer():
    """Factory for ShareTransfer test objects."""
    try:
        from C_rule_engine import ShareTransfer
    except ModuleNotFoundError:
        from app.rule_engine.engine import ShareTransfer

    def _make(
        days_ago: int = 30,
        instrument_recorded: bool | None = None,
        stamp_duty_paid: bool | None = None,
        stamp_duty_applicability_verified: bool = False,
        board_approval: bool | None = None,
        share_register_updated: bool | None = None,
        aoa_restriction_apply: bool | None = None,
        board_approval_obtained: bool | None = None,
        stamp_duty_amount: float | None = None,
        form_117_filed: bool | None = None,
        transfer_registered: bool | None = None,
        registration_refused: bool | None = None,
        refusal_notice_sent: bool | None = None,
        instrument_lodged_date: date | None = None,
        articles_clause_evidence_ref: str | None = None,
        refusal_decision_evidence_ref: str | None = None,
        transfer_registration_evidence_ref: str | None = None,
    ) -> ShareTransfer:
        return ShareTransfer(
            transfer_id=str(uuid.uuid4()),
            transfer_date=date.today() - timedelta(days=days_ago),
            instrument_recorded=instrument_recorded,
            stamp_duty_paid=stamp_duty_paid,
            stamp_duty_applicability_verified=stamp_duty_applicability_verified,
            stamp_duty_amount=stamp_duty_amount,
            board_approval=board_approval,
            share_register_updated=share_register_updated,
            aoa_restriction_apply=aoa_restriction_apply,
            board_approval_obtained=board_approval_obtained,
            form_117_filed=form_117_filed,
            transfer_registered=transfer_registered,
            registration_refused=registration_refused,
            refusal_notice_sent=refusal_notice_sent,
            instrument_lodged_date=instrument_lodged_date,
            articles_clause_evidence_ref=articles_clause_evidence_ref,
            refusal_decision_evidence_ref=refusal_decision_evidence_ref,
            transfer_registration_evidence_ref=transfer_registration_evidence_ref,
        )

    return _make


# ---------------------------------------------------------------------------
# DB Model factories (for integration tests)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_company(db: AsyncSession) -> Company:
    """Create a Company row in the test DB."""
    from app.models.company import Company
    from app.models.enums import CompanyStatus, RiskBand

    today = date.today()
    company = Company(
        id=uuid.uuid4(),
        company_name="Test Company Ltd",
        registration_number=f"C-TEST-{uuid.uuid4().hex[:8].upper()}",
        incorporation_date=today - timedelta(days=365 * 2),
        registered_address="123 Test Street, Dhaka, Bangladesh",
        company_type="PRIVATE_LIMITED",
        member_count=5,
        financial_year_end=date(2025, 12, 31),
        current_compliance_score=85,
        current_risk_band=RiskBand.GREEN,
        company_status=CompanyStatus.ACTIVE,
        is_active=True,
        is_dormant=False,
        is_fdi_registered=False,
    )
    db.add(company)
    await db.flush()
    return company


@pytest_asyncio.fixture
async def legal_staff_company_scope(api_client, db: AsyncSession, db_company: Company) -> Company:
    """Assign the persisted LEGAL_STAFF test identity to this company explicitly."""
    db_company.assigned_staff_id = _role_user_id("LEGAL_STAFF")
    await db.flush()
    return db_company


@pytest_asyncio.fixture
async def db_user(db: AsyncSession) -> User:
    """Create a User row in the test DB."""
    from app.core.security import hash_password
    from app.models.enums import UserRole
    from app.models.user import User

    user = User(
        id=uuid.uuid4(),
        email=f"test_{uuid.uuid4().hex[:6]}@nlctest.com",
        full_name="Test User",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.ADMIN_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    db.add(user)
    await db.flush()
    return user


@pytest_asyncio.fixture
async def db_client_user(db: AsyncSession, db_company: Company) -> User:
    """Create a real client identity with membership in exactly db_company."""
    from app.core.security import hash_password
    from app.models.company import CompanyUserAccess
    from app.models.enums import UserRole
    from app.models.user import User

    user = User(
        id=uuid.uuid4(),
        email=f"client_{uuid.uuid4().hex[:8]}@nlctest.com",
        full_name="Tenant A Client",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.CLIENT_DIRECTOR,
        is_active=True,
        totp_enabled=False,
    )
    db.add(user)
    await db.flush()
    db.add(CompanyUserAccess(
        user_id=user.id,
        company_id=db_company.id,
        can_edit=True,
        can_view_financials=True,
        is_active=True,
    ))
    await db.flush()
    return user


@pytest_asyncio.fixture
async def db_other_company(db: AsyncSession) -> Company:
    """Create a second real tenant with no membership for db_client_user."""
    from app.models.company import Company
    from app.models.enums import CompanyStatus, RiskBand

    today = date.today()
    company = Company(
        id=uuid.uuid4(),
        company_name="Other Tenant Ltd",
        registration_number=f"C-OTHER-{uuid.uuid4().hex[:8].upper()}",
        incorporation_date=today - timedelta(days=365 * 2),
        registered_address="456 Other Street, Dhaka, Bangladesh",
        company_type="PRIVATE_LIMITED",
        financial_year_end=date(2025, 12, 31),
        current_compliance_score=70,
        current_risk_band=RiskBand.YELLOW,
        company_status=CompanyStatus.ACTIVE,
        is_active=True,
        is_dormant=False,
        is_fdi_registered=False,
    )
    db.add(company)
    await db.flush()
    return company


@pytest_asyncio.fixture
async def db_super_admin(db: AsyncSession) -> User:
    """Create a Super Admin user in the test DB."""
    from app.core.security import hash_password
    from app.models.enums import UserRole
    from app.models.user import User

    user = User(
        id=uuid.uuid4(),
        email=f"superadmin_{uuid.uuid4().hex[:6]}@nlctest.com",
        full_name="Super Admin",
        password_hash=hash_password("SuperSecret123!"),
        role=UserRole.SUPER_ADMIN,
        is_active=True,
        totp_enabled=False,
    )
    db.add(user)
    await db.flush()
    return user


# ---------------------------------------------------------------------------
# Celery mock (eager execution in tests)
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def mock_celery_tasks(monkeypatch):
    """
    Auto-used fixture: all Celery task.apply_async() calls become no-ops.
    Prevents tests from needing a running worker.
    Tests that need to verify task dispatch can assert on mock calls.
    """
    mock_result = MagicMock()
    mock_result.id = "mock-task-id-" + uuid.uuid4().hex[:8]

    with patch("celery.app.task.Task.apply_async", return_value=mock_result) as mock_apply:
        yield mock_apply


# ---------------------------------------------------------------------------
# AI Provider mock
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_ai_provider():
    """Mock the AI provider API call — returns deterministic response."""
    sample_output = """
DRAFT AGM MINUTES

Company: Test Company Ltd
Registration Number: C-TEST-001
Meeting Date: 1 January 2024

IMPORTANT LEGAL NOTICE — NEUM LEX COUNSEL
This document has been prepared by NLC using AI-assisted drafting tools...
[Draft minutes content]
"""
    with patch("app.services.document_service._call_ai_provider", new_callable=AsyncMock) as mock:
        mock.return_value = sample_output
        yield mock


# ---------------------------------------------------------------------------
# S3 mock
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_s3():
    """Mock all S3 operations — prevents actual AWS calls in tests."""
    with patch("app.services.document_service._upload_to_s3", new_callable=AsyncMock) as mock_upload, \
         patch("app.services.document_service._presign_s3_url", new_callable=AsyncMock) as mock_presign:
        mock_upload.return_value = "documents/test/mock-doc.pdf"
        mock_presign.return_value = "https://s3.amazonaws.com/mock-presigned-url?expires=3600"
        yield {"upload": mock_upload, "presign": mock_presign}


# ---------------------------------------------------------------------------
# Helpers used in multiple test files
# ---------------------------------------------------------------------------

def assert_flag_triggered(output, rule_id: str) -> None:
    """Assert that a specific rule ID was flagged in engine output."""
    flag_ids = [f.rule_id for f in output.flags]
    assert rule_id in flag_ids, (
        f"Expected rule '{rule_id}' to be flagged, but only got: {flag_ids}"
    )


def assert_flag_not_triggered(output, rule_id: str) -> None:
    """Assert that a specific rule ID was NOT flagged in engine output."""
    flag_ids = [f.rule_id for f in output.flags]
    assert rule_id not in flag_ids, (
        f"Rule '{rule_id}' was unexpectedly triggered. All flags: {flag_ids}"
    )


def assert_risk_band(output, expected_band: str) -> None:
    """Assert the computed risk band matches expected."""
    actual = output.score_breakdown.risk_band
    assert actual == expected_band, (
        f"Expected risk band '{expected_band}', got '{actual}'. "
        f"Score: {output.score_breakdown.final_score}"
    )


# Expose helpers as fixtures too (so tests can import from conftest)
@pytest.fixture
def assert_helpers():
    return {
        "flag_triggered": assert_flag_triggered,
        "flag_not_triggered": assert_flag_not_triggered,
        "risk_band": assert_risk_band,
    }


# ---------------------------------------------------------------------------
# RLS-aware fixtures (tenant isolation)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# RLS-aware fixtures (tenant isolation)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_for_user(test_engine, request):
    """
    DB session with REAL RLS context for a specific user.
    Does NOT set app.rls_bypass.
    """
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.models.database import set_admin_context, set_rls_context
    from app.models.enums import UserRole
    from app.models.user import User

    user_id = getattr(request, "param", None)
    if user_id is None:
        user_id = str(_role_user_id("CLIENT_DIRECTOR"))
    user_uuid = uuid.UUID(str(user_id))

    async with test_engine.connect() as conn:
        await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False)
        try:
            # Seed identities under the signed service principal, then switch
            # to the requested tenant actor. Never fall back to unsigned GUCs.
            await set_admin_context(session)
            for role in UserRole:
                role_user_id = _role_user_id(role.value)
                existing = await session.get(User, role_user_id)
                if existing is None:
                    session.add(User(
                        id=role_user_id,
                        email=f"seed_{role.value.lower()}@nlctest.com",
                        full_name=f"Seed {role.value}",
                        password_hash="!seeded-no-login",
                        role=role,
                        is_active=True,
                        totp_enabled=False,
                    ))
            if await session.get(User, user_uuid) is None:
                session.add(User(
                    id=user_uuid,
                    email=f"seed_custom_{user_uuid.hex[:10]}@nlctest.com",
                    full_name="Seed Custom Test User",
                    password_hash="!seeded-no-login",
                    role=UserRole.CLIENT_DIRECTOR,
                    is_active=True,
                    totp_enabled=False,
                ))
            await session.flush()
            await set_rls_context(session, str(user_uuid))
            yield session
        finally:
            await session.close()
            await conn.rollback()


@pytest_asyncio.fixture
async def api_client_as_user(db_for_user):
    """
    HTTP client whose get_db_for_user uses a real RLS session.
    Use this for tenant-isolation tests.
    """
    from httpx import ASGITransport, AsyncClient
    from unittest.mock import MagicMock, patch
    from app.core.dependencies import get_db, get_db_for_user
    from app.main import create_app
    from app.models.database import get_db as auth_get_db
    app = create_app()

    async def _override_user_db():
        yield db_for_user

    app.dependency_overrides[get_db_for_user] = _override_user_db
    app.dependency_overrides[get_db] = _override_user_db
    app.dependency_overrides[auth_get_db] = _override_user_db

    with patch("app.worker.tasks.evaluate_company_compliance.apply_async", return_value=MagicMock(id="test-task")), \
         patch("app.worker.tasks.generate_ai_document_async.apply_async", return_value=MagicMock(id="test-task")), \
         patch("app.worker.tasks.render_pdf.apply_async", return_value=MagicMock(id="test-task")):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client

    app.dependency_overrides.clear()

