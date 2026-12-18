"""grant migration owner EXECUTE on RLS helper functions used by policies

Revision ID: 0141_grant_rls_helpers_to_migration_owner
Revises: 0140_grant_audit_role_membership

The RLS policies on quotations and company_facts call nlc_current_user_id(),
nlc_can_access_company(uuid) and nlc_can_edit_company(uuid). Those functions
are granted to nlc_app_role in 0050, but not to nlc_migration_owner. When a
migration-owner session runs DELETE/INSERT against an RLS-protected table,
the policy is still parsed and the helper functions are evaluated, which
fails with "permission denied for function nlc_current_user_id".
"""
from alembic import op

revision = "0141_grant_rls_helpers_to_migration_owner"
down_revision = "0140_grant_audit_role_membership"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.nlc_current_user_id() TO nlc_migration_owner"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) TO nlc_migration_owner"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) TO nlc_migration_owner"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid) FROM nlc_migration_owner"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.nlc_can_access_company(uuid) FROM nlc_migration_owner"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.nlc_current_user_id() FROM nlc_migration_owner"
    )
