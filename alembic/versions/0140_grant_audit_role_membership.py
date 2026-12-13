"""audit-role read access is already granted by earlier migrations

Revision ID: 0140_grant_audit_role_membership
Revises: 0139_runtime_legal_proposition_loader

Historical note: this migration was originally created to grant
nlc_ci_audit_role TO nlc_app_role. That membership is forbidden by the
role-membership invariant enforced at 0050:187 and 0086:72, and the
trigger raises "unapproved role membership" if the grant is attempted.

The specific audit views that nlc_ci_audit_role needs are already
granted by their own migrations:

- audit.active_legal_rule_ids     (0050)
- audit.legal_rule_registry_inventory (0108)
- audit.production_release_parity (0122, reasserted 0130)
- audit.canonical_identity_parity, audit.tenant_rls_parity (0123)

Broader `GRANT SELECT ON ALL TABLES IN SCHEMA public` or `SCHEMA audit`
would give the audit role access to tables that must remain invisible
to it (see test_rls_hardening.py::
test_canonical_rule_registry_is_signed_read_only_and_not_audit_visible).

This migration is a no-op at the SQL level. It exists only to preserve
the revision chain from 0139 to 0140 in already-applied histories.
"""
from alembic import op

revision = "0140_grant_audit_role_membership"
down_revision = "0139_runtime_legal_proposition_loader"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
