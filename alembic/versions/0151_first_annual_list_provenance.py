"""Add separately verified Section 36 first annual-list facts.

Revision ID: 0151_first_annual_list_provenance
Revises: 0150_merge_audit_deadlines
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0151_first_annual_list_provenance"
down_revision = "0150_merge_audit_deadlines"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "companies",
        sa.Column("first_annual_list_filed", sa.Boolean(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("first_annual_list_filed_date", sa.Date(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column(
            "first_annual_list_status_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("first_annual_list_status_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column(
            "first_annual_list_status_verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column(
            "first_annual_list_status_verified_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("public.users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        schema="public",
    )
    op.create_check_constraint(
        "ck_companies_first_annual_list_status_provenance",
        "companies",
        "NOT first_annual_list_status_verified OR ("
        "first_annual_list_filed IS NOT NULL "
        "AND first_annual_list_status_evidence_ref IS NOT NULL "
        "AND btrim(first_annual_list_status_evidence_ref) <> '' "
        "AND first_annual_list_status_verified_at IS NOT NULL "
        "AND first_annual_list_status_verified_by IS NOT NULL "
        "AND ((first_annual_list_filed IS TRUE AND first_annual_list_filed_date IS NOT NULL) "
        "OR (first_annual_list_filed IS FALSE AND first_annual_list_filed_date IS NULL)))",
        schema="public",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_companies_first_annual_list_status_provenance",
        "companies",
        schema="public",
        type_="check",
    )
    op.drop_column("companies", "first_annual_list_status_verified_by", schema="public")
    op.drop_column("companies", "first_annual_list_status_verified_at", schema="public")
    op.drop_column("companies", "first_annual_list_status_evidence_ref", schema="public")
    op.drop_column("companies", "first_annual_list_status_verified", schema="public")
    op.drop_column("companies", "first_annual_list_filed_date", schema="public")
    op.drop_column("companies", "first_annual_list_filed", schema="public")
