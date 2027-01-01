"""Retained revision marker: consolidated 0146 migration owns the deadline schema.

Revision ID: 0146_declarative_legal_deadline_table
Revises: 0145_lock_runtime_legal_proposition_revisions
"""
revision = "0146_declarative_legal_deadline_table"
down_revision = "0145_lock_runtime_legal_proposition_revisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # All schema operations are performed by 0146_consolidated_deadline_provenance.
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0146 is forward-only: consolidated deadline schema remains authoritative."
    )
