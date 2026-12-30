"""Allow the signed catalogue reader and require verified private member count.

Revision ID: 0150_catalog_rls_and_private_member_gate
Revises: 0149_sync_canonical_rule_definitions

The read-only CATALOG principal may read the public legal catalogue without
impersonating a human user. Private-company classification provenance must
include a non-null, in-range member count whenever the classification is
verified.
"""
import sqlalchemy as sa
from alembic import op

revision = "0150_catalog_rls_and_private_member_gate"
down_revision = "0149_sync_canonical_rule_definitions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A missing Form XII filing record is not proof of personal liability.
    # Existing values were historically derived from absence of a filing date;
    # clear that unverified inference and make the public state explicitly nullable.
    op.alter_column(
        "directors",
        "departed_still_liable",
        existing_type=sa.Boolean(),
        nullable=True,
        server_default=None,
        schema="public",
    )
    op.execute(
        "UPDATE public.directors SET departed_still_liable = NULL "
        "WHERE departed_still_liable IS NOT NULL"
    )

    # The signed CATALOG principal has a valid signed identity but deliberately
    # has no UUID user ID. Keep ordinary human reads user-bound and grant this
    # principal SELECT only; write policies remain SUPER_ADMIN-only.
    for table in (
        "legal_sources",
        "legal_rule_source_mappings",
        "legal_deadline_definitions",
        "legal_rule_release_events",
    ):
        op.execute(
            f"ALTER POLICY {table}_read_policy ON public.{table} "
            "USING (public.nlc_current_user_context_valid() AND "
            "(public.nlc_current_user_id() IS NOT NULL OR "
            "public.nlc_current_user_principal() = 'CATALOG'))"
        )

    # Deadline approval is authenticated through this append-only ledger;
    # CATALOG may read it to validate current deadline definitions, but cannot
    # insert or mutate authentication records.
    op.execute(
        "ALTER POLICY legal_source_authentication_staff_read "
        "ON public.legal_source_authentications "
        "USING (public.nlc_current_user_is_staff() OR "
        "(public.nlc_current_user_context_valid() AND "
        "public.nlc_current_user_principal() = 'CATALOG'))"
    )

    # Section 36 first annual-list deadlines are valid ledger events; the
    # Python/PostgreSQL enum value was added in 0146, and this separate
    # source-ledger CHECK must accept the same canonical event identifier.
    op.drop_constraint(
        "ck_legal_deadline_event_type",
        "legal_deadline_definitions",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_deadline_event_type",
        "legal_deadline_definitions",
        "event_type IN ('FIRST_AGM','SUBSEQUENT_AGM','ANNUAL_RETURN',"
        "'AUDITOR_APPOINTMENT','FORM_XII','BOARD_MEETING','FINANCIAL_STATEMENTS',"
        "'TRADE_LICENSE','TAX_RETURN','OTHER','FIRST_ANNUAL_LIST')",
        schema="public",
    )

    # PostgreSQL CHECK constraints accept NULL expressions. Explicitly require
    # the member count so a verified private-company classification cannot
    # pass with a missing count.
    op.drop_constraint(
        "ck_companies_private_classification_provenance",
        "companies",
        schema="public",
        type_="check",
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


def downgrade() -> None:
    raise RuntimeError(
        "0150 is forward-only: do not restore catalogue RLS denial or "
        "nullable verified private-company classification."
    )
