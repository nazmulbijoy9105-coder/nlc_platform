"""grant nlc_ci_audit_role SELECT and membership to nlc_app_role

Revision ID: 0137_grant_audit_role_membership
Revises: 0139_runtime_legal_proposition_loader

The audit role was created but never granted membership nor table SELECT.
test_rule_registry_audit_view.py runs SET LOCAL ROLE nlc_ci_audit_role from
an nlc_app_role session, which requires membership.
"""
from alembic import op

revision = "0140_grant_audit_role_membership"
down_revision = "0139_runtime_legal_proposition_loader"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Role-membership is granted by the CI/test-cluster admin in the
    # provisioning step, not by the migration. nlc_migration_owner does
    # not have ADMIN OPTION on nlc_ci_audit_role and cannot grant it.
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO nlc_ci_audit_role")
    op.execute("GRANT USAGE ON SCHEMA audit TO nlc_ci_audit_role")
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA audit TO nlc_ci_audit_role")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT ON TABLES TO nlc_ci_audit_role"
    )


def downgrade() -> None:
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE SELECT ON TABLES FROM nlc_ci_audit_role"
    )
    op.execute("REVOKE SELECT ON ALL TABLES IN SCHEMA public FROM nlc_ci_audit_role")
