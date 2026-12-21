"""Extend the existing source-linked legal deadline registry for rule evaluation."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0145_declarative_legal_deadline_table"
down_revision = "0144_revoke_audit_role_rls_helpers"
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
    op.add_column(
        "legal_deadline_definitions",
        sa.Column("weekend_days", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        schema="public",
    )
    op.add_column(
        "legal_deadline_definitions",
        sa.Column("holiday_calendar_complete", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="public",
    )
    op.add_column(
        "legal_deadline_definitions",
        sa.Column("holiday_calendar_start", sa.Date(), nullable=True),
        schema="public",
    )
    op.add_column(
        "legal_deadline_definitions",
        sa.Column("holiday_calendar_end", sa.Date(), nullable=True),
        schema="public",
    )
    op.alter_column(
        "legal_deadline_definitions",
        "exclude_trigger_day",
        existing_type=sa.Boolean(),
        existing_server_default=sa.false(),
        nullable=True,
        server_default=None,
        schema="public",
    )
    # Older false values may have come from the former database default rather
    # than an explicit legal convention. Deactivate them; approval must re-state
    # the trigger-day convention before a deadline can be used.
    op.execute(
        """
        UPDATE public.legal_deadline_definitions
           SET enabled = false, scope = 'DISABLED', exclude_trigger_day = NULL
         WHERE exclude_trigger_day IS FALSE
        """
    )
    # Business-day adjustment is disabled unless a complete, date-bounded
    # holiday calendar is explicitly recorded and reviewed.
    op.execute(
        """
        UPDATE public.legal_deadline_definitions
           SET enabled = false, scope = 'DISABLED'
         WHERE adjustment <> 'NONE'
           AND (
               holiday_calendar_complete IS NOT TRUE
               OR holidays = '[]'::jsonb
               OR holiday_calendar_start IS NULL
               OR holiday_calendar_end IS NULL
               OR holiday_calendar_start > holiday_calendar_end
           )
        """
    )
    # AGM notice periods are pre-event clear-day requirements. Backfill legacy
    # rows before enforcing the normalized counting convention constraint.
    op.execute(
        """
        UPDATE public.legal_deadline_definitions
           SET deadline_direction = 'BEFORE_EVENT',
               counting_convention = 'CLEAR_DAYS'
         WHERE rule_id IN ('AGM-003', 'AGM-004')
        """
    )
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
        "rule_id NOT IN ('AGM-003','AGM-004') OR NOT enabled OR "
        "(deadline_direction = 'BEFORE_EVENT' AND counting_convention = 'CLEAR_DAYS' "
        "AND exclude_trigger_day IS TRUE)",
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
        "AND unit IN ('DAY','DAYS','CLEAR_DAYS','MONTH','MONTHS') "
        "AND exclude_trigger_day IS NOT NULL "
        "AND statutory_section IS NOT NULL AND btrim(statutory_section) <> '' "
        "AND source_url IS NOT NULL AND source_url LIKE 'https://%' "
        "AND adjustment IN ('NONE','FOLLOWING','PRECEDING') "
        "AND (adjustment = 'NONE' OR (holiday_calendar_complete IS TRUE "
        "AND holiday_calendar_start IS NOT NULL AND holiday_calendar_end IS NOT NULL "
        "AND holiday_calendar_start <= holiday_calendar_end AND holidays <> '[]'::jsonb "
        "AND holiday_calendar_version IS NOT NULL AND btrim(holiday_calendar_version) <> '' "
        "AND holiday_source_citation IS NOT NULL AND btrim(holiday_source_citation) <> '' "
        "AND weekend_days <> '[]'::jsonb)) "
        "AND (holidays = '[]'::jsonb OR (holiday_calendar_version IS NOT NULL "
        "AND btrim(holiday_calendar_version) <> '' AND holiday_source_citation IS NOT NULL "
        "AND btrim(holiday_source_citation) <> '')) "
        "AND counting_convention IN ('CALENDAR_DAYS','CLEAR_DAYS') "
        "AND (counting_convention <> 'CLEAR_DAYS' OR "
        "(deadline_direction = 'BEFORE_EVENT' AND exclude_trigger_day IS TRUE)))",
        schema="public",
    )
    # Enforce rule/source provenance as one relational identity.
    bind = op.get_bind()
    mismatches = bind.execute(sa.text(
        """SELECT COUNT(*) FROM public.legal_deadline_definitions AS d
           LEFT JOIN public.legal_rule_source_mappings AS m ON m.id = d.mapping_id
          WHERE m.id IS NULL OR m.rule_id <> d.rule_id OR m.source_id <> d.source_id"""
    )).scalar_one()
    if mismatches:
        raise RuntimeError(
            f"0144 found {mismatches} deadline rows with mismatched rule/source mappings"
        )
    op.create_unique_constraint(
        "uq_legal_rule_source_mapping_identity",
        "legal_rule_source_mappings",
        ["id", "rule_id", "source_id"],
        schema="public",
    )
    op.create_foreign_key(
        "fk_legal_deadline_mapping_rule_source",
        "legal_deadline_definitions",
        "legal_rule_source_mappings",
        ["mapping_id", "rule_id", "source_id"],
        ["id", "rule_id", "source_id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    duplicate_identity = bind.execute(sa.text(
        """SELECT rule_id, event_type, COALESCE(anchor_event, '') AS anchor_event,
                  effective_from, COALESCE(effective_to, 'infinity'::date) AS effective_to,
                  COUNT(*) AS duplicate_count
             FROM public.legal_deadline_definitions
            GROUP BY rule_id, event_type, COALESCE(anchor_event, ''),
                     effective_from, COALESCE(effective_to, 'infinity'::date)
           HAVING COUNT(*) > 1
            ORDER BY rule_id, event_type, effective_from
            LIMIT 1"""
    )).mappings().first()
    if duplicate_identity is not None:
        raise RuntimeError(
            "0144 blocked: legacy deadline rows collide on the new unique identity; "
            f"reconcile explicitly before migration: {dict(duplicate_identity)}"
        )
    op.execute(
        """CREATE UNIQUE INDEX uq_legal_deadline_definition_identity
           ON public.legal_deadline_definitions
           (rule_id, event_type, COALESCE(anchor_event, ''), effective_from,
            COALESCE(effective_to, 'infinity'::date))"""
    )

    op.create_index(
        "ix_legal_deadline_rule_scope_effective",
        "legal_deadline_definitions",
        ["rule_id", "scope", "effective_from", "effective_to"],
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0144 is forward-only: deadline registry structure is append-only; "
        "retire or supersede definitions rather than removing deadline metadata."
    )
