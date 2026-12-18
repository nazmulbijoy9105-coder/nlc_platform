"""Enforce NLC's private-limited-only company boundary.

Existing non-private rows are never converted or deleted. The migration stops
with an explicit count so operators can quarantine/reconcile those records
before retrying. The CHECK then protects all future write paths.
"""
from alembic import op
import sqlalchemy as sa


revision = "0152_private_limited_company_boundary"
down_revision = "0151_first_annual_list_provenance"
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

    op.create_check_constraint(
        "ck_companies_private_limited_only",
        "companies",
        "company_type::text = 'PRIVATE_LIMITED'",
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0152 is forward-only: the private-limited-only product boundary "
        "must not be removed by an automatic downgrade."
    )
