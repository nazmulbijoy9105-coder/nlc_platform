"""Add structured, append-only legal provision and amendment traceability.

Revision ID: 0129_legal_rule_traceability
Revises: 0128_agm001_calendar_month_definition
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0129_legal_rule_traceability"
down_revision = "0128_agm001_calendar_month_definition"
branch_labels = None
depends_on = None


def _secure_registry_table(table: str, actor_column: str = "created_by") -> None:
    op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {table}_signed_read ON public.{table} FOR SELECT "
        "TO nlc_app_role USING (public.nlc_current_user_context_valid() "
        "AND public.nlc_current_user_id() IS NOT NULL)"
    )
    op.execute(
        f"CREATE POLICY {table}_super_admin_insert ON public.{table} FOR INSERT "
        "TO nlc_app_role WITH CHECK (public.nlc_current_user_context_valid() "
        "AND public.nlc_current_user_is_super_admin() "
        f"AND {actor_column} = public.nlc_current_user_id())"
    )
    op.execute(f"REVOKE ALL PRIVILEGES ON TABLE public.{table} FROM PUBLIC")
    op.execute(f"GRANT SELECT, INSERT ON TABLE public.{table} TO nlc_app_role")
    op.execute(
        f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE "
        f"ON public.{table} FOR EACH ROW "
        "EXECUTE FUNCTION public.nlc_reject_legal_traceability_mutation()"
    )


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION public.nlc_reject_legal_traceability_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only: % is forbidden',
                TG_TABLE_NAME, TG_OP USING ERRCODE = '55000';
        END;
        $$
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_reject_legal_traceability_mutation() "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )

    op.create_table(
        "legal_rule_provisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("rule_id", sa.String(50), nullable=False),
        sa.Column("canonical_rule_identity_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("mapping_role", sa.String(40), nullable=False),
        sa.Column("legal_proposition", sa.Text(), nullable=False),
        sa.Column("section_number", sa.String(40), nullable=True),
        sa.Column("subsection_number", sa.String(40), nullable=True),
        sa.Column("clause_number", sa.String(40), nullable=True),
        sa.Column("rule_number", sa.String(40), nullable=True),
        sa.Column("schedule_name", sa.String(160), nullable=True),
        sa.Column("paragraph_number", sa.String(40), nullable=True),
        sa.Column("exact_text", sa.Text(), nullable=False),
        sa.Column("language", sa.String(12), nullable=False),
        sa.Column("source_locator", sa.String(500), nullable=True),
        sa.Column("exact_text_sha256", sa.String(64), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("applicability_conditions", postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("exceptions", postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("legal_status", sa.String(24), nullable=False, server_default="UNRESOLVED"),
        sa.Column("supersedes_provision_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.CheckConstraint(
            "mapping_role IN ('PRIMARY_BASIS','SUPPORTING_BASIS','DEFINITION',"
            "'EXCEPTION','PROCEDURAL','PENALTY','INTERPRETATION')",
            name="ck_legal_rule_provision_role",
        ),
        sa.CheckConstraint(
            "legal_status IN ('UNRESOLVED','SUPPORTED','DISPUTED','REJECTED')",
            name="ck_legal_rule_provision_legal_status",
        ),
        sa.CheckConstraint(
            "length(btrim(legal_proposition)) >= 10",
            name="ck_legal_rule_proposition_nonempty",
        ),
        sa.CheckConstraint(
            "length(btrim(exact_text)) > 0",
            name="ck_legal_rule_provision_exact_text",
        ),
        sa.CheckConstraint(
            "language IN ('bn','en','bn-en')",
            name="ck_legal_rule_provision_language",
        ),
        sa.CheckConstraint(
            "exact_text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_rule_provision_text_hash",
        ),
        sa.CheckConstraint(
            "section_number IS NOT NULL OR rule_number IS NOT NULL "
            "OR schedule_name IS NOT NULL OR paragraph_number IS NOT NULL",
            name="ck_legal_rule_provision_exact_locator",
        ),
        sa.CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_rule_provision_effective_interval",
        ),
    )
    op.create_index("ix_legal_rule_provisions_rule", "legal_rule_provisions", ["rule_id"])
    op.create_index(
        "ix_legal_rule_provisions_identity",
        "legal_rule_provisions", ["canonical_rule_identity_id"],
    )
    op.create_index("ix_legal_rule_provisions_source", "legal_rule_provisions", ["source_id"])
    op.create_index(
        "ix_legal_rule_provisions_effective",
        "legal_rule_provisions", ["rule_id", "effective_from", "effective_to"],
    )

    op.create_table(
        "legal_provision_amendments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("provision_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_provisions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amendment_source_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amendment_type", sa.String(24), nullable=False),
        sa.Column("amendment_citation", sa.Text(), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("commencement_date", sa.Date(), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("previous_text", sa.Text(), nullable=True),
        sa.Column("amended_text", sa.Text(), nullable=True),
        sa.Column("transitional_provisions", postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("savings_provisions", postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source_locator", sa.String(500), nullable=True),
        sa.Column("amended_text_sha256", sa.String(64), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.CheckConstraint(
            "amendment_type IN ('INSERTED','SUBSTITUTED','REPEALED','RENUMBERED',"
            "'MODIFIED','TRANSITIONAL','SAVINGS','OTHER')",
            name="ck_legal_provision_amendment_type",
        ),
        sa.CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_provision_amendment_interval",
        ),
        sa.CheckConstraint(
            "amended_text_sha256 IS NULL OR amended_text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_provision_amended_text_hash",
        ),
    )
    op.create_index(
        "ix_legal_provision_amendments_provision",
        "legal_provision_amendments", ["provision_id"],
    )
    op.create_index(
        "ix_legal_provision_amendments_effective",
        "legal_provision_amendments", ["effective_from", "effective_to"],
    )

    # Enforce that the human-readable canonical key and stable identity UUID
    # cannot diverge, including for privileged direct SQL inserts.
    op.execute("""
        CREATE FUNCTION public.nlc_validate_legal_rule_provision_identity()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $function$
        AS $$
        DECLARE
            expected_obligation_key text;
            current_identity_status text;
            superseded_identity_id uuid;
        BEGIN
            SELECT obligation_key, identity_status
              INTO expected_obligation_key, current_identity_status
              FROM public.legal_rule_identities
             WHERE id = NEW.canonical_rule_identity_id;

            IF NOT FOUND
               OR current_identity_status <> 'ACTIVE'
               OR expected_obligation_key <> 'BD:NLC_ENGINE_REGISTRY_V2:' || NEW.rule_id THEN
                RAISE EXCEPTION
                    'canonical rule key does not match active identity %',
                    NEW.canonical_rule_identity_id
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.supersedes_provision_id IS NOT NULL THEN
                SELECT canonical_rule_identity_id
                  INTO superseded_identity_id
                  FROM public.legal_rule_provisions
                 WHERE id = NEW.supersedes_provision_id;
                IF NOT FOUND OR superseded_identity_id <> NEW.canonical_rule_identity_id THEN
                    RAISE EXCEPTION
                        'superseded provision must belong to the same canonical identity'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
        $$
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_validate_legal_rule_provision_identity() "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )
    op.execute("""
        CREATE TRIGGER legal_rule_provisions_identity_guard
        BEFORE INSERT ON public.legal_rule_provisions
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_validate_legal_rule_provision_identity()
    """)

    # Extend the existing hash-chained event vocabulary so provision and
    # amendment writes share the same append-only actor-bound event stream.
    op.execute("""
        ALTER TABLE public.legal_rule_release_events
        DROP CONSTRAINT ck_legal_release_event_type
    """)
    op.execute("""
        ALTER TABLE public.legal_rule_release_events
        ADD CONSTRAINT ck_legal_release_event_type CHECK (
            event_type IN (
                'SOURCE_REGISTERED','RULE_SOURCE_MAPPED','DEADLINE_RULE_REGISTERED',
                'PRODUCT_OWNER_APPROVED','PRODUCT_OWNER_REVOKED',
                'RULE_PROVISION_MAPPED','PROVISION_AMENDMENT_RECORDED'
            )
        )
    """)
    op.execute("""
        ALTER TABLE public.legal_rule_release_events
        DROP CONSTRAINT ck_legal_release_event_shape
    """)
    op.execute("""
        ALTER TABLE public.legal_rule_release_events
        ADD CONSTRAINT ck_legal_release_event_shape CHECK (
            (event_type = 'SOURCE_REGISTERED' AND source_id IS NOT NULL) OR
            (event_type = 'RULE_SOURCE_MAPPED' AND rule_id IS NOT NULL
             AND source_id IS NOT NULL AND mapping_id IS NOT NULL) OR
            (event_type = 'DEADLINE_RULE_REGISTERED' AND rule_id IS NOT NULL
             AND source_id IS NOT NULL AND mapping_id IS NOT NULL
             AND deadline_definition_id IS NOT NULL) OR
            (event_type IN ('PRODUCT_OWNER_APPROVED','PRODUCT_OWNER_REVOKED')
             AND rule_id IS NOT NULL AND source_id IS NOT NULL
             AND mapping_id IS NOT NULL AND release_scope IS NOT NULL
             AND decision IS NOT NULL) OR
            (event_type IN ('RULE_PROVISION_MAPPED','PROVISION_AMENDMENT_RECORDED')
             AND rule_id IS NOT NULL AND source_id IS NOT NULL)
        )
    """)

    _secure_registry_table("legal_rule_provisions")
    _secure_registry_table("legal_provision_amendments")


def downgrade() -> None:
    raise RuntimeError(
        "0118 is forward-only: legal provision and amendment evidence is append-only."
    )
