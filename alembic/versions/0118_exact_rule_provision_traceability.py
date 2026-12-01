"""Add exact statutory provision and amendment traceability to canonical rules."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0118_exact_rule_provision_traceability"
down_revision = "0117_canonical_registry_runtime_read"
branch_labels = None
depends_on = None


def _secure_append_only(table: str) -> None:
    op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL PRIVILEGES ON TABLE public.{table} FROM PUBLIC, nlc_app_role, nlc_ci_audit_role")
    op.execute(
        f"CREATE POLICY {table}_signed_read ON public.{table} FOR SELECT TO nlc_app_role "
        "USING (public.nlc_current_user_context_valid() AND public.nlc_current_user_id() IS NOT NULL)"
    )
    op.execute(
        f"CREATE POLICY {table}_signed_insert ON public.{table} FOR INSERT TO nlc_app_role "
        "WITH CHECK (public.nlc_current_user_context_valid() "
        "AND public.nlc_current_user_is_super_admin() "
        "AND created_by = public.nlc_current_user_id())"
    )
    op.execute(f"GRANT SELECT, INSERT ON TABLE public.{table} TO nlc_app_role")
    op.execute(
        f"CREATE TRIGGER trg_{table}_append_only BEFORE UPDATE OR DELETE ON public.{table} "
        "FOR EACH ROW EXECUTE FUNCTION public.prevent_legal_rule_identity_mutation()"
    )


def upgrade() -> None:
    op.create_table(
        "legal_rule_provisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("rule_id", sa.String(50), nullable=False),
        sa.Column("canonical_rule_identity_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("mapping_role", sa.String(40), nullable=False),
        sa.Column("legal_proposition", sa.Text(), nullable=False),
        sa.Column("section_number", sa.String(40)),
        sa.Column("subsection_number", sa.String(40)),
        sa.Column("clause_number", sa.String(40)),
        sa.Column("rule_number", sa.String(40)),
        sa.Column("schedule_name", sa.String(160)),
        sa.Column("paragraph_number", sa.String(40)),
        sa.Column("exact_text", sa.Text(), nullable=False),
        sa.Column("language", sa.String(12), nullable=False),
        sa.Column("source_locator", sa.String(500)),
        sa.Column("exact_text_sha256", sa.String(64), nullable=False),
        sa.Column("effective_from", sa.Date()),
        sa.Column("effective_to", sa.Date()),
        sa.Column("applicability_conditions", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("exceptions", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("legal_status", sa.String(24), nullable=False, server_default="UNRESOLVED"),
        sa.Column("supersedes_provision_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("mapping_role IN ('PRIMARY_BASIS','SUPPORTING_BASIS','DEFINITION','EXCEPTION','PROCEDURAL','PENALTY','INTERPRETATION')", name="ck_legal_rule_provision_role"),
        sa.CheckConstraint("legal_status IN ('UNRESOLVED','SUPPORTED','DISPUTED','REJECTED')", name="ck_legal_rule_provision_legal_status"),
        sa.CheckConstraint("length(btrim(legal_proposition)) >= 10", name="ck_legal_rule_proposition_nonempty"),
        sa.CheckConstraint("length(btrim(exact_text)) > 0", name="ck_legal_rule_provision_exact_text"),
        sa.CheckConstraint("language IN ('bn','en','bn-en')", name="ck_legal_rule_provision_language"),
        sa.CheckConstraint("exact_text_sha256 ~ '^[0-9a-f]{64}$'", name="ck_legal_rule_provision_text_hash"),
        sa.CheckConstraint("section_number IS NOT NULL OR rule_number IS NOT NULL OR schedule_name IS NOT NULL OR paragraph_number IS NOT NULL", name="ck_legal_rule_provision_exact_locator"),
        sa.CheckConstraint("effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from", name="ck_legal_rule_provision_effective_interval"),
    )
    op.create_index("ix_legal_rule_provisions_rule", "legal_rule_provisions", ["rule_id"])
    op.create_index("ix_legal_rule_provisions_identity", "legal_rule_provisions", ["canonical_rule_identity_id"])
    op.create_index("ix_legal_rule_provisions_source", "legal_rule_provisions", ["source_id"])
    op.create_index("ix_legal_rule_provisions_effective", "legal_rule_provisions", ["rule_id", "effective_from", "effective_to"])

    op.create_table(
        "legal_provision_amendments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("provision_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amendment_source_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amendment_type", sa.String(24), nullable=False),
        sa.Column("amendment_citation", sa.Text(), nullable=False),
        sa.Column("publication_date", sa.Date()),
        sa.Column("commencement_date", sa.Date()),
        sa.Column("effective_from", sa.Date()),
        sa.Column("effective_to", sa.Date()),
        sa.Column("previous_text", sa.Text()),
        sa.Column("amended_text", sa.Text()),
        sa.Column("transitional_provisions", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("savings_provisions", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source_locator", sa.String(500)),
        sa.Column("amended_text_sha256", sa.String(64)),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("amendment_type IN ('INSERTED','SUBSTITUTED','REPEALED','RENUMBERED','MODIFIED','TRANSITIONAL','SAVINGS','OTHER')", name="ck_legal_provision_amendment_type"),
        sa.CheckConstraint("effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from", name="ck_legal_provision_amendment_interval"),
        sa.CheckConstraint("amended_text_sha256 IS NULL OR amended_text_sha256 ~ '^[0-9a-f]{64}$'", name="ck_legal_provision_amended_text_hash"),
        sa.CheckConstraint("length(btrim(amendment_citation)) >= 3", name="ck_legal_provision_amendment_citation"),
    )
    op.create_index("ix_legal_provision_amendments_provision", "legal_provision_amendments", ["provision_id"])
    op.create_index("ix_legal_provision_amendments_effective", "legal_provision_amendments", ["effective_from", "effective_to"])

    op.execute("""
        CREATE FUNCTION public.nlc_validate_rule_provision_identity()
        RETURNS trigger LANGUAGE plpgsql AS $identity$
        DECLARE
            expected_key text;
            previous_rule_id text;
        BEGIN
            SELECT obligation_key INTO expected_key
              FROM public.legal_rule_identities
             WHERE id = NEW.canonical_rule_identity_id;
            IF expected_key IS DISTINCT FROM
               ('BD:NLC_ENGINE_REGISTRY_V2:' || NEW.rule_id) THEN
                RAISE EXCEPTION
                    'Canonical rule ID does not match canonical identity'
                    USING ERRCODE = '23514';
            END IF;
            IF NEW.supersedes_provision_id IS NOT NULL THEN
                SELECT rule_id INTO previous_rule_id
                  FROM public.legal_rule_provisions
                 WHERE id = NEW.supersedes_provision_id;
                IF previous_rule_id IS DISTINCT FROM NEW.rule_id THEN
                    RAISE EXCEPTION
                        'Superseded provision must belong to the same canonical rule'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $identity$
    """)
    op.execute("""
        CREATE TRIGGER trg_legal_rule_provision_identity_guard
        BEFORE INSERT ON public.legal_rule_provisions
        FOR EACH ROW EXECUTE FUNCTION public.nlc_validate_rule_provision_identity()
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_validate_rule_provision_identity() "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )
    _secure_append_only("legal_rule_provisions")
    _secure_append_only("legal_provision_amendments")


def downgrade() -> None:
    raise RuntimeError("0118 is forward-only; preserve statutory traceability evidence.")
