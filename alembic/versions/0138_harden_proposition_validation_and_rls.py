"""Harden proposition validation NULL semantics and candidate visibility.

Revision ID: 0138_harden_proposition_validation_and_rls
Revises: 0137_proposition_lineage_and_reviewer_registry
"""
from alembic import op

revision = "0138_harden_proposition_validation_and_rls"
down_revision = "0137_proposition_lineage_and_reviewer_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION public.nlc_jsonb_array_has_status(items jsonb, required_status text)
        RETURNS boolean
        LANGUAGE sql
        IMMUTABLE
        STRICT
        PARALLEL SAFE
        SET search_path = pg_catalog, public
        AS $function$
            SELECT CASE
                WHEN jsonb_typeof(items) <> 'array' THEN FALSE
                ELSE NOT EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(items) AS element(value)
                    WHERE jsonb_typeof(element.value) <> 'object'
                       OR element.value->>'status' IS DISTINCT FROM required_status
                )
            END
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_jsonb_array_has_status(jsonb, text) FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_jsonb_array_has_status(jsonb, text) TO nlc_app_role
    """)
    op.create_check_constraint(
        "ck_legal_proposition_validated_nonnull_proof",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR ("
        "COALESCE(authority->>'official_uri' ~ '^https?://[^[:space:]]+$', FALSE) "
        "AND COALESCE(authority->>'source_sha256' ~ '^[0-9a-fA-F]{64}$', FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_verified' = 'true', FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_evidence_ref' <> '', FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_verified_by' <> '', FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_verified_at' <> '', FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_source_sha256' ~ '^[0-9a-fA-F]{64}$', FALSE) "
        "AND COALESCE(public.nlc_jsonb_array_has_status(conditions, 'ADJUDICATED'), FALSE) "
        "AND COALESCE(public.nlc_jsonb_array_has_status(exceptions, 'ADJUDICATED'), FALSE) "
        "AND COALESCE(event_date_mapping->>'selected_fact_key' <> '', FALSE) "
        "AND COALESCE(required_fact_keys ? (event_date_mapping->>'selected_fact_key'), FALSE)"
        ")",
    )

    op.execute("""
        DROP POLICY IF EXISTS legal_proposition_read_validated
        ON public.legal_proposition_versions
    """)
    op.execute("""
        CREATE POLICY legal_proposition_read_validated
        ON public.legal_proposition_versions FOR SELECT
        USING (
            created_by = public.nlc_current_user_id()
            OR (
                validation_state = 'VALIDATED'
                AND public.nlc_current_user_is_staff()
            )
        )
    """)


def downgrade() -> None:
    op.execute("""
        DROP POLICY IF EXISTS legal_proposition_read_validated
        ON public.legal_proposition_versions
    """)
    op.execute("""
        CREATE POLICY legal_proposition_read_validated
        ON public.legal_proposition_versions FOR SELECT
        USING (
            public.nlc_current_user_is_staff()
            OR created_by = public.nlc_current_user_id()
        )
    """)
    op.drop_constraint(
        "ck_legal_proposition_validated_nonnull_proof",
        "legal_proposition_versions",
        type_="check",
    )
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_jsonb_array_has_status(jsonb, text)
    """)
