"""Keep the read-only audit principal out of tenant RLS helper execution.

Revision ID: 0144_revoke_audit_role_rls_helpers
Revises: 0143_repair_agm001_migration_history
"""
from alembic import op
import sqlalchemy as sa

revision = "0144_revoke_audit_role_rls_helpers"
down_revision = "0143_repair_agm001_migration_history"
branch_labels = None
depends_on = None


def _audit_role_exists(bind) -> bool:
    return bool(
        bind.execute(
            sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'nlc_ci_audit_role'")
        ).scalar()
    )


def upgrade() -> None:
    bind = op.get_bind()
    if not _audit_role_exists(bind):
        return
    op.execute("GRANT USAGE ON SCHEMA audit TO nlc_ci_audit_role")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.nlc_current_user_id() "
        "FROM nlc_ci_audit_role"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) "
        "FROM nlc_ci_audit_role"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) "
        "FROM nlc_ci_audit_role"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _audit_role_exists(bind):
        return
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.nlc_current_user_id() "
        "TO nlc_ci_audit_role"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) "
        "TO nlc_ci_audit_role"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) "
        "TO nlc_ci_audit_role"
    )
    op.execute("REVOKE USAGE ON SCHEMA audit FROM nlc_ci_audit_role")
