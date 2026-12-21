"""Consolidate deadline registry and statutory event-date provenance.

Revision ID: 0146_consolidated_deadline_provenance
Revises: 0145_lock_runtime_legal_proposition_revisions

This is the sole successor schema revision for the deadline runtime. It
combines the previously competing 0146-0149 deadline/provenance revisions
and the Section 36 first annual-list evidence columns. Existing legal
deadline definitions remain the canonical source-linked ledger.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0146_consolidated_deadline_provenance"
down_revision = "0145_lock_runtime_legal_proposition_revisions"
branch_labels = None
depends_on = None


_HASH_CHECK = (
    "rule_registry_hash IS NULL OR "
    "(length(rule_registry_hash) = 64 AND "
    "translate(rule_registry_hash, '0123456789abcdef', '') = '')"
)
_DEADLINE_HASH_CHECK = (
    "deadline_table_hash IS NULL OR "
    "(length(deadline_table_hash) = 64 AND "
    "translate(deadline_table_hash, '0123456789abcdef', '') = '')"
)


def _add_hash_columns(table_name: str, prefix: str) -> None:
    op.add_column(
        table_name,
        sa.Column("rule_registry_hash", sa.String(64), nullable=True),
        schema="public",
    )
    op.add_column(
        table_name,
        sa.Column("deadline_table_hash", sa.String(64), nullable=True),
        schema="public",
    )
    op.create_check_constraint(
        f"ck_{prefix}_rule_registry_hash", table_name, _HASH_CHECK,
        schema="public",
    )
    op.create_check_constraint(
        f"ck_{prefix}_deadline_table_hash", table_name, _DEADLINE_HASH_CHECK,
        schema="public",
    )


def upgrade() -> None:
    # Extend, rather than duplicate, the existing source-linked deadline ledger.
    op.add_column("legal_deadline_definitions", sa.Column("form", sa.String(40), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("anchor_event", sa.String(100), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("deadline_days", sa.Integer(), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("deadline_direction", sa.String(20), nullable=False, server_default="AFTER_EVENT"), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("counting_convention", sa.String(20), nullable=False, server_default="CALENDAR_DAYS"), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("statutory_section", sa.String(160), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("source_url", sa.Text(), nullable=True), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("scope", sa.String(32), nullable=False, server_default="DISABLED"), schema="public")
    op.add_column("legal_deadline_definitions", sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()), schema="public")
    op.create_check_constraint("ck_legal_deadline_days_nonnegative", "legal_deadline_definitions", "deadline_days IS NULL OR deadline_days >= 0", schema="public")
    op.create_check_constraint("ck_legal_deadline_scope", "legal_deadline_definitions", "scope IN ('RJSC_PRIVATE_LTD','RJSC_ONLY','PARTIAL','OUT_OF_SCOPE','DISABLED')", schema="public")
    op.create_check_constraint(
        "ck_legal_deadline_agm_notice_clear_days", "legal_deadline_definitions",
        "NOT enabled OR rule_id NOT IN ('AGM-003','AGM-004') OR "
        "(deadline_direction = 'BEFORE_EVENT' AND counting_convention = 'CLEAR_DAYS')",
        schema="public",
    )
    op.create_check_constraint("ck_legal_deadline_counting_convention", "legal_deadline_definitions", "counting_convention IN ('CALENDAR_DAYS','CLEAR_DAYS')", schema="public")
    op.create_check_constraint("ck_legal_deadline_direction", "legal_deadline_definitions", "deadline_direction IN ('AFTER_EVENT','BEFORE_EVENT')", schema="public")
    op.create_check_constraint(
        "ck_legal_deadline_enabled_complete", "legal_deadline_definitions",
        "NOT enabled OR (scope IN ('RJSC_PRIVATE_LTD','RJSC_ONLY') AND form IS NOT NULL "
        "AND btrim(form) <> '' AND form <> 'UNRESOLVED' AND anchor_event IS NOT NULL "
        "AND btrim(anchor_event) <> '' AND anchor_event <> 'UNRESOLVED' AND \"offset\" >= 0 "
        "AND unit IN ('DAY','DAYS','CLEAR_DAYS','MONTH','MONTHS','YEAR','YEARS') AND statutory_section IS NOT NULL "
        "AND btrim(statutory_section) <> '' AND source_url IS NOT NULL "
        "AND source_url LIKE 'https://%' AND adjustment = 'NONE' AND exclude_trigger_day IS TRUE "
        "AND counting_convention IN ('CALENDAR_DAYS','CLEAR_DAYS') "
        "AND (counting_convention <> 'CLEAR_DAYS' OR deadline_direction = 'BEFORE_EVENT') "
        "AND holidays = '[]'::jsonb)",
        schema="public",
    )
    op.create_index(
        "ix_legal_deadline_rule_scope_effective", "legal_deadline_definitions",
        ["rule_id", "scope", "effective_from", "effective_to"], schema="public",
    )

    # Bind evaluation and score snapshots to the exact rule/deadline registries.
    _add_hash_columns("compliance_evaluation_runs", "eval_run")
    _add_hash_columns("compliance_score_history", "score_history")

    # Keep the auditor-information receipt event distinct from appointment.
    op.add_column(
        "companies",
        sa.Column("auditor_appointment_info_received_date", sa.Date(), nullable=True),
        schema="public",
    )

    # Evidence provenance for director appointment and cessation dates.
    for prefix in ("appointment", "departure"):
        op.add_column(
            "directors",
            sa.Column(f"{prefix}_date_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
            schema="public",
        )
        op.add_column(
            "directors",
            sa.Column(f"{prefix}_date_evidence_ref", sa.Text(), nullable=True),
            schema="public",
        )
        op.add_column(
            "directors",
            sa.Column(f"{prefix}_date_verified_at", sa.DateTime(timezone=True), nullable=True),
            schema="public",
        )
        op.add_column(
            "directors",
            sa.Column(f"{prefix}_date_verified_by", postgresql.UUID(as_uuid=True), nullable=True),
            schema="public",
        )
        op.create_foreign_key(
            f"fk_directors_{prefix}_date_verified_by_users",
            "directors", "users", [f"{prefix}_date_verified_by"], ["id"],
            source_schema="public", referent_schema="public", ondelete="RESTRICT",
        )
        op.create_check_constraint(
            f"ck_directors_{prefix}_date_provenance", "directors",
            f"NOT {prefix}_date_verified OR "
            f"({prefix}_date IS NOT NULL AND {prefix}_date_evidence_ref IS NOT NULL "
            f"AND btrim({prefix}_date_evidence_ref) <> '' "
            f"AND {prefix}_date_verified_at IS NOT NULL "
            f"AND {prefix}_date_verified_by IS NOT NULL)",
            schema="public",
        )

    # Section 159(1): preserve whether a charge was created abroad and,
    # where applicable, the evidenced constructive postal-receipt date.
    op.add_column("company_charges", sa.Column("created_outside_bangladesh", sa.Boolean(), nullable=True), schema="public")
    op.add_column("company_charges", sa.Column("foreign_creation_status_verified", sa.Boolean(), nullable=False, server_default=sa.false()), schema="public")
    op.add_column("company_charges", sa.Column("foreign_creation_evidence_ref", sa.Text(), nullable=True), schema="public")
    op.add_column("company_charges", sa.Column("foreign_creation_verified_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column(
        "company_charges",
        sa.Column("foreign_creation_verified_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.users.id", ondelete="RESTRICT"), nullable=True),
        schema="public",
    )
    op.add_column("company_charges", sa.Column("constructive_receipt_date", sa.Date(), nullable=True), schema="public")
    op.add_column("company_charges", sa.Column("constructive_receipt_date_verified", sa.Boolean(), nullable=False, server_default=sa.false()), schema="public")
    op.add_column("company_charges", sa.Column("constructive_receipt_evidence_ref", sa.Text(), nullable=True), schema="public")
    op.add_column("company_charges", sa.Column("constructive_receipt_verified_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column(
        "company_charges",
        sa.Column("constructive_receipt_verified_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.users.id", ondelete="RESTRICT"), nullable=True),
        schema="public",
    )
    op.create_check_constraint(
        "ck_company_charges_foreign_creation_provenance", "company_charges",
        "NOT foreign_creation_status_verified OR (created_outside_bangladesh IS NOT NULL "
        "AND foreign_creation_evidence_ref IS NOT NULL AND btrim(foreign_creation_evidence_ref) <> '' "
        "AND foreign_creation_verified_at IS NOT NULL AND foreign_creation_verified_by IS NOT NULL)",
        schema="public",
    )
    op.create_check_constraint(
        "ck_company_charges_constructive_receipt_provenance", "company_charges",
        "NOT constructive_receipt_date_verified OR (constructive_receipt_date IS NOT NULL "
        "AND constructive_receipt_evidence_ref IS NOT NULL AND btrim(constructive_receipt_evidence_ref) <> '' "
        "AND constructive_receipt_verified_at IS NOT NULL AND constructive_receipt_verified_by IS NOT NULL)",
        schema="public",
    )

    # Section 36 first annual list is a separate statutory event, not derived
    # from the last AGM or from a 21-day post-AGM recurrence.
    op.add_column("companies", sa.Column("first_annual_list_filed", sa.Boolean(), nullable=True), schema="public")
    op.add_column("companies", sa.Column("first_annual_list_filed_date", sa.Date(), nullable=True), schema="public")
    op.add_column("companies", sa.Column("first_annual_list_status_verified", sa.Boolean(), nullable=False, server_default=sa.false()), schema="public")
    op.add_column("companies", sa.Column("first_annual_list_status_evidence_ref", sa.Text(), nullable=True), schema="public")
    op.add_column("companies", sa.Column("first_annual_list_status_verified_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column(
        "companies",
        sa.Column(
            "first_annual_list_status_verified_by", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("public.users.id", ondelete="RESTRICT"), nullable=True,
        ),
        schema="public",
    )
    op.create_check_constraint(
        "ck_companies_first_annual_list_status_provenance", "companies",
        "NOT first_annual_list_status_verified OR (first_annual_list_filed IS NOT NULL "
        "AND first_annual_list_status_evidence_ref IS NOT NULL "
        "AND btrim(first_annual_list_status_evidence_ref) <> '' "
        "AND first_annual_list_status_verified_at IS NOT NULL "
        "AND first_annual_list_status_verified_by IS NOT NULL "
        "AND ((first_annual_list_filed IS TRUE AND first_annual_list_filed_date IS NOT NULL) "
        "OR (first_annual_list_filed IS FALSE AND first_annual_list_filed_date IS NULL)))",
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0146 is forward-only: preserve historical statutory deadline, "
        "evaluation-hash and event-date provenance. Supersede definitions "
        "instead of deleting legal or evidence history."
    )
