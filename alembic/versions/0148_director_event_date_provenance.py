"""Add evidence provenance for director appointment and cessation dates.

Revision ID: 0148_director_event_date_provenance
Revises: 0147_private_limited_company_boundary

The existing appointment_date/departure_date columns are retained. These
additional fields make date-based statutory evaluation independently
verifiable and preserve who verified the event and its evidence reference.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0148_director_event_date_provenance"
down_revision = "0147_private_limited_company_boundary"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "directors",
        sa.Column("appointment_date_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "directors",
        sa.Column("appointment_date_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "directors",
        sa.Column("appointment_date_verified_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "directors",
        sa.Column("appointment_date_verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.create_foreign_key(
        "fk_directors_appointment_date_verified_by_users",
        "directors",
        "users",
        ["appointment_date_verified_by"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    op.add_column(
        "directors",
        sa.Column("departure_date_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "directors",
        sa.Column("departure_date_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "directors",
        sa.Column("departure_date_verified_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "directors",
        sa.Column("departure_date_verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.create_foreign_key(
        "fk_directors_departure_date_verified_by_users",
        "directors",
        "users",
        ["departure_date_verified_by"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_directors_appointment_date_provenance",
        "directors",
        "NOT appointment_date_verified OR "
        "(appointment_date IS NOT NULL AND appointment_date_evidence_ref IS NOT NULL "
        "AND btrim(appointment_date_evidence_ref) <> '' "
        "AND appointment_date_verified_at IS NOT NULL AND appointment_date_verified_by IS NOT NULL)",
        schema="public",
    )
    op.create_check_constraint(
        "ck_directors_departure_date_provenance",
        "directors",
        "NOT departure_date_verified OR "
        "(departure_date IS NOT NULL AND departure_date_evidence_ref IS NOT NULL "
        "AND btrim(departure_date_evidence_ref) <> '' "
        "AND departure_date_verified_at IS NOT NULL AND departure_date_verified_by IS NOT NULL)",
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0148 is forward-only: preserve the provenance of director event dates."
    )
