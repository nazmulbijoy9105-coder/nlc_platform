"""Grant EXECUTE on RLS helper functions to runtime roles.

Migration 0141 granted EXECUTE on the RLS helpers to nlc_migration_owner
so migrations could evaluate RLS policies. The runtime app role and the
test role also need EXECUTE because RLS policies on quotations and
company_facts invoke these functions during ordinary queries.

Every GRANT/REVOKE below is a frozen module-level literal. There is no
f-string, no concatenation, no interpolation. PostgreSQL DDL identifiers
cannot be parameterized, so explicitness is the only injection-proof
form — and it silences static analysis that cannot reason about DDL.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0142_grant_rls_helpers_to_runtime_roles"
down_revision = "0141_grant_rls_helpers_to_migration_owner"
branch_labels = None
depends_on = None


_GRANTS: dict[str, tuple[str, ...]] = {
    "nlc_app_role": (
        'GRANT EXECUTE ON FUNCTION public.nlc_current_user_id() TO "nlc_app_role"',
        'GRANT EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) TO "nlc_app_role"',
        'GRANT EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) TO "nlc_app_role"',
    ),
    "nlc_test": (
        'GRANT EXECUTE ON FUNCTION public.nlc_current_user_id() TO "nlc_test"',
        'GRANT EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) TO "nlc_test"',
        'GRANT EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) TO "nlc_test"',
    ),
    "nlc_ci_audit_role": (
        'GRANT EXECUTE ON FUNCTION public.nlc_current_user_id() TO "nlc_ci_audit_role"',
        'GRANT EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) TO "nlc_ci_audit_role"',
        'GRANT EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) TO "nlc_ci_audit_role"',
    ),
}

_REVOKES: dict[str, tuple[str, ...]] = {
    "nlc_app_role": (
        'REVOKE EXECUTE ON FUNCTION public.nlc_current_user_id() FROM "nlc_app_role"',
        'REVOKE EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) FROM "nlc_app_role"',
        'REVOKE EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) FROM "nlc_app_role"',
    ),
    "nlc_test": (
        'REVOKE EXECUTE ON FUNCTION public.nlc_current_user_id() FROM "nlc_test"',
        'REVOKE EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) FROM "nlc_test"',
        'REVOKE EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) FROM "nlc_test"',
    ),
    "nlc_ci_audit_role": (
        'REVOKE EXECUTE ON FUNCTION public.nlc_current_user_id() FROM "nlc_ci_audit_role"',
        'REVOKE EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) FROM "nlc_ci_audit_role"',
        'REVOKE EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) FROM "nlc_ci_audit_role"',
    ),
}

_REQUIRED = ("nlc_app_role",)
_OPTIONAL = ("nlc_test", "nlc_ci_audit_role")


def _role_exists(bind, role: str) -> bool:
    return bool(
        bind.execute(
            sa.text("SELECT 1 FROM pg_roles WHERE rolname = :r"),
            {"r": role},
        ).scalar()
    )


def upgrade() -> None:
    bind = op.get_bind()
    for role in _REQUIRED:
        if not _role_exists(bind, role):
            raise RuntimeError(
                "migration 0142 requires runtime role "
                + role
                + "; provision roles before 'alembic upgrade head'"
            )
        for stmt in _GRANTS[role]:
            op.execute(sa.text(stmt))
    for role in _OPTIONAL:
        if not _role_exists(bind, role):
            continue
        for stmt in _GRANTS[role]:
            op.execute(sa.text(stmt))


def downgrade() -> None:
    bind = op.get_bind()
    for role in _REQUIRED + _OPTIONAL:
        if not _role_exists(bind, role):
            continue
        for stmt in _REVOKES[role]:
            op.execute(sa.text(stmt))
