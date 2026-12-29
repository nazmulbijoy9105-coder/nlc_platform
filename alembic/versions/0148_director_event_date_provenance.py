"""Retain the consolidated director event-date provenance revision.

Revision ID: 0148_director_event_date_provenance
Revises: 0147_private_limited_company_boundary

Appointment/departure provenance columns and constraints are created once by
0146_consolidated_deadline_provenance. This revision remains as the terminal
0148 marker for the consolidated release chain and must not recreate them.
"""
from alembic import op  # noqa: F401

revision = "0148_director_event_date_provenance"
down_revision = "0147_private_limited_company_boundary"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The director event-date schema is already installed by revision 0146.
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0148 is forward-only: preserve the provenance of director event dates."
    )
