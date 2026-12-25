"""Enforce NLC's private-limited-only company boundary.

Existing non-private rows are never converted or deleted. The migration stops
with an explicit count so operators can quarantine/reconcile those records
before retrying. The CHECK then protects all future write paths.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0147_private_limited_company_boundary"
down_revision = "0146_consolidated_deadline_provenance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    non_private_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM public.companies "
            "WHERE company_type::text <> 'PRIVATE_LIMITED'"
        )
    ).scalar_one()

    if non_private_count:
        raise RuntimeError(
            "Cannot enforce NLC private-limited-only scope: "
            f"{non_private_count} non-private company row(s) exist. "
            "Do not delete or relabel them. Quarantine or migrate them "
            "through an approved, audited process, then rerun this migration."
        )

    op.add_column(
        "companies",
        sa.Column("private_company_share_transfer_restriction_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_share_transfer_restriction_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_public_invitation_prohibition_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_public_invitation_prohibition_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_member_limit_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_member_count", sa.Integer(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_member_limit_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_employee_exclusion_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_joint_holders_counted_once_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_opc_exclusion_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_opc_exclusion_evidence_ref", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_formation_minimum_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_classification_verified_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "companies",
        sa.Column("private_company_classification_verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.create_foreign_key(
        "fk_companies_private_classification_verified_by_users",
        "companies",
        "users",
        ["private_company_classification_verified_by"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_companies_private_member_count_range",
        "companies",
        "private_company_member_count IS NULL OR "
        "private_company_member_count BETWEEN 1 AND 50",
        schema="public",
    )
    op.create_check_constraint(
        "ck_companies_private_classification_provenance",
        "companies",
        "NOT (private_company_share_transfer_restriction_verified "
        "OR private_company_public_invitation_prohibition_verified "
        "OR private_company_member_limit_verified "
        "OR private_company_employee_exclusion_verified "
        "OR private_company_joint_holders_counted_once_verified "
        "OR private_company_opc_exclusion_verified "
        "OR private_company_formation_minimum_verified) OR ("
        "private_company_share_transfer_restriction_verified "
        "AND private_company_share_transfer_restriction_evidence_ref IS NOT NULL "
        "AND btrim(private_company_share_transfer_restriction_evidence_ref) <> '' "
        "AND private_company_public_invitation_prohibition_verified "
        "AND private_company_public_invitation_prohibition_evidence_ref IS NOT NULL "
        "AND btrim(private_company_public_invitation_prohibition_evidence_ref) <> '' "
        "AND private_company_member_limit_verified "
        "AND private_company_employee_exclusion_verified "
        "AND private_company_joint_holders_counted_once_verified "
        "AND private_company_opc_exclusion_verified "
        "AND private_company_formation_minimum_verified "
        "AND private_company_opc_exclusion_evidence_ref IS NOT NULL "
        "AND btrim(private_company_opc_exclusion_evidence_ref) <> '' "
        "AND private_company_member_count IS NOT NULL "
        "AND private_company_member_count BETWEEN 1 AND 50 "
        "AND private_company_member_limit_evidence_ref IS NOT NULL "
        "AND btrim(private_company_member_limit_evidence_ref) <> '' "
        "AND private_company_classification_verified_at IS NOT NULL "
        "AND private_company_classification_verified_by IS NOT NULL)",
        schema="public",
    )
    op.create_check_constraint(
        "ck_companies_private_limited_only",
        "companies",
        "company_type::text = 'PRIVATE_LIMITED'",
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0147 is forward-only: the private-limited-only product boundary "
        "must not be removed by an automatic downgrade."
    )
