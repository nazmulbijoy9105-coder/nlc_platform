"""Add FIRST_ANNUAL_LIST to calendar_event_type enum.

Revision ID: 0150_calendar_event_type_first_annual_list
Revises: 0149_sync_canonical_rule_definitions
Create Date: 2026-12-23

Python CalendarEventType already includes FIRST_ANNUAL_LIST (app/models/enums.py:220),
but the PostgreSQL enum type calendar_event_type omits it. Any flush that persists
a FIRST_ANNUAL_LIST compliance calendar event currently fails with
InvalidTextRepresentation: invalid input value for enum calendar_event_type.

Forward-only: PostgreSQL does not support removing values from an enum type.
"""
from alembic import op

revision = "0150_calendar_event_type_first_annual_list"
down_revision = "0149_sync_canonical_rule_definitions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TYPE calendar_event_type ADD VALUE IF NOT EXISTS 'FIRST_ANNUAL_LIST'"
        )


def downgrade() -> None:
    raise RuntimeError(
        "0150 is forward-only: PostgreSQL does not support removing enum values."
    )
