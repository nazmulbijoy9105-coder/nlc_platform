"""Grant EXECUTE on RLS helper functions to runtime roles.

Migration 0141 granted EXECUTE on nlc_current_user_id(),
nlc_can_access_company(uuid) and nlc_can_edit_company(uuid) to the
migration owner (so migrations could evaluate RLS policies during
schema changes). But the runtime app role and test role also need
EXECUTE, because RLS policies on quotations, company_facts and
related tables invoke these functions during ordinary SELECT/INSERT/
UPDATE.

Without this, integration tests that exercise quotation acceptance
fail with:

    asyncpg.exceptions.InsufficientPrivilegeError:
        permission denied for function nlc_current_user_id

The grants are idempotent and guarded by a pg_roles existence check,
so the migration works whether or not each runtime role exists in
the target database.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0142_grant_rls_helpers_to_runtime_roles"
down_revision = "0141_grant_rls_helpers_to_migration_owner"
branch_labels = None
depends_on = None


RUNTIME_ROLES = (
    "nlc_app_role",
    "nlc_test",
    "nlc_ci_audit_role",
)

FUNCTIONS = (
    "public.nlc_current_user_id()",
    "public.nlc_can_access_company(uuid)",
    "public.nlc_can_edit_company(uuid)",
)


def _grants_sql(verb: str, role: str) -> str:
    stmts = ";\n        ".join(
        f"{verb} EXECUTE ON FUNCTION {fn} TO \"{role}\"" for fn in FUNCTIONS
    ) + ";"
    return f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                {stmts}
            END IF;
        END $$;
    """


def upgrade() -> None:
    for role in RUNTIME_ROLES:
        op.execute(sa.text(_grants_sql("GRANT", role)))


def downgrade() -> None:
    for role in RUNTIME_ROLES:
        op.execute(sa.text(_grants_sql("REVOKE", role)))
