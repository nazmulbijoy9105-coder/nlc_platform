"""record event-date legal provision selection and rejected versions

Revision ID: 0135_temporal_provision_selection_audit
Revises: 0134_versioned_qualified_legal_propositions
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0135_temporal_provision_selection_audit"
down_revision = "0134_versioned_qualified_legal_propositions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_temporal_selection_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_id", sa.String(40), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("event_date_fact_key", sa.String(120), nullable=True),
        sa.Column("event_date_fact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_date_verification_status", sa.String(32), nullable=False),
        sa.Column("event_date_provenance", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'{}'::jsonb")),
        sa.Column("proposition_revision", sa.Integer(), nullable=True),
        sa.Column("selection_status", sa.String(32), nullable=False),
        sa.Column("candidate_provision_versions", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column("selected_versions", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column("rejected_versions", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column("unresolved_candidate_versions", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column("unresolved_temporal_issues", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column("selection_basis", sa.String(120), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.CheckConstraint("selection_status IN ('SELECTED','REVIEW_REQUIRED','OUT_OF_TEMPORAL_SCOPE','CONFLICTED')",
                           name="ck_legal_temporal_selection_status"),
        sa.CheckConstraint("jsonb_typeof(event_date_provenance) = 'object' "
                           "AND jsonb_typeof(candidate_provision_versions) = 'array' "
                           "AND jsonb_typeof(selected_versions) = 'array' "
                           "AND jsonb_typeof(rejected_versions) = 'array' "
                           "AND jsonb_typeof(unresolved_candidate_versions) = 'array' "
                           "AND jsonb_typeof(unresolved_temporal_issues) = 'array'",
                           name="ck_legal_temporal_selection_json_shapes"),
        sa.CheckConstraint("selection_status <> 'SELECTED' OR "
                           "(event_date IS NOT NULL AND event_date_fact_key IS NOT NULL "
                           "AND event_date_verification_status = 'VERIFIED' "
                           "AND jsonb_array_length(selected_versions) = 1 "
                           "AND jsonb_array_length(unresolved_temporal_issues) = 0)",
                           name="ck_legal_temporal_selected_complete"),
    )
    op.create_index(
        "ix_legal_temporal_selection_company_rule_event",
        "legal_temporal_selection_audits",
        ["company_id", "rule_id", "event_date"],
    )
    op.execute("ALTER TABLE public.legal_temporal_selection_audits ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_temporal_selection_audits FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY legal_temporal_selection_company_read
        ON public.legal_temporal_selection_audits FOR SELECT
        USING (public.nlc_can_access_company(company_id))
    """)
    op.execute("""
        CREATE POLICY legal_temporal_selection_company_insert
        ON public.legal_temporal_selection_audits FOR INSERT
        WITH CHECK (
            public.nlc_can_access_company(company_id)
            AND created_by = public.nlc_current_user_id()
        )
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_legal_temporal_selection_immutable()
        RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            RAISE EXCEPTION 'Temporal selection audits are append-only';
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_temporal_selection_audits_immutable
        BEFORE UPDATE OR DELETE ON public.legal_temporal_selection_audits
        FOR EACH ROW EXECUTE FUNCTION public.nlc_legal_temporal_selection_immutable()
    """)
    op.execute("REVOKE ALL ON public.legal_temporal_selection_audits FROM PUBLIC")
    op.execute("GRANT SELECT, INSERT ON public.legal_temporal_selection_audits TO nlc_app_role")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS legal_temporal_selection_audits_immutable ON public.legal_temporal_selection_audits")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_legal_temporal_selection_immutable()")
    op.drop_index("ix_legal_temporal_selection_company_rule_event", table_name="legal_temporal_selection_audits")
    op.drop_table("legal_temporal_selection_audits")
