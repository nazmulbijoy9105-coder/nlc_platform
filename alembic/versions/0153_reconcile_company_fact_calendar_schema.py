"""Reconcile company-fact defaults and calendar event enum with ORM models.

Revision ID: 0153_reconcile_company_fact_calendar_schema
Revises: 0152_immutable_rjsc_filing_verification

This is additive for databases where the calendar table or enum was created
outside Alembic. PostgreSQL enum labels are intentionally not removed on
downgrade because doing so can invalidate stored events.
"""
from alembic import op


revision = "0153_reconcile_company_fact_calendar_schema"
down_revision = "0152_immutable_rjsc_filing_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE public.company_facts "
        "ALTER COLUMN id SET DEFAULT uuid_generate_v4()"
    )
    op.execute(
        "ALTER TYPE public.calendar_event_type "
        "ADD VALUE IF NOT EXISTS 'FIRST_ANNUAL_LIST'"
    )


def downgrade() -> None:
    raise RuntimeError(
        "0153 is forward-only: preserve company fact ID defaults and "
        "calendar event enum compatibility."
    )
