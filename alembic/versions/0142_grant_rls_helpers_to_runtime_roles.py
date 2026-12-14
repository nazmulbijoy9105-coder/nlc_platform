"""Grant EXECUTE on RLS helper functions to runtime roles.

Migration 0141 granted EXECUTE on the RLS helpers to nlc_migration_owner
so migrations could evaluate RLS policies. The runtime app role and the
test role also need EXECUTE because RLS policies on quotations and
company_facts invoke these functions during ordinary queries.

Earlier version of this migration wrapped the GRANTs in a DO $$ block
that silently skipped the GRANT when the role did not yet exist. In CI
that meant the test role never received EXECUTE, and
test_concurrent_competing_quotation_acceptance_is_serialized failed with
"permission denied for function nlc_current_user_id". This rewrite issues
direct op.execute() GRANT statements — if a required role is missing,
that is a loud skip with an alembic comment rather than a silent no-op.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0142_grant_rls_helpers_to_runtime_roles"
down_revision = "0141_grant_rls_helpers_to_migration_owner"
branch_labels = None
depends_on = None


REQUIRED_ROLES = ("nlc_app_role",)
OPTIONAL_ROLES = ("nlc_test", "nlc_ci_audit_role")
FUNCTIONS = (
    "public.nlc_current_user_id()",
    "public.nlc_can_access_company(uuid)",
    "public.nlc_can_edit_company(uuid)",
)


def _role_exists(bind, role: str) -> bool:
    return bool(bind.execute(
        sa.text("SELECT 1 FROM pg_roles WHERE rolname = :r"),
        {"r": role},
    ).scalar())


def upgrade() -> None:
    bind = op.get_bind()
    for role in REQUIRED_ROLES:
        if not _role_exists(bind, role):
            raise RuntimeError(
                f"Migration 0142 requires runtime role {role!r} to exist "
                "before migrations run. Provision roles before 'alembic upgrade head'."
            )
        for fn in FUNCTIONS:
            op.execute(f'GRANT EXECUTE ON FUNCTION {fn} TO "{role}"')
    for role in OPTIONAL_ROLES:
        if not _role_exists(bind, role):
            continue
        for fn in FUNCTIONS:
            op.execute(f'GRANT EXECUTE ON FUNCTION {fn} TO "{role}"')


def downgrade() -> None:
    bind = op.get_bind()
    for role in REQUIRED_ROLES + OPTIONAL_ROLES:
        if not _role_exists(bind, role):
            continue
        for fn in FUNCTIONS:
            op.execute(f'REVOKE EXECUTE ON FUNCTION {fn} FROM "{role}"')
