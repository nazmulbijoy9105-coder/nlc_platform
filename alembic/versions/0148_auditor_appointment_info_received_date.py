"""Retained revision marker: consolidated 0146 migration owns auditor event date.

Revision ID: 0148_auditor_appointment_info_received_date
Revises: 0147_evaluation_registry_deadline_hashes
"""
revision = "0148_auditor_appointment_info_received_date"
down_revision = "0147_evaluation_registry_deadline_hashes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The consolidated 0146 migration already adds the company event-date column.
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0148 is forward-only: preserve auditor appointment information dates."
    )
