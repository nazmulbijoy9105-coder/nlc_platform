"""support verified structured source-reference facts without file uploads

Revision ID: 0133_information_only_fact_provenance
Revises: 0132_merge_legal_traceability_and_candidate_ledger
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0133_information_only_fact_provenance"
down_revision = "0132_merge_legal_traceability_and_candidate_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Company facts retain the source's structured identity independently of
    # any optional document-vault attachment.
    op.add_column("company_facts", sa.Column("source_type", sa.String(80), nullable=True))
    op.add_column("company_facts", sa.Column("source_date", sa.Date(), nullable=True))
    op.add_column("company_facts", sa.Column("source_issuer", sa.String(255), nullable=True))

    op.drop_constraint("ck_company_fact_trust_source", "company_facts", type_="check")
    op.drop_constraint("ck_company_fact_trust_level", "company_facts", type_="check")
    op.drop_constraint("ck_company_fact_verification_actor", "company_facts", type_="check")
    op.create_check_constraint(
        "ck_company_fact_trust_source",
        "company_facts",
        "(trust_level = 'USER_ASSERTED' AND document_id IS NULL "
        "AND authorized_uploader_id IS NULL AND uploaded_at IS NULL AND "
        "((source_type IS NULL AND source_date IS NULL AND source_issuer IS NULL) OR "
        "(source_type IS NOT NULL AND length(btrim(source_type)) > 0 AND source_date IS NOT NULL "
        "AND source_issuer IS NOT NULL AND length(btrim(source_issuer)) > 0 "
        "AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0))) OR "
        "(trust_level = 'AUTHORIZED_DOCUMENT_BACKED' AND document_id IS NOT NULL "
        "AND authorized_uploader_id IS NOT NULL AND uploaded_at IS NOT NULL "
        "AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0) OR "
        "(trust_level = 'AUTHORIZED_REFERENCE_BACKED' AND document_id IS NULL "
        "AND authorized_uploader_id IS NULL AND uploaded_at IS NULL "
        "AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0 "
        "AND source_type IS NOT NULL AND length(btrim(source_type)) > 0 "
        "AND source_date IS NOT NULL AND source_issuer IS NOT NULL "
        "AND length(btrim(source_issuer)) > 0)",
    )
    op.create_check_constraint(
        "ck_company_fact_trust_level",
        "company_facts",
        "trust_level IN ('USER_ASSERTED', 'AUTHORIZED_DOCUMENT_BACKED', 'AUTHORIZED_REFERENCE_BACKED')",
    )
    op.create_check_constraint(
        "ck_company_fact_verification_actor",
        "company_facts",
        "(verification_status = 'VERIFIED' AND verified_by IS NOT NULL AND verified_at IS NOT NULL "
        "AND trust_level IN ('AUTHORIZED_DOCUMENT_BACKED', 'AUTHORIZED_REFERENCE_BACKED')) OR "
        "(verification_status <> 'VERIFIED' AND verified_by IS NULL AND verified_at IS NULL)",
    )

    # A staff verifier may append a reference-backed successor to a user
    # assertion. Ordinary clients may only append USER_ASSERTED versions.
    op.execute("DROP POLICY IF EXISTS company_facts_actor_insert ON public.company_facts")
    op.execute("""
        CREATE POLICY company_facts_actor_insert
        ON public.company_facts FOR INSERT
        WITH CHECK (
            public.nlc_can_access_company(company_id)
            AND (
                (
                    trust_level IN ('USER_ASSERTED', 'AUTHORIZED_DOCUMENT_BACKED')
                    AND asserted_by = public.nlc_current_user_id()
                    AND public.nlc_can_edit_company(company_id)
                )
                OR (
                    trust_level = 'AUTHORIZED_REFERENCE_BACKED'
                    AND public.nlc_current_user_is_staff()
                    AND verified_by = public.nlc_current_user_id()
                )
            )
        )
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_company_fact_validate_insert()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_company_id uuid;
            parent_fact_key text;
            parent_fact_value jsonb;
            parent_trust_level text;
            parent_verification_status text;
            parent_asserted_by uuid;
            parent_observed_on date;
            parent_source_reference text;
            parent_source_type text;
            parent_source_date date;
            parent_source_issuer text;
            source_company_id uuid;
            source_uploader_id uuid;
            source_uploaded_at timestamptz;
            source_is_ai_generated boolean;
            source_is_active boolean;
        BEGIN
            IF NEW.trust_level = 'AUTHORIZED_DOCUMENT_BACKED' THEN
                SELECT company_id, created_by, created_at, ai_generated, is_active
                  INTO source_company_id, source_uploader_id, source_uploaded_at,
                       source_is_ai_generated, source_is_active
                  FROM public.documents
                 WHERE id = NEW.document_id;
                IF NOT FOUND
                   OR source_company_id IS DISTINCT FROM NEW.company_id
                   OR source_uploader_id IS DISTINCT FROM NEW.authorized_uploader_id
                   OR source_uploaded_at IS DISTINCT FROM NEW.uploaded_at
                   OR source_is_ai_generated IS NOT FALSE
                   OR source_is_active IS NOT TRUE
                   OR NEW.source_reference IS DISTINCT FROM ('document:' || NEW.document_id::text) THEN
                    RAISE EXCEPTION 'Document-backed company fact must match an active non-AI vault document and its recorded uploader/time';
                END IF;
            ELSIF NEW.trust_level = 'AUTHORIZED_REFERENCE_BACKED' THEN
                IF NEW.document_id IS NOT NULL
                   OR NEW.authorized_uploader_id IS NOT NULL
                   OR NEW.uploaded_at IS NOT NULL
                   OR NEW.source_reference IS NULL OR length(btrim(NEW.source_reference)) = 0
                   OR NEW.source_type IS NULL OR length(btrim(NEW.source_type)) = 0
                   OR NEW.source_date IS NULL OR NEW.source_date > CURRENT_DATE
                   OR NEW.source_issuer IS NULL OR length(btrim(NEW.source_issuer)) = 0
                   OR NEW.verification_status <> 'VERIFIED'
                   OR NEW.verified_by IS NULL OR NEW.verified_at IS NULL
                   OR NEW.verified_by = NEW.asserted_by
                   OR NEW.verified_by IS DISTINCT FROM public.nlc_current_user_id()
                   OR NOT public.nlc_current_user_is_staff()
                   OR NEW.supersedes_fact_id IS NULL THEN
                    RAISE EXCEPTION 'Reference-backed fact requires complete structured source metadata and independent staff verification';
                END IF;
                SELECT company_id, fact_key, fact_value, trust_level, verification_status,
                       asserted_by, observed_on, source_reference, source_type, source_date, source_issuer
                  INTO parent_company_id, parent_fact_key, parent_fact_value, parent_trust_level,
                       parent_verification_status, parent_asserted_by, parent_observed_on,
                       parent_source_reference, parent_source_type, parent_source_date, parent_source_issuer
                  FROM public.company_facts
                 WHERE id = NEW.supersedes_fact_id;
                IF NOT FOUND
                   OR parent_company_id IS DISTINCT FROM NEW.company_id
                   OR parent_fact_key IS DISTINCT FROM NEW.fact_key
                   OR parent_trust_level IS DISTINCT FROM 'USER_ASSERTED'
                   OR parent_verification_status IS DISTINCT FROM 'SUPERSEDED'
                   OR parent_asserted_by IS DISTINCT FROM NEW.asserted_by
                   OR parent_fact_value IS DISTINCT FROM NEW.fact_value
                   OR parent_observed_on IS DISTINCT FROM NEW.observed_on
                   OR parent_source_reference IS DISTINCT FROM NEW.source_reference
                   OR parent_source_type IS DISTINCT FROM NEW.source_type
                   OR parent_source_date IS DISTINCT FROM NEW.source_date
                   OR parent_source_issuer IS DISTINCT FROM NEW.source_issuer THEN
                    RAISE EXCEPTION 'Reference-backed fact must be an unchanged, same-company successor of its superseded user assertion';
                END IF;
            END IF;
            IF NEW.supersedes_fact_id IS NOT NULL AND NEW.trust_level <> 'AUTHORIZED_REFERENCE_BACKED' THEN
                SELECT company_id, fact_key
                  INTO parent_company_id, parent_fact_key
                  FROM public.company_facts
                 WHERE id = NEW.supersedes_fact_id;
                IF NOT FOUND
                   OR parent_company_id IS DISTINCT FROM NEW.company_id
                   OR parent_fact_key IS DISTINCT FROM NEW.fact_key THEN
                    RAISE EXCEPTION 'A superseded fact must belong to the same company and fact key';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_company_fact_immutable_fields()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.company_id IS DISTINCT FROM OLD.company_id
               OR NEW.fact_key IS DISTINCT FROM OLD.fact_key
               OR NEW.fact_value IS DISTINCT FROM OLD.fact_value
               OR NEW.trust_level IS DISTINCT FROM OLD.trust_level
               OR NEW.asserted_by IS DISTINCT FROM OLD.asserted_by
               OR NEW.observed_on IS DISTINCT FROM OLD.observed_on
               OR NEW.source_reference IS DISTINCT FROM OLD.source_reference
               OR NEW.source_type IS DISTINCT FROM OLD.source_type
               OR NEW.source_date IS DISTINCT FROM OLD.source_date
               OR NEW.source_issuer IS DISTINCT FROM OLD.source_issuer
               OR NEW.document_id IS DISTINCT FROM OLD.document_id
               OR NEW.authorized_uploader_id IS DISTINCT FROM OLD.authorized_uploader_id
               OR NEW.uploaded_at IS DISTINCT FROM OLD.uploaded_at
               OR NEW.supersedes_fact_id IS DISTINCT FROM OLD.supersedes_fact_id
               OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
                RAISE EXCEPTION 'Company fact source fields are immutable; create a superseding fact version';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)

    # Finding evidence is an immutable snapshot. Preserve the source-reference
    # fields alongside the existing document fields and compare them to the
    # originating company_facts row in the database trigger.
    op.add_column("compliance_finding_evidence", sa.Column("source_type", sa.String(80), nullable=True))
    op.add_column("compliance_finding_evidence", sa.Column("source_date", sa.Date(), nullable=True))
    op.add_column("compliance_finding_evidence", sa.Column("source_issuer", sa.String(255), nullable=True))
    op.drop_constraint("ck_finding_evidence_trust_level", "compliance_finding_evidence", type_="check")
    op.drop_constraint("ck_finding_evidence_source_provenance", "compliance_finding_evidence", type_="check")
    op.drop_constraint("ck_finding_evidence_verification_actor", "compliance_finding_evidence", type_="check")
    op.create_check_constraint(
        "ck_finding_evidence_trust_level",
        "compliance_finding_evidence",
        "trust_level IN ('USER_ASSERTED','AUTHORIZED_DOCUMENT_BACKED','AUTHORIZED_REFERENCE_BACKED')",
    )
    op.create_check_constraint(
        "ck_finding_evidence_source_provenance",
        "compliance_finding_evidence",
        "(trust_level = 'USER_ASSERTED' AND document_id IS NULL AND authorized_uploader_id IS NULL AND uploaded_at IS NULL AND "
        "((source_type IS NULL AND source_date IS NULL AND source_issuer IS NULL) OR "
        "(source_type IS NOT NULL AND btrim(source_type) <> '' AND source_date IS NOT NULL AND source_issuer IS NOT NULL AND btrim(source_issuer) <> '' AND source_reference IS NOT NULL AND btrim(source_reference) <> ''))) OR "
        "(trust_level = 'AUTHORIZED_DOCUMENT_BACKED' AND document_id IS NOT NULL AND authorized_uploader_id IS NOT NULL AND uploaded_at IS NOT NULL AND source_reference IS NOT NULL AND btrim(source_reference) <> '') OR "
        "(trust_level = 'AUTHORIZED_REFERENCE_BACKED' AND document_id IS NULL AND authorized_uploader_id IS NULL AND uploaded_at IS NULL AND source_reference IS NOT NULL AND btrim(source_reference) <> '' AND source_type IS NOT NULL AND btrim(source_type) <> '' AND source_date IS NOT NULL AND source_issuer IS NOT NULL AND btrim(source_issuer) <> '')",
    )
    op.create_check_constraint(
        "ck_finding_evidence_verification_actor",
        "compliance_finding_evidence",
        "(verification_status = 'VERIFIED' AND verified_by IS NOT NULL AND verified_at IS NOT NULL AND trust_level IN ('AUTHORIZED_DOCUMENT_BACKED','AUTHORIZED_REFERENCE_BACKED')) OR "
        "(verification_status <> 'VERIFIED' AND verified_by IS NULL AND verified_at IS NULL)",
    )

    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_finding_evidence_insert()
        RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE binding_company uuid; fact_company uuid; fact_document uuid;
                fact_key_value text; fact_value_value jsonb; fact_trust text; fact_status text;
                fact_observed date; fact_source text; fact_source_type text;
                fact_source_date date; fact_source_issuer text; fact_asserted uuid;
                fact_uploader uuid; fact_uploaded timestamptz;
                fact_verified_by uuid; fact_verified_at timestamptz;
                document_company uuid; document_hash text;
        BEGIN
            SELECT company_id INTO binding_company
              FROM public.compliance_finding_bindings WHERE id = NEW.binding_id;
            SELECT company_id, document_id, fact_key, fact_value, trust_level,
                   verification_status, observed_on, source_reference, source_type,
                   source_date, source_issuer, asserted_by, authorized_uploader_id,
                   uploaded_at, verified_by, verified_at
              INTO fact_company, fact_document, fact_key_value, fact_value_value, fact_trust,
                   fact_status, fact_observed, fact_source, fact_source_type,
                   fact_source_date, fact_source_issuer, fact_asserted, fact_uploader,
                   fact_uploaded, fact_verified_by, fact_verified_at
              FROM public.company_facts WHERE id = NEW.company_fact_id;
            IF binding_company IS NULL OR fact_company IS DISTINCT FROM NEW.company_id
               OR binding_company IS DISTINCT FROM NEW.company_id THEN
                RAISE EXCEPTION 'Finding evidence, fact and binding must share one company';
            END IF;
            IF NEW.fact_value_snapshot IS DISTINCT FROM fact_value_value
               OR NEW.document_id IS DISTINCT FROM fact_document
               OR NEW.fact_key IS DISTINCT FROM fact_key_value
               OR NEW.trust_level IS DISTINCT FROM fact_trust
               OR NEW.verification_status IS DISTINCT FROM fact_status
               OR NEW.observed_on IS DISTINCT FROM fact_observed
               OR NEW.source_reference IS DISTINCT FROM fact_source
               OR NEW.source_type IS DISTINCT FROM fact_source_type
               OR NEW.source_date IS DISTINCT FROM fact_source_date
               OR NEW.source_issuer IS DISTINCT FROM fact_source_issuer
               OR NEW.asserted_by IS DISTINCT FROM fact_asserted
               OR NEW.authorized_uploader_id IS DISTINCT FROM fact_uploader
               OR NEW.uploaded_at IS DISTINCT FROM fact_uploaded
               OR NEW.verified_by IS DISTINCT FROM fact_verified_by
               OR NEW.verified_at IS DISTINCT FROM fact_verified_at THEN
                RAISE EXCEPTION 'Finding evidence snapshot does not match its immutable company fact';
            END IF;
            IF NEW.document_id IS NOT NULL THEN
                SELECT company_id, checksum_sha256 INTO document_company, document_hash
                  FROM public.documents WHERE id = NEW.document_id;
                IF document_company IS DISTINCT FROM NEW.company_id
                   OR document_hash IS DISTINCT FROM NEW.document_sha256 THEN
                    RAISE EXCEPTION 'Finding evidence document snapshot does not match the company vault';
                END IF;
            ELSIF NEW.document_sha256 IS NOT NULL THEN
                RAISE EXCEPTION 'Document hash cannot exist without a document reference';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)


