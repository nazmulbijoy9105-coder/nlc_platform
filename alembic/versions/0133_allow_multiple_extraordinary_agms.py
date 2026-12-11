"""Allow multiple extraordinary AGMs in a financial year.

Retain the one-active-primary-AGM invariant for ANNUAL/FIRST records while
allowing multiple EXTRAORDINARY meetings for the same company and year.
"""
from alembic import op
import sqlalchemy as sa

revision = "0133_agm_multi_extraordinary"
down_revision = "0132_merge_legal_traceability_and_candidate_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_agms_company_year", "agms", type_="unique")
    op.create_index(
        "uq_agms_primary_company_year",
        "agms",
        ["company_id", "financial_year"],
        unique=True,
        postgresql_where=sa.text(
            "is_active IS TRUE AND agm_type IN ('ANNUAL', 'FIRST')"
        ),
    )


def downgrade() -> None:
    # A downgrade cannot discard the newly supported repeated extraordinary
    # meetings. Refuse explicitly if any duplicate company/year rows exist.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM public.agms
                GROUP BY company_id, financial_year
                HAVING COUNT(*) > 1
            ) THEN
                RAISE EXCEPTION
                    'Cannot restore uq_agms_company_year: repeated AGM rows exist; reconcile data first';
            END IF;
        END
        $$;
        """
    )
    op.drop_index("uq_agms_primary_company_year", table_name="agms")
    op.create_unique_constraint(
        "uq_agms_company_year",
        "agms",
        ["company_id", "financial_year"],
    )
