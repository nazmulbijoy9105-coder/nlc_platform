"""enforce proposition lineage and independently registered reviewer qualification

Revision ID: 0137_proposition_lineage_and_reviewer_registry
Revises: 0136_proposition_temporal_mapping
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0137_proposition_lineage_and_reviewer_registry"
down_revision = "0136_proposition_temporal_mapping"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_reviewer_qualification_registry",
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("qualification_reference", sa.String(500), nullable=False),
        sa.Column("qualification_source_sha256", sa.String(64), nullable=False),
        sa.Column("verification_status", sa.String(16), nullable=False),
        sa.Column("verified_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["verified_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint(
            "reviewer_id", "qualification_reference",
            name="pk_legal_reviewer_qualification_registry",
        ),
        sa.CheckConstraint(
            "verification_status IN ('VERIFIED','REVOKED')",
            name="ck_legal_reviewer_qualification_status",
        ),
        sa.CheckConstraint(
            "reviewer_id <> verified_by",
            name="ck_legal_reviewer_qualification_independent_verifier",
        ),
        sa.CheckConstraint(
            "qualification_source_sha256 ~ '^[0-9a-fA-F]{64}$'",
            name="ck_legal_reviewer_qualification_sha256",
        ),
    )
    op.execute(
        "ALTER TABLE public.legal_reviewer_qualification_registry "
        "ENABLE ROW LEVEL SECURITY"
    )
    op.execute(
        "ALTER TABLE public.legal_reviewer_qualification_registry "
        "FORCE ROW LEVEL SECURITY"
    )
    op.execute("""
        CREATE POLICY legal_reviewer_qualification_staff_read
        ON public.legal_reviewer_qualification_registry FOR SELECT
        USING (public.nlc_current_user_is_staff())
    """)
    op.execute(
        "REVOKE ALL ON public.legal_reviewer_qualification_registry FROM PUBLIC"
    )
    op.execute(
        "GRANT SELECT ON public.legal_reviewer_qualification_registry TO nlc_app_role"
    )

    op.add_column(
        "legal_proposition_versions",
        sa.Column("required_fact_keys", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column(
        "legal_proposition_versions",
        sa.Column("required_evidence_roles", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
    )
    op.create_check_constraint(
        "ck_legal_proposition_required_manifest_shapes",
        "legal_proposition_versions",
        "jsonb_typeof(required_fact_keys) = 'array' "
        "AND jsonb_typeof(required_evidence_roles) = 'array'",
    )

    op.create_foreign_key(
        "fk_legal_proposition_rule_catalogue",
        "legal_proposition_versions",
        "legal_rules",
        ["rule_id"],
        ["rule_id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_legal_proposition_supersedes",
        "legal_proposition_versions",
        ["supersedes_id"],
    )

    op.execute("""
        CREATE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_proposition_lineage_guard
        BEFORE INSERT ON public.legal_proposition_versions
        FOR EACH ROW EXECUTE FUNCTION public.nlc_validate_legal_proposition_lineage()
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_validate_legal_proposition_qualification()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            reviewer_uuid uuid;
            qualification public.legal_reviewer_qualification_registry%ROWTYPE;
            qualification_verified_at timestamptz;
            required_role text;
            temporal_version jsonb;
        BEGIN
            IF NEW.validation_state <> 'VALIDATED' THEN
                RETURN NEW;
            END IF;

            IF coalesce(NEW.adjudication->>'reviewer_id','') !~
               '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' THEN
                RAISE EXCEPTION 'Validated proposition requires a UUID reviewer registered as qualified counsel';
            END IF;
            reviewer_uuid := (NEW.adjudication->>'reviewer_id')::uuid;

            SELECT *
              INTO qualification
              FROM public.legal_reviewer_qualification_registry
             WHERE reviewer_id = reviewer_uuid
               AND qualification_reference = NEW.adjudication->>'reviewer_qualification_evidence_ref'
               AND verification_status = 'VERIFIED'
             FOR SHARE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Validated proposition reviewer has no independently verified active qualification record';
            END IF;
            IF NEW.created_by IS NULL
               OR reviewer_uuid = NEW.created_by
               OR qualification.verified_by = reviewer_uuid
               OR qualification.verified_by = NEW.created_by THEN
                RAISE EXCEPTION 'Proposition author, legal reviewer and qualification verifier must be independent';
            END IF;
            IF NEW.adjudication->>'reviewer_qualification_verified' <> 'true'
               OR NEW.adjudication->>'reviewer_qualification_verified_by' <> qualification.verified_by::text
               OR NEW.adjudication->>'reviewer_qualification_source_sha256'
                    <> qualification.qualification_source_sha256 THEN
                RAISE EXCEPTION 'Proposition qualification evidence does not match the trusted reviewer registry';
            END IF;
            BEGIN
                qualification_verified_at :=
                    (NEW.adjudication->>'reviewer_qualification_verified_at')::timestamptz;
            EXCEPTION WHEN others THEN
                RAISE EXCEPTION 'Proposition qualification verification timestamp is invalid';
            END;
            IF qualification_verified_at IS DISTINCT FROM qualification.verified_at THEN
                RAISE EXCEPTION 'Proposition qualification verification timestamp does not match the trusted registry';
            END IF;

            FOR required_role IN
                SELECT jsonb_array_elements_text(NEW.required_evidence_roles)
            LOOP
                IF NOT EXISTS (
                    SELECT 1
                      FROM jsonb_array_elements(NEW.evidence_links) AS evidence(item)
                     WHERE evidence.item->>'evidence_kind' = required_role
                       AND evidence.item->>'verification_status' = 'VERIFIED'
                       AND evidence.item->>'polarity' <> 'CONTRADICTS'
                ) THEN
                    RAISE EXCEPTION 'Validated proposition is missing verified evidence role: %', required_role;
                END IF;
            END LOOP;

            FOR temporal_version IN
                SELECT jsonb_array_elements(NEW.temporal_versions)
            LOOP
                IF coalesce(temporal_version->>'version_id','') = ''
                   OR coalesce(temporal_version->>'official_uri','') !~ '^https?://[^[:space:]]+        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_proposition_qualification_guard
        BEFORE INSERT ON public.legal_proposition_versions
        FOR EACH ROW EXECUTE FUNCTION public.nlc_validate_legal_proposition_qualification()
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_validate_legal_proposition_lineage() FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_validate_legal_proposition_qualification() FROM PUBLIC"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS legal_proposition_qualification_guard "
        "ON public.legal_proposition_versions"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS legal_proposition_lineage_guard "
        "ON public.legal_proposition_versions"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS public.nlc_validate_legal_proposition_qualification()"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS public.nlc_validate_legal_proposition_lineage()"
    )
    op.drop_constraint(
        "ck_legal_proposition_required_manifest_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_column("legal_proposition_versions", "required_evidence_roles")
    op.drop_column("legal_proposition_versions", "required_fact_keys")
    op.drop_constraint(
        "uq_legal_proposition_supersedes",
        "legal_proposition_versions",
        type_="unique",
    )
    op.drop_constraint(
        "fk_legal_proposition_rule_catalogue",
        "legal_proposition_versions",
        type_="foreignkey",
    )
    op.drop_table("legal_reviewer_qualification_registry")

                   OR coalesce(temporal_version->>'transitional_status','') <> 'RESOLVED'
                   OR coalesce(temporal_version->>'legal_effect_status','') NOT IN (
                       'CONFIRMED_APPLIES','CONFIRMED_NO_EFFECT','CONFIRMED_REPEALED'
                   )
                   OR coalesce(temporal_version->>'source_authentication_status','') NOT IN (
                       'VERIFIED_PRIMARY_SOURCE','AUTHENTICATED'
                   )
                   OR coalesce(temporal_version->>'effective_from','') = ''
                   OR (
                       temporal_version->>'effective_to_exclusive' IS NOT NULL
                       AND temporal_version->>'effective_to_exclusive'
                           <= temporal_version->>'effective_from'
                   ) THEN
                    RAISE EXCEPTION 'Validated proposition contains an unresolved or unauthenticated temporal provision version';
                END IF;
            END LOOP;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_proposition_qualification_guard
        BEFORE INSERT ON public.legal_proposition_versions
        FOR EACH ROW EXECUTE FUNCTION public.nlc_validate_legal_proposition_qualification()
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_validate_legal_proposition_lineage() FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_validate_legal_proposition_qualification() FROM PUBLIC"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS legal_proposition_qualification_guard "
        "ON public.legal_proposition_versions"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS legal_proposition_lineage_guard "
        "ON public.legal_proposition_versions"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS public.nlc_validate_legal_proposition_qualification()"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS public.nlc_validate_legal_proposition_lineage()"
    )
    op.drop_constraint(
        "uq_legal_proposition_supersedes",
        "legal_proposition_versions",
        type_="unique",
    )
    op.drop_constraint(
        "fk_legal_proposition_rule_catalogue",
        "legal_proposition_versions",
        type_="foreignkey",
    )
    op.drop_table("legal_reviewer_qualification_registry")
