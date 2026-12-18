"""Extend the existing source-linked legal deadline registry for rule evaluation."""
from alembic import op
import sqlalchemy as sa

revision = "0133_declarative_legal_deadline_table"
down_revision = "0132_merge_legal_traceability_and_candidate_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # legal_deadline_definitions already exists as the source-linked, effective-
    # dated ledger. Extend that authoritative table; do not create a parallel one.
    op.add_column("legal_deadline_definitions", sa.Column("form", sa.String(40), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("anchor_event", sa.String(100), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("deadline_days", sa.Integer(), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("deadline_direction", sa.String(20), nullable=False, server_default="AFTER_EVENT"), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("counting_convention", sa.String(20), nullable=False, server_default="CALENDAR_DAYS"), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("statutory_section", sa.String(160), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("source_url", sa.Text(), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("scope", sa.String(32), nullable=False, server_default="DISABLED"), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()), schema="public")
    op.create_check_constraint(
        "ck_legal_deadline_days_nonnegative",
        "legal_deadline_definitions",
        "deadline_days IS NULL OR deadline_days >= 0",
        schema="public",
    )
    op.create_check_constraint(
        "ck_legal_deadline_scope",
        "legal_deadline_definitions",
        "scope IN ('RJSC_PRIVATE_LTD','RJSC_ONLY','PARTIAL','OUT_OF_SCOPE','DISABLED')",
        schema="public",
    )
    op.create_check_constraint(
        "ck_legal_deadline_agm_notice_clear_days",
        "legal_deadline_definitions",
        "NOT enabled OR rule_id NOT IN ('AGM-003','AGM-004') OR "
        "(deadline_direction = 'BEFORE_EVENT' AND counting_convention = 'CLEAR_DAYS')",
        schema="public",
    )
    op.create_check_constraint(
        "ck_legal_deadline_counting_convention",
        "legal_deadline_definitions",
        "counting_convention IN ('CALENDAR_DAYS','CLEAR_DAYS')",
        schema="public",
    )
    op.create_check_constraint(
        "ck_legal_deadline_direction",
        "legal_deadline_definitions",
        "deadline_direction IN ('AFTER_EVENT','BEFORE_EVENT')",
        schema="public",
    )
    op.create_check_constraint(
        "ck_legal_deadline_enabled_complete",
        "legal_deadline_definitions",
        "NOT enabled OR (scope IN ('RJSC_PRIVATE_LTD','RJSC_ONLY') AND form IS NOT NULL "
        "AND btrim(form) <> '' AND form <> 'UNRESOLVED' "
        "AND anchor_event IS NOT NULL AND btrim(anchor_event) <> '' "
        "AND anchor_event <> 'UNRESOLVED' AND \"offset\" >= 0 "
        "AND unit IN ('DAY','DAYS','MONTH','MONTHS') "
        "AND statutory_section IS NOT NULL AND btrim(statutory_section) <> '' "
        "AND source_url IS NOT NULL AND source_url LIKE 'https://%' "
        "AND adjustment = 'NONE' AND exclude_trigger_day IS TRUE "
        "AND counting_convention IN ('CALENDAR_DAYS','CLEAR_DAYS') "
        "AND (counting_convention <> 'CLEAR_DAYS' OR deadline_direction = 'BEFORE_EVENT') "
        "AND holidays = '[]'::jsonb)",
        schema="public",
    )
    op.create_index(
        "ix_legal_deadline_rule_scope_effective",
        "legal_deadline_definitions",
        ["rule_id", "scope", "effective_from", "effective_to"],
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0133 is forward-only: deadline registry structure is append-only; "
        "retire or supersede definitions rather than removing deadline metadata."
    )
