"""Retained revision marker: consolidated 0146 migration owns director event provenance.

Revision ID: 0149_director_event_date_provenance
Revises: 0148_auditor_appointment_info_received_date
"""
revision = "0149_director_event_date_provenance"
down_revision = "0148_auditor_appointment_info_received_date"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The consolidated 0146 migration already adds director provenance columns.
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0149 is forward-only: preserve director event-date provenance."
    )
