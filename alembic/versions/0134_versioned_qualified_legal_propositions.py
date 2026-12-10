"""create append-only versioned qualified legal propositions

Revision ID: 0134_versioned_qualified_legal_propositions
Revises: 0133_information_only_fact_provenance
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0134_versioned_qualified_legal_propositions"
down_revision = "0133_information_only_fact_provenance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_proposition_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("rule_id", sa.String(40), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(20), nullable=False),
        sa.Column("proposition_text", sa.Text(), nullable=True),
        sa.Column("validation_state", sa.String(24), nullable=False, server_default="CANDIDATE"),
        sa.Column("authority", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("applicability", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("conditions", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("dependencies", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("dependency_mapping_status", sa.String(32), nullable=False, server_default="NOT_ADJUDICATED"),
        sa.Column("temporal", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("exceptions", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("interpretive_uncertainty", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("uncertainty_assessment_status", sa.String(24), nullable=False, server_default="OPEN"),
        sa.Column("evidence_links", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("contradictory_evidence", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("contradiction_assessment_status", sa.String(24), nullable=False, server_default="NOT_ASSESSED"),
        sa.Column("adjudication", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("supersedes_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_proposition_versions.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("rule_id", "revision", name="uq_legal_proposition_rule_revision"),
        sa.CheckConstraint("revision > 0", name="ck_legal_proposition_revision_positive"),
        sa.CheckConstraint(
            "validation_state IN ('CANDIDATE','VALIDATED','CONFLICTED','REVIEW_REQUIRED','DEPRECATED')",
            name="ck_legal_proposition_validation_state",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(authority) = 'object' AND jsonb_typeof(applicability) = 'object' "
            "AND jsonb_typeof(conditions) = 'array' AND jsonb_typeof(dependencies) = 'array' "
            "AND jsonb_typeof(temporal) = 'object' AND jsonb_typeof(exceptions) = 'array' "
            "AND jsonb_typeof(interpretive_uncertainty) = 'array' "
            "AND jsonb_typeof(evidence_links) = 'array' "
            "AND jsonb_typeof(contradictory_evidence) = 'array' "
            "AND jsonb_typeof(adjudication) = 'object'",
            name="ck_legal_proposition_json_shapes",
        ),
        sa.CheckConstraint(
            "validation_state <> 'VALIDATED' OR "
            "(length(btrim(coalesce(proposition_text,''))) > 0 "
            "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
            "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
            "AND dependency_mapping_status = 'RESOLVED' "
            "AND uncertainty_assessment_status = 'RESOLVED' "
            "AND contradiction_assessment_status = 'ASSESSED' "
            "AND adjudication->>'status' = 'APPROVED' "
            "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
            "AND length(coalesce(adjudication->>'rationale','')) > 0 "
            "AND created_by IS NOT NULL "
            "AND adjudication->>'reviewer_id' <> created_by::text)",
            name="ck_legal_proposition_validated_complete",
        ),
    )
    op.create_index(
        "ix_legal_proposition_rule_state",
        "legal_proposition_versions",
        ["rule_id", "validation_state", "revision"],
    )
    op.execute("ALTER TABLE public.legal_proposition_versions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_proposition_versions FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY legal_proposition_read_validated
        ON public.legal_proposition_versions FOR SELECT
        USING (
            validation_state = 'VALIDATED'
            OR (public.nlc_current_user_is_staff() AND created_by = public.nlc_current_user_id())
        )
    """)
    op.execute("""
        CREATE POLICY legal_proposition_staff_insert
        ON public.legal_proposition_versions FOR INSERT
        WITH CHECK (
            public.nlc_current_user_is_staff()
            AND created_by = public.nlc_current_user_id()
        )
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_legal_proposition_append_only()
        RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            RAISE EXCEPTION 'Legal proposition versions are append-only; create a new revision';
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_proposition_versions_immutable
        BEFORE UPDATE OR DELETE ON public.legal_proposition_versions
        FOR EACH ROW EXECUTE FUNCTION public.nlc_legal_proposition_append_only()
    """)
    op.execute("""
        REVOKE ALL ON public.legal_proposition_versions FROM PUBLIC;
        GRANT SELECT, INSERT ON public.legal_proposition_versions TO nlc_app_role;
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS legal_proposition_versions_immutable ON public.legal_proposition_versions")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_legal_proposition_append_only()")
    op.drop_index("ix_legal_proposition_rule_state", table_name="legal_proposition_versions")
    op.drop_table("legal_proposition_versions")
