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
    op.execute("""
        CREATE FUNCTION public.nlc_jsonb_temporal_versions_complete(items jsonb)
        RETURNS boolean
        LANGUAGE sql
        IMMUTABLE
        STRICT
        PARALLEL SAFE
        SET search_path = pg_catalog, public
        AS $function$
            SELECT CASE
                WHEN jsonb_typeof(items) <> 'array' THEN FALSE
                WHEN jsonb_array_length(items) = 0 THEN FALSE
                ELSE NOT EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(items) AS version(value)
                    WHERE jsonb_typeof(version.value) <> 'object'
                       OR coalesce(version.value->>'version_id', '') = ''
                       OR coalesce(version.value->>'source_record_id', '') = ''
                       OR coalesce(version.value->>'official_uri', '')
                            !~ '^https?://[^[:space:]]+$'
                       OR coalesce(version.value->>'source_sha256', '')
                            !~ '^[0-9a-fA-F]{64}$'
                       OR coalesce(version.value->>'effective_from', '')
                            !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                       OR coalesce(version.value->>'transitional_status', '')
                            <> 'RESOLVED'
                       OR coalesce(version.value->>'legal_effect_status', '')
                            NOT IN (
                                'CONFIRMED_APPLIES',
                                'CONFIRMED_NO_EFFECT',
                                'CONFIRMED_REPEALED'
                            )
                       OR coalesce(version.value->>'source_authentication_status', '')
                            NOT IN ('VERIFIED_PRIMARY_SOURCE', 'AUTHENTICATED')
                       OR (
                            version.value->>'effective_to_exclusive' IS NOT NULL
                            AND (
                                version.value->>'effective_to_exclusive'
                                    !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                                OR version.value->>'effective_to_exclusive'
                                    <= version.value->>'effective_from'
                            )
                       )
                )
            END
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_jsonb_temporal_versions_complete(jsonb) FROM PUBLIC
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_jsonb_evidence_uncontradicted(
            evidence_links jsonb,
            contradictory_evidence jsonb
        )
        RETURNS boolean
        LANGUAGE sql
        IMMUTABLE
        STRICT
        PARALLEL SAFE
        SET search_path = pg_catalog, public
        AS $function$
            SELECT CASE
                WHEN jsonb_typeof(evidence_links) <> 'array'
                  OR jsonb_typeof(contradictory_evidence) <> 'array'
                THEN FALSE
                ELSE NOT EXISTS (
                    SELECT 1
                    FROM (
                        SELECT value
                        FROM jsonb_array_elements(evidence_links) AS item(value)
                        UNION ALL
                        SELECT value
                        FROM jsonb_array_elements(contradictory_evidence) AS item(value)
                    ) AS evidence(value)
                    WHERE jsonb_typeof(evidence.value) <> 'object'
                       OR evidence.value->>'polarity' = 'CONTRADICTS'
                       OR evidence.value->>'verification_status' IS DISTINCT FROM 'VERIFIED'
                )
            END
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_jsonb_evidence_uncontradicted(jsonb, jsonb) FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_jsonb_evidence_uncontradicted(jsonb, jsonb) TO nlc_app_role
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_jsonb_temporal_versions_complete(jsonb) TO nlc_app_role
    """)
    op.create_check_constraint(
        "ck_legal_proposition_validated_nonnull_proof",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR ("
        "COALESCE(length(btrim(proposition_text)) > 0, FALSE) "
        "AND COALESCE(authority->>'official_uri' ~ '^https?://[^[:space:]]+$', FALSE) "
        "AND COALESCE(authority->>'source_sha256' ~ '^[0-9a-fA-F]{64}$', FALSE) "
        "AND COALESCE(authority->>'authentication_status' = 'VERIFIED_PRIMARY_SOURCE', FALSE) "
        "AND COALESCE(jsonb_typeof(authority->'source_record_ids') = 'array', FALSE) "
        "AND COALESCE(jsonb_array_length(CASE WHEN jsonb_typeof(authority->'source_record_ids') = 'array' THEN authority->'source_record_ids' ELSE '[]'::jsonb END) > 0, FALSE) "
        "AND COALESCE(applicability->>'mapping_status' = 'RESOLVED', FALSE) "
        "AND COALESCE(public.nlc_jsonb_array_has_status(conditions, 'ADJUDICATED'), FALSE) "
        "AND COALESCE(public.nlc_jsonb_array_has_status(exceptions, 'ADJUDICATED'), FALSE) "
        "AND COALESCE(dependency_mapping_status = 'RESOLVED', FALSE) "
        "AND COALESCE(uncertainty_assessment_status = 'RESOLVED', FALSE) "
        "AND COALESCE(contradiction_assessment_status = 'ASSESSED', FALSE) "
        "AND COALESCE(public.nlc_jsonb_evidence_uncontradicted(evidence_links, contradictory_evidence), FALSE) "
        "AND COALESCE(temporal->>'interval_status' = 'RESOLVED', FALSE) "
        "AND COALESCE(temporal->>'effective_from' ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$', FALSE) "
        "AND COALESCE(temporal->>'effective_to_exclusive' IS NULL OR temporal->>'effective_to_exclusive' > temporal->>'effective_from', FALSE) "
        "AND COALESCE(adjudication->>'amendment_chain_status' = 'COMPLETE', FALSE) "
        "AND COALESCE(public.nlc_jsonb_temporal_versions_complete(temporal_versions), FALSE) "
        "AND COALESCE(event_date_mapping->>'status' = 'RESOLVED', FALSE) "
        "AND COALESCE(length(btrim(event_date_mapping->>'selected_fact_key')) > 0, FALSE) "
        "AND COALESCE(required_fact_keys ? (event_date_mapping->>'selected_fact_key'), FALSE) "
        "AND COALESCE(adjudication->>'status' = 'APPROVED', FALSE) "
        "AND COALESCE(length(btrim(adjudication->>'reviewer_id')) > 0, FALSE) "
        "AND COALESCE(length(btrim(adjudication->>'rationale')) > 0, FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_verified' = 'true', FALSE) "
        "AND COALESCE(length(btrim(adjudication->>'reviewer_qualification_evidence_ref')) > 0, FALSE) "
        "AND COALESCE(length(btrim(adjudication->>'reviewer_qualification_verified_by')) > 0, FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_verified_by' <> adjudication->>'reviewer_id', FALSE) "
        "AND COALESCE(length(btrim(adjudication->>'reviewer_qualification_verified_at')) > 0, FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_source_sha256' ~ '^[0-9a-fA-F]{64}$', FALSE) "
        "AND COALESCE(created_by IS NOT NULL, FALSE) "
        "AND COALESCE(adjudication->>'reviewer_id' <> created_by::text, FALSE) "
        "AND COALESCE(adjudication->>'reviewer_qualification_verified_by' <> created_by::text, FALSE)"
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
            OR validation_state = 'VALIDATED'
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
            public.nlc_jsonb_evidence_uncontradicted(jsonb, jsonb)
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_jsonb_temporal_versions_complete(jsonb)
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_jsonb_array_has_status(jsonb, text)
    """)