def downgrade() -> None:
    bind = op.get_bind()
    company_fact_reference_rows = bind.execute(sa.text(
        "SELECT count(*) FROM public.company_facts WHERE source_type IS NOT NULL OR source_date IS NOT NULL OR source_issuer IS NOT NULL OR trust_level = 'AUTHORIZED_REFERENCE_BACKED'"
    )).scalar_one()
    finding_reference_rows = bind.execute(sa.text(
        "SELECT count(*) FROM public.compliance_finding_evidence WHERE source_type IS NOT NULL OR source_date IS NOT NULL OR source_issuer IS NOT NULL OR trust_level = 'AUTHORIZED_REFERENCE_BACKED'"
    )).scalar_one()
    if company_fact_reference_rows or finding_reference_rows:
        raise RuntimeError(
            "Cannot downgrade information-only provenance while source-reference fact/evidence rows exist; archive or migrate them explicitly first."
        )

    op.execute("DROP POLICY IF EXISTS company_facts_actor_insert ON public.company_facts")
    op.execute("""
        CREATE POLICY company_facts_actor_insert
        ON public.company_facts FOR INSERT
        WITH CHECK (
            asserted_by = public.nlc_current_user_id()
            AND public.nlc_can_edit_company(company_id)
            AND public.nlc_can_access_company(company_id)
        )
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_company_fact_validate_insert()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_company_id uuid;
            parent_fact_key text;
            source_company_id uuid;
            source_uploader_id uuid;
            source_uploaded_at timestamptz;
            source_is_ai_generated boolean;
            source_is_active boolean;
        BEGIN
            IF NEW.trust_level = 'AUTHORIZED_DOCUMENT_BACKED' THEN
                SELECT company_id, created_by, created_at, ai_generated, is_active
                  INTO source_company_id, source_uploader_id, source_uploaded_at,
                       source_is_ai_generated, source_is_active
                  FROM public.documents
                 WHERE id = NEW.document_id;
                IF NOT FOUND
                   OR source_company_id IS DISTINCT FROM NEW.company_id
                   OR source_uploader_id IS DISTINCT FROM NEW.authorized_uploader_id
                   OR source_uploaded_at IS DISTINCT FROM NEW.uploaded_at
                   OR source_is_ai_generated IS NOT FALSE
                   OR source_is_active IS NOT TRUE
                   OR NEW.source_reference IS DISTINCT FROM ('document:' || NEW.document_id::text) THEN
                    RAISE EXCEPTION 'Document-backed company fact must match an active non-AI vault document and its recorded uploader/time';
                END IF;
            END IF;
            IF NEW.supersedes_fact_id IS NOT NULL THEN
                SELECT company_id, fact_key
                  INTO parent_company_id, parent_fact_key
                  FROM public.company_facts
                 WHERE id = NEW.supersedes_fact_id;
                IF NOT FOUND
                   OR parent_company_id IS DISTINCT FROM NEW.company_id
                   OR parent_fact_key IS DISTINCT FROM NEW.fact_key THEN
                    RAISE EXCEPTION 'A superseded fact must belong to the same company and fact key';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_company_fact_immutable_fields()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.company_id IS DISTINCT FROM OLD.company_id
               OR NEW.fact_key IS DISTINCT FROM OLD.fact_key
               OR NEW.fact_value IS DISTINCT FROM OLD.fact_value
               OR NEW.trust_level IS DISTINCT FROM OLD.trust_level
               OR NEW.asserted_by IS DISTINCT FROM OLD.asserted_by
               OR NEW.observed_on IS DISTINCT FROM OLD.observed_on
               OR NEW.source_reference IS DISTINCT FROM OLD.source_reference
               OR NEW.document_id IS DISTINCT FROM OLD.document_id
               OR NEW.authorized_uploader_id IS DISTINCT FROM OLD.authorized_uploader_id
               OR NEW.uploaded_at IS DISTINCT FROM OLD.uploaded_at
               OR NEW.supersedes_fact_id IS DISTINCT FROM OLD.supersedes_fact_id
               OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
                RAISE EXCEPTION 'Company fact source fields are immutable; create a superseding fact version';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_finding_evidence_insert()
        RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE binding_company uuid; fact_company uuid; fact_document uuid;
                fact_key_value text; fact_value_value jsonb; fact_trust text; fact_status text;
                fact_observed date; fact_source text; fact_asserted uuid;
                fact_uploader uuid; fact_uploaded timestamptz;
                fact_verified_by uuid; fact_verified_at timestamptz;
                document_company uuid; document_hash text;
        BEGIN
            SELECT company_id INTO binding_company
              FROM public.compliance_finding_bindings WHERE id = NEW.binding_id;
            SELECT company_id, document_id, fact_key, fact_value, trust_level,
                   verification_status, observed_on, source_reference, asserted_by,
                   authorized_uploader_id, uploaded_at, verified_by, verified_at
              INTO fact_company, fact_document, fact_key_value, fact_value_value, fact_trust,
                   fact_status, fact_observed, fact_source, fact_asserted,
                   fact_uploader, fact_uploaded, fact_verified_by, fact_verified_at
              FROM public.company_facts WHERE id = NEW.company_fact_id;
            IF binding_company IS NULL OR fact_company IS DISTINCT FROM NEW.company_id
               OR binding_company IS DISTINCT FROM NEW.company_id THEN
                RAISE EXCEPTION 'Finding evidence, fact and binding must share one company';
            END IF;
            IF NEW.fact_value_snapshot IS DISTINCT FROM fact_value_value
               OR NEW.document_id IS DISTINCT FROM fact_document
               OR NEW.fact_key IS DISTINCT FROM fact_key_value
               OR NEW.trust_level IS DISTINCT FROM fact_trust
               OR NEW.verification_status IS DISTINCT FROM fact_status
               OR NEW.observed_on IS DISTINCT FROM fact_observed
               OR NEW.source_reference IS DISTINCT FROM fact_source
               OR NEW.asserted_by IS DISTINCT FROM fact_asserted
               OR NEW.authorized_uploader_id IS DISTINCT FROM fact_uploader
               OR NEW.uploaded_at IS DISTINCT FROM fact_uploaded
               OR NEW.verified_by IS DISTINCT FROM fact_verified_by
               OR NEW.verified_at IS DISTINCT FROM fact_verified_at THEN
                RAISE EXCEPTION 'Finding evidence snapshot does not match its immutable company fact';
            END IF;
            IF NEW.document_id IS NOT NULL THEN
                SELECT company_id, checksum_sha256 INTO document_company, document_hash
                  FROM public.documents WHERE id = NEW.document_id;
                IF document_company IS DISTINCT FROM NEW.company_id
                   OR document_hash IS DISTINCT FROM NEW.document_sha256 THEN
                    RAISE EXCEPTION 'Finding evidence document snapshot does not match the company vault';
                END IF;
            ELSIF NEW.document_sha256 IS NOT NULL THEN
                RAISE EXCEPTION 'Document hash cannot exist without a document reference';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)

    op.drop_constraint("ck_finding_evidence_verification_actor", "compliance_finding_evidence", type_="check")
    op.drop_constraint("ck_finding_evidence_source_provenance", "compliance_finding_evidence", type_="check")
    op.drop_constraint("ck_finding_evidence_trust_level", "compliance_finding_evidence", type_="check")
    op.create_check_constraint(
        "ck_finding_evidence_trust_level", "compliance_finding_evidence",
        "trust_level IN ('USER_ASSERTED','AUTHORIZED_DOCUMENT_BACKED')",
    )
    op.create_check_constraint(
        "ck_finding_evidence_source_provenance", "compliance_finding_evidence",
        "(trust_level = 'USER_ASSERTED' AND document_id IS NULL AND authorized_uploader_id IS NULL AND uploaded_at IS NULL) OR "
        "(trust_level = 'AUTHORIZED_DOCUMENT_BACKED' AND document_id IS NOT NULL AND authorized_uploader_id IS NOT NULL AND uploaded_at IS NOT NULL AND source_reference IS NOT NULL AND btrim(source_reference) <> '')",
    )
    op.create_check_constraint(
        "ck_finding_evidence_verification_actor", "compliance_finding_evidence",
        "(verification_status = 'VERIFIED' AND verified_by IS NOT NULL AND verified_at IS NOT NULL AND trust_level = 'AUTHORIZED_DOCUMENT_BACKED') OR "
        "(verification_status <> 'VERIFIED' AND verified_by IS NULL AND verified_at IS NULL)",
    )

    op.drop_column("compliance_finding_evidence", "source_issuer")
    op.drop_column("compliance_finding_evidence", "source_date")
    op.drop_column("compliance_finding_evidence", "source_type")
    op.drop_constraint("ck_company_fact_verification_actor", "company_facts", type_="check")
    op.drop_constraint("ck_company_fact_trust_level", "company_facts", type_="check")
    op.drop_constraint("ck_company_fact_trust_source", "company_facts", type_="check")
    op.create_check_constraint(
        "ck_company_fact_trust_source", "company_facts",
        "(trust_level = 'USER_ASSERTED' AND document_id IS NULL AND authorized_uploader_id IS NULL AND uploaded_at IS NULL) OR "
        "(trust_level = 'AUTHORIZED_DOCUMENT_BACKED' AND document_id IS NOT NULL AND authorized_uploader_id IS NOT NULL AND uploaded_at IS NOT NULL AND source_reference IS NOT NULL AND length(btrim(source_reference)) > 0)",
    )
    op.create_check_constraint(
        "ck_company_fact_trust_level", "company_facts",
        "trust_level IN ('USER_ASSERTED', 'AUTHORIZED_DOCUMENT_BACKED')",
    )
    op.create_check_constraint(
        "ck_company_fact_verification_actor", "company_facts",
        "(verification_status = 'VERIFIED' AND verified_by IS NOT NULL AND verified_at IS NOT NULL AND trust_level = 'AUTHORIZED_DOCUMENT_BACKED') OR "
        "(verification_status <> 'VERIFIED' AND verified_by IS NULL AND verified_at IS NULL)",
    )
    op.drop_column("company_facts", "source_issuer")
    op.drop_column("company_facts", "source_date")
    op.drop_column("company_facts", "source_type")
