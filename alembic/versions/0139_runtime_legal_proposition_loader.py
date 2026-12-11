"""Expose only latest legally validated propositions to the runtime.

Revision ID: 0139_runtime_legal_proposition_loader
Revises: 0138_harden_proposition_validation_and_rls
"""
from alembic import op

revision = "0139_runtime_legal_proposition_loader"
down_revision = "0138_harden_proposition_validation_and_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION public.nlc_get_runtime_legal_propositions()
        RETURNS TABLE (
            proposition jsonb,
            reviewer_qualification_verified boolean,
            source_artifacts_verified boolean
        )
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
            WITH latest AS (
                SELECT DISTINCT ON (v.rule_id)
                    v.*
                FROM public.legal_proposition_versions AS v
                ORDER BY v.rule_id, v.revision DESC, v.created_at DESC, v.id DESC
            )
            SELECT
                to_jsonb(v) AS proposition,
                (
                    v.validation_state = 'VALIDATED'
                    AND EXISTS (
                        SELECT 1
                        FROM public.legal_reviewer_qualification_registry AS q
                        WHERE q.reviewer_id::text = v.adjudication->>'reviewer_id'
                          AND q.qualification_reference =
                              v.adjudication->>'reviewer_qualification_evidence_ref'
                          AND lower(q.qualification_source_sha256) =
                              lower(v.adjudication->>'reviewer_qualification_source_sha256')
                          AND q.verified_by::text =
                              v.adjudication->>'reviewer_qualification_verified_by'
                          AND q.verification_status = 'VERIFIED'
                          AND q.reviewer_id <> q.verified_by
                          AND q.reviewer_id <> v.created_by
                          AND q.verified_by <> v.created_by
                    )
                ) AS reviewer_qualification_verified,
                (
                    v.validation_state = 'VALIDATED'
                    AND CASE
                        WHEN jsonb_typeof(v.authority->'source_record_ids') = 'array'
                        THEN jsonb_array_length(v.authority->'source_record_ids') > 0
                        ELSE FALSE
                    END
                    AND (
                        SELECT count(DISTINCT ls.id)
                        FROM jsonb_array_elements_text(
                            CASE
                                WHEN jsonb_typeof(v.authority->'source_record_ids') = 'array'
                                THEN v.authority->'source_record_ids'
                                ELSE '[]'::jsonb
                            END
                        ) AS source_ref(value)
                        JOIN public.legal_sources AS ls
                          ON ls.id::text = source_ref.value
                          OR ls.source_key = source_ref.value
                    ) = jsonb_array_length(
                        CASE
                            WHEN jsonb_typeof(v.authority->'source_record_ids') = 'array'
                            THEN v.authority->'source_record_ids'
                            ELSE '[]'::jsonb
                        END
                    )
                    AND EXISTS (
                        SELECT 1
                        FROM jsonb_array_elements_text(
                            CASE
                                WHEN jsonb_typeof(v.authority->'source_record_ids') = 'array'
                                THEN v.authority->'source_record_ids'
                                ELSE '[]'::jsonb
                            END
                        ) AS source_ref(value)
                        JOIN public.legal_sources AS ls
                          ON ls.id::text = source_ref.value
                          OR ls.source_key = source_ref.value
                        WHERE lower(coalesce(ls.artifact_sha256, '')) =
                              lower(coalesce(v.authority->>'source_sha256', ''))
                          AND ls.official_url = v.authority->>'official_uri'
                          AND ls.jurisdiction = 'BD'
                          AND length(btrim(ls.issuing_authority)) > 0
                          AND nullif(btrim(ls.artifact_uri), '') IS NOT NULL
                    )
                    AND jsonb_typeof(v.temporal_versions) = 'array'
                    AND jsonb_array_length(v.temporal_versions) > 0
                    AND NOT EXISTS (
                        SELECT 1
                        FROM jsonb_array_elements(v.temporal_versions) AS version(value)
                        WHERE coalesce(version.value->>'source_record_id', '') = ''
                           OR NOT EXISTS (
                               SELECT 1
                               FROM public.legal_sources AS temporal_source
                               WHERE (
                                   temporal_source.id::text =
                                       version.value->>'source_record_id'
                                   OR temporal_source.source_key =
                                       version.value->>'source_record_id'
                               )
                                 AND lower(coalesce(temporal_source.artifact_sha256, '')) =
                                     lower(coalesce(version.value->>'source_sha256', ''))
                                 AND temporal_source.official_url =
                                     version.value->>'official_uri'
                                 AND temporal_source.jurisdiction = 'BD'
                                 AND length(btrim(temporal_source.issuing_authority)) > 0
                                 AND nullif(btrim(temporal_source.artifact_uri), '') IS NOT NULL
                           )
                    )
                ) AS source_artifacts_verified
            FROM latest AS v
            ORDER BY v.rule_id
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_get_runtime_legal_propositions() FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_get_runtime_legal_propositions() TO nlc_app_role
    """)


def downgrade() -> None:
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_get_runtime_legal_propositions() FROM nlc_app_role
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_get_runtime_legal_propositions()
    """)
