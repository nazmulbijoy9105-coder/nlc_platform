"""Merge the deadline/provenance branch with the audit-role RLS branch.

This is a graph-only merge. Both parents remain immutable and their upgrade
operations are preserved; the merge revision introduces no schema changes.
"""
revision = "0137_merge_deadline_and_audit_rls_heads"
down_revision = (
    "0136_director_event_date_provenance",
    "0144_revoke_audit_role_rls_helpers",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0137 is a forward-only migration graph merge; do not downgrade it."
    )
