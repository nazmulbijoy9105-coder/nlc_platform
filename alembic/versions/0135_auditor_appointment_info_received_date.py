"""Capture the distinct AUD-001 appointment-information receipt date."""
from alembic import op
import sqlalchemy as sa

revision = "0135_auditor_appointment_info_received_date"
down_revision = "0134_evaluation_registry_deadline_hashes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "companies",
        sa.Column("auditor_appointment_info_received_date", sa.Date(), nullable=True),
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0135 is forward-only: preserve captured appointment-information receipt dates."
    )
