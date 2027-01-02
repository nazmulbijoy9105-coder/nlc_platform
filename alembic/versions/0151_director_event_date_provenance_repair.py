"""Add the director event-date provenance omitted from the consolidated schema.

Revision ID: 0151_director_event_date_provenance_repair
Revises: 0150_rescue_evaluation_lineage

The 0146/0148 migration sequence documents these fields but does not create
them. Add them forward-only so existing director dates remain unverified.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0151_director_event_date_provenance_repair"
down_revision = "0150_rescue_evaluation_lineage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for column_name in ("appointment_date_verified", "departure_date_verified"):
        op.add_column(
            "directors",
            sa.Column(
                column_name,
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
        )

    for column_name in (
        "appointment_date_evidence_ref",
        "departure_date_evidence_ref",
    ):
        op.add_column("directors", sa.Column(column_name, sa.Text(), nullable=True))

    for column_name in (
        "appointment_date_verified_at",
        "departure_date_verified_at",
    ):
        op.add_column(
            "directors",
            sa.Column(column_name, sa.DateTime(timezone=True), nullable=True),
        )

    for column_name in (
        "appointment_date_verified_by",
        "departure_date_verified_by",
    ):
        op.add_column(
            "directors",
            sa.Column(
                column_name,
                postgresql.UUID(as_uuid=True),
                nullable=True,
            ),
        )
        op.create_foreign_key(
            f"fk_directors_{column_name}_users",
            "directors",
            "users",
            [column_name],
            ["id"],
            ondelete="RESTRICT",
        )

    op.create_check_constraint(
        "ck_directors_appointment_date_provenance",
        "directors",
        "NOT appointment_date_verified OR "
        "(appointment_date IS NOT NULL AND appointment_date_evidence_ref IS NOT NULL "
        "AND btrim(appointment_date_evidence_ref) <> '' "
        "AND appointment_date_verified_at IS NOT NULL "
        "AND appointment_date_verified_by IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_directors_departure_date_provenance",
        "directors",
        "NOT departure_date_verified OR "
        "(departure_date IS NOT NULL AND departure_date_evidence_ref IS NOT NULL "
        "AND btrim(departure_date_evidence_ref) <> '' "
        "AND departure_date_verified_at IS NOT NULL "
        "AND departure_date_verified_by IS NOT NULL)",
    )

    for column_name in ("appointment_date_verified", "departure_date_verified"):
        op.alter_column("directors", column_name, server_default=None)


def downgrade() -> None:
    raise RuntimeError(
        "Director event-date provenance is forward-only; preserve verification history."
    )
