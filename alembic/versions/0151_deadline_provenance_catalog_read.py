"""Add CATALOG read policies to deadline provenance tables.

Revision ID: 0151_deadline_provenance_catalog_read
Revises: 0150_calendar_event_type_first_annual_list
Create Date: 2026-12-23

load_deadline_registry reads legal_deadline_definitions, legal_sources,
legal_rule_source_mappings, legal_rule_release_events and
legal_source_authentications through a signed CATALOG principal at startup
and per request. The existing policies require nlc_current_user_id() to be
a non-null UUID (0109) or nlc_current_user_is_staff() (0145); the CATALOG
principal's app.current_user_id is the literal string 'CATALOG', which is
not a UUID, so those reads return zero rows and every persisted deadline
rule is silently disabled.

Add an additive permissive FOR SELECT policy per table for CATALOG.
PostgreSQL OR-combines all applicable permissive policies, so tenant and
staff access is preserved unchanged. Forward-only: removing CATALOG read
access would break the deadline registry load.
"""
from alembic import op

revision = "0151_deadline_provenance_catalog_read"
down_revision = "0150_calendar_event_type_first_annual_list"
branch_labels = None
depends_on = None

CATALOG_READ_TABLES = (
    "legal_sources",
    "legal_rule_source_mappings",
    "legal_deadline_definitions",
    "legal_rule_release_events",
    "legal_source_authentications",
)


def upgrade() -> None:
    for table in CATALOG_READ_TABLES:
        policy = f"{table}_catalog_read_policy"
        op.execute(f"DROP POLICY IF EXISTS {policy} ON public.{table}")
        op.execute(
            f"CREATE POLICY {policy} ON public.{table} "
            "FOR SELECT USING ("
            "public.nlc_current_user_context_valid() "
            "AND public.nlc_current_user_principal() = 'CATALOG')"
        )


def downgrade() -> None:
    raise RuntimeError(
        "0151 is forward-only: removing CATALOG read access would break the "
        "startup deadline registry load."
    )
