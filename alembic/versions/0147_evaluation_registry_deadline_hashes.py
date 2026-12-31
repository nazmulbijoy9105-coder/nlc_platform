"""Retained revision marker: consolidated 0146 migration owns evaluation hashes.

Revision ID: 0147_evaluation_registry_deadline_hashes
Revises: 0146_declarative_legal_deadline_table
"""
revision = "0147_evaluation_registry_deadline_hashes"
down_revision = "0146_declarative_legal_deadline_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The consolidated 0146 migration already adds these registry hash columns.
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0147 is forward-only: preserve evaluation and score registry hashes."
    )
