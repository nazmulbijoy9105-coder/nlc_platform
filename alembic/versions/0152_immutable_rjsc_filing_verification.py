"""Enforce immutable, database-verified RJSC filing evidence.

Revision ID: 0152_immutable_rjsc_filing_verification
Revises: 0151_sync_register_and_director_rule_metadata

This migration adds database-level evidence binding and protects verified
filings and their receipt documents from subsequent mutation. It does not
promote historical rows or authorize statutory scoring.
"""
from alembic import op


revision = "0152_immutable_rjsc_filing_verification"
down_revision = "0151_sync_register_and_director_rule_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION public.enforce_rjsc_filing_verification()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $nlc$
        DECLARE
            evidence public.documents%ROWTYPE;
            reporter_active boolean;
            reviewer_role text;
            reviewer_active boolean;
            approver_role text;
            approver_active boolean;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.filing_status IN ('REPORTED_FILED', 'VERIFIED_FILED') THEN
                    RAISE EXCEPTION 'Reported or verified RJSC filing records cannot be deleted'
                        USING ERRCODE = '55000';
                END IF;
                RETURN OLD;
            END IF;

            IF TG_OP = 'UPDATE' AND OLD.filing_status = 'REPORTED_FILED' THEN
                IF NEW.filing_status NOT IN ('REPORTED_FILED', 'VERIFIED_FILED') THEN
                    RAISE EXCEPTION 'A reported RJSC filing can only transition to verified'
                        USING ERRCODE = '55000';
                END IF;
                IF (
                    NEW.id IS DISTINCT FROM OLD.id
                    OR NEW.company_id IS DISTINCT FROM OLD.company_id
                    OR NEW.form_code IS DISTINCT FROM OLD.form_code
                    OR NEW.form_number IS DISTINCT FROM OLD.form_number
                    OR NEW.form_name IS DISTINCT FROM OLD.form_name
                    OR NEW.section_reference IS DISTINCT FROM OLD.section_reference
                    OR NEW.related_rule_id IS DISTINCT FROM OLD.related_rule_id
                    OR NEW.due_date IS DISTINCT FROM OLD.due_date
                    OR NEW.legacy_unverified_due_date IS DISTINCT FROM OLD.legacy_unverified_due_date
                    OR NEW.legacy_unverified_filing_status IS DISTINCT FROM OLD.legacy_unverified_filing_status
                    OR NEW.filed_date IS DISTINCT FROM OLD.filed_date
                    OR NEW.rjsc_receipt_number IS DISTINCT FROM OLD.rjsc_receipt_number
                    OR NEW.rjsc_acknowledgment_number IS DISTINCT FROM OLD.rjsc_acknowledgment_number
                    OR NEW.filed_by IS DISTINCT FROM OLD.filed_by
                    OR NEW.notes IS DISTINCT FROM OLD.notes
                    OR NEW.financial_year IS DISTINCT FROM OLD.financial_year
                    OR NEW.created_at IS DISTINCT FROM OLD.created_at
                ) THEN
                    RAISE EXCEPTION 'Reported RJSC filing data and reporter provenance are immutable'
                        USING ERRCODE = '55000';
                END IF;
            END IF;

            IF TG_OP = 'UPDATE' AND OLD.filing_status = 'VERIFIED_FILED' THEN
                IF NEW.filing_status IS DISTINCT FROM OLD.filing_status
                   OR NEW.id IS DISTINCT FROM OLD.id
                   OR NEW.company_id IS DISTINCT FROM OLD.company_id
                   OR NEW.form_code IS DISTINCT FROM OLD.form_code
                   OR NEW.form_number IS DISTINCT FROM OLD.form_number
                   OR NEW.form_name IS DISTINCT FROM OLD.form_name
                   OR NEW.section_reference IS DISTINCT FROM OLD.section_reference
                   OR NEW.filed_by IS DISTINCT FROM OLD.filed_by
                   OR NEW.filed_date IS DISTINCT FROM OLD.filed_date
                   OR NEW.rjsc_receipt_number IS DISTINCT FROM OLD.rjsc_receipt_number
                   OR NEW.related_rule_id IS DISTINCT FROM OLD.related_rule_id
                   OR NEW.due_date IS DISTINCT FROM OLD.due_date
                   OR NEW.legacy_unverified_due_date IS DISTINCT FROM OLD.legacy_unverified_due_date
                   OR NEW.legacy_unverified_filing_status IS DISTINCT FROM OLD.legacy_unverified_filing_status
                   OR NEW.rjsc_acknowledgment_number IS DISTINCT FROM OLD.rjsc_acknowledgment_number
                   OR NEW.notes IS DISTINCT FROM OLD.notes
                   OR NEW.financial_year IS DISTINCT FROM OLD.financial_year
                   OR NEW.created_at IS DISTINCT FROM OLD.created_at
                   OR NEW.filing_evidence_document_id IS DISTINCT FROM OLD.filing_evidence_document_id
                   OR NEW.filing_evidence_sha256 IS DISTINCT FROM OLD.filing_evidence_sha256
                   OR NEW.filing_verified_at IS DISTINCT FROM OLD.filing_verified_at
                   OR NEW.filing_verified_by IS DISTINCT FROM OLD.filing_verified_by THEN
                    RAISE EXCEPTION 'Verified RJSC filing evidence and provenance are immutable'
                        USING ERRCODE = '55000';
                END IF;
                RETURN NEW;
            END IF;

            IF NEW.filing_status = 'VERIFIED_FILED' AND TG_OP = 'INSERT' THEN
                RAISE EXCEPTION 'A verified RJSC filing must originate from a reported filing'
                    USING ERRCODE = '23514';
            END IF;
            IF NEW.filing_status = 'VERIFIED_FILED'
               AND TG_OP = 'UPDATE'
               AND OLD.filing_status <> 'REPORTED_FILED' THEN
                RAISE EXCEPTION 'Only a reported RJSC filing can be promoted to verified'
                    USING ERRCODE = '23514';
            END IF;

            IF NEW.filing_status IN ('REPORTED_FILED', 'VERIFIED_FILED') THEN
                IF NEW.filed_by IS NULL THEN
                    RAISE EXCEPTION 'A reported RJSC filing requires a recorded reporter identity'
                        USING ERRCODE = '23514';
                END IF;
                SELECT u.is_active
                  INTO reporter_active
                  FROM public.users AS u
                 WHERE u.id = NEW.filed_by;
                IF NOT FOUND OR reporter_active IS NOT TRUE THEN
                    RAISE EXCEPTION 'RJSC filing reporter must be an active user'
                        USING ERRCODE = '23514';
                END IF;
                IF NEW.filing_status = 'REPORTED_FILED'
                   AND session_user = 'nlc_app_role'
                   AND public.nlc_current_user_principal() IS DISTINCT FROM 'ADMIN'
                   AND NEW.filed_by::uuid IS DISTINCT FROM public.nlc_current_user_id() THEN
                    RAISE EXCEPTION 'RJSC filing reporter must match the signed runtime actor'
                        USING ERRCODE = '42501';
                END IF;
            END IF;

            IF NEW.filing_status = 'VERIFIED_FILED' THEN
                IF NEW.filed_by IS NULL THEN
                    RAISE EXCEPTION 'A verified RJSC filing requires a recorded reporter identity'
                        USING ERRCODE = '23514';
                END IF;
                IF NEW.filed_date IS NULL
                   OR NEW.filing_evidence_document_id IS NULL
                   OR NEW.filing_evidence_sha256 IS NULL
                   OR NEW.filing_verified_at IS NULL
                   OR NEW.filing_verified_by IS NULL THEN
                    RAISE EXCEPTION 'Verified RJSC filing requires complete evidence provenance'
                        USING ERRCODE = '23514';
                END IF;
                IF NEW.filed_by = NEW.filing_verified_by THEN
                    RAISE EXCEPTION 'RJSC filing reporter and verifier must be different users'
                        USING ERRCODE = '23514';
                END IF;

                SELECT u.role::text, u.is_active
                  INTO reviewer_role, reviewer_active
                  FROM public.users AS u
                 WHERE u.id = NEW.filing_verified_by;
                IF NOT FOUND OR reviewer_active IS NOT TRUE
                   OR reviewer_role NOT IN ('SUPER_ADMIN', 'ADMIN_STAFF', 'LEGAL_STAFF') THEN
                    RAISE EXCEPTION 'RJSC filing verifier must be an active authorized staff user'
                        USING ERRCODE = '23514';
                END IF;

                -- Runtime writes must bind the verifier to the cryptographically
                -- authenticated database principal. A client cannot nominate a
                -- different staff UUID in a direct SQL UPDATE.
                IF session_user = 'nlc_app_role'
                   AND public.nlc_current_user_principal() IS DISTINCT FROM 'ADMIN'
                   AND NEW.filing_verified_by IS DISTINCT FROM public.nlc_current_user_id() THEN
                    RAISE EXCEPTION 'RJSC filing verifier must match the signed runtime actor'
                        USING ERRCODE = '42501';
                END IF;

                SELECT d.*
                  INTO evidence
                  FROM public.documents AS d
                 WHERE d.id = NEW.filing_evidence_document_id
                 FOR SHARE;

                IF NOT FOUND THEN
                    RAISE EXCEPTION 'RJSC filing evidence document does not exist'
                        USING ERRCODE = '23503';
                END IF;
                IF evidence.company_id IS DISTINCT FROM NEW.company_id THEN
                    RAISE EXCEPTION 'RJSC filing evidence must belong to the filing company'
                        USING ERRCODE = '23514';
                END IF;
                IF evidence.document_type::text <> 'STATUTORY_NOTICE'
                   OR evidence.is_active IS NOT TRUE
                   OR evidence.s3_key IS NULL
                   OR btrim(evidence.s3_key) = ''
                   OR evidence.file_size_bytes IS NULL
                   OR evidence.file_size_bytes <= 0
                   OR evidence.ai_generated IS DISTINCT FROM FALSE
                   OR evidence.human_approved IS DISTINCT FROM TRUE
                   OR evidence.approved_by IS NULL
                   OR evidence.approved_at IS NULL THEN
                    RAISE EXCEPTION 'RJSC filing evidence is not an active, human-approved statutory receipt'
                        USING ERRCODE = '23514';
                END IF;
                IF evidence.checksum_sha256 IS NULL
                   OR evidence.checksum_sha256 !~ '^[0-9A-Fa-f]{64}$'
                   OR lower(NEW.filing_evidence_sha256) IS DISTINCT FROM lower(evidence.checksum_sha256) THEN
                    RAISE EXCEPTION 'RJSC filing evidence checksum does not match the stored document'
                        USING ERRCODE = '23514';
                END IF;
                SELECT u.role::text, u.is_active
                  INTO approver_role, approver_active
                  FROM public.users AS u
                 WHERE u.id = evidence.approved_by;
                IF NOT FOUND OR approver_active IS NOT TRUE
                   OR approver_role NOT IN ('SUPER_ADMIN', 'ADMIN_STAFF', 'LEGAL_STAFF') THEN
                    RAISE EXCEPTION 'Receipt approver must be an active authorized staff user'
                        USING ERRCODE = '23514';
                END IF;
                IF evidence.approved_by = NEW.filed_by
                   OR evidence.approved_by = NEW.filing_verified_by THEN
                    RAISE EXCEPTION 'Receipt approver must be independent of reporter and verifier'
                        USING ERRCODE = '23514';
                END IF;
                IF evidence.approved_at::date < NEW.filed_date
                   OR evidence.approved_at > clock_timestamp()
                   OR NEW.filing_verified_at < evidence.approved_at
                   OR NEW.filing_verified_at > clock_timestamp() THEN
                    RAISE EXCEPTION 'RJSC filing evidence approval/verification dates are invalid'
                        USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $nlc$;
    """)

    op.execute("""
        CREATE TRIGGER trg_rjsc_filing_verification_integrity
        BEFORE INSERT OR UPDATE
        ON public.rjsc_form_filings
        FOR EACH ROW
        EXECUTE FUNCTION public.enforce_rjsc_filing_verification();
    """)

    op.execute("""
        CREATE TRIGGER trg_prevent_reported_rjsc_filing_delete
        BEFORE DELETE ON public.rjsc_form_filings
        FOR EACH ROW
        EXECUTE FUNCTION public.enforce_rjsc_filing_verification();
    """)

    # The receipt itself is part of the verified legal evidence. Once referenced
    # by a verified filing, its identity, bytes, approval and availability must
    # not be changed underneath the filing's stored checksum.
    op.execute("""
        CREATE OR REPLACE FUNCTION public.prevent_verified_rjsc_evidence_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $nlc$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF EXISTS (
                    SELECT 1
                      FROM public.rjsc_form_filings AS f
                     WHERE f.filing_status = 'VERIFIED_FILED'
                       AND f.filing_evidence_document_id = OLD.id
                ) THEN
                    RAISE EXCEPTION 'A receipt document bound to a verified RJSC filing cannot be deleted'
                        USING ERRCODE = '55000';
                END IF;
                RETURN OLD;
            END IF;

            IF EXISTS (
                SELECT 1
                  FROM public.rjsc_form_filings AS f
                 WHERE f.filing_status = 'VERIFIED_FILED'
                   AND f.filing_evidence_document_id = OLD.id
            ) AND (
                NEW.id IS DISTINCT FROM OLD.id
                OR NEW.company_id IS DISTINCT FROM OLD.company_id
                OR NEW.document_type IS DISTINCT FROM OLD.document_type
                OR NEW.is_active IS DISTINCT FROM OLD.is_active
                OR NEW.s3_key IS DISTINCT FROM OLD.s3_key
                OR NEW.file_size_bytes IS DISTINCT FROM OLD.file_size_bytes
                OR NEW.checksum_sha256 IS DISTINCT FROM OLD.checksum_sha256
                OR NEW.ai_generated IS DISTINCT FROM OLD.ai_generated
                OR NEW.human_approved IS DISTINCT FROM OLD.human_approved
                OR NEW.approved_by IS DISTINCT FROM OLD.approved_by
                OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
                OR NEW.title IS DISTINCT FROM OLD.title
                OR NEW.financial_year IS DISTINCT FROM OLD.financial_year
                OR NEW.version IS DISTINCT FROM OLD.version
                OR NEW.mime_type IS DISTINCT FROM OLD.mime_type
                OR NEW.ai_model_used IS DISTINCT FROM OLD.ai_model_used
                OR NEW.ai_output_log_id IS DISTINCT FROM OLD.ai_output_log_id
                OR NEW.in_review_queue IS DISTINCT FROM OLD.in_review_queue
                OR NEW.auto_sent_blocked IS DISTINCT FROM OLD.auto_sent_blocked
                OR NEW.is_client_visible IS DISTINCT FROM OLD.is_client_visible
                OR NEW.client_released_at IS DISTINCT FROM OLD.client_released_at
                OR NEW.created_by IS DISTINCT FROM OLD.created_by
                OR NEW.notes IS DISTINCT FROM OLD.notes
                OR NEW.created_at IS DISTINCT FROM OLD.created_at
            ) THEN
                RAISE EXCEPTION 'A receipt document bound to a verified RJSC filing is immutable'
                    USING ERRCODE = '55000';
            END IF;
            RETURN NEW;
        END;
        $nlc$;
    """)

    op.execute("""
        CREATE TRIGGER trg_prevent_verified_rjsc_evidence_mutation
        BEFORE UPDATE
        ON public.documents
        FOR EACH ROW
        EXECUTE FUNCTION public.prevent_verified_rjsc_evidence_mutation();
    """)

    op.execute("""
        CREATE TRIGGER trg_prevent_verified_rjsc_evidence_delete
        BEFORE DELETE ON public.documents
        FOR EACH ROW
        EXECUTE FUNCTION public.prevent_verified_rjsc_evidence_mutation();
    """)

    # The human_approved flag is itself an authorization assertion. Bind
    # runtime approval writes to the signed actor so a tenant editor cannot
    # forge an unrelated staff member's approval metadata.
    op.execute("""
        CREATE OR REPLACE FUNCTION public.enforce_document_human_approval_actor()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $nlc$
        DECLARE
            approver_role text;
            approver_active boolean;
            approval_changed boolean;
        BEGIN
            approval_changed := TG_OP = 'INSERT'
                OR NEW.human_approved IS DISTINCT FROM OLD.human_approved
                OR NEW.approved_by IS DISTINCT FROM OLD.approved_by
                OR NEW.approved_at IS DISTINCT FROM OLD.approved_at;

            IF approval_changed AND NEW.human_approved IS TRUE THEN
                IF NEW.approved_by IS NULL OR NEW.approved_at IS NULL THEN
                    RAISE EXCEPTION 'Human document approval requires approver identity and timestamp'
                        USING ERRCODE = '23514';
                END IF;
                SELECT u.role::text, u.is_active
                  INTO approver_role, approver_active
                  FROM public.users AS u
                 WHERE u.id = NEW.approved_by;
                IF NOT FOUND OR approver_active IS NOT TRUE
                   OR approver_role NOT IN ('SUPER_ADMIN', 'ADMIN_STAFF', 'LEGAL_STAFF') THEN
                    RAISE EXCEPTION 'Document approver must be an active authorized staff user'
                        USING ERRCODE = '23514';
                END IF;
                IF session_user = 'nlc_app_role'
                   AND public.nlc_current_user_principal() IS DISTINCT FROM 'ADMIN'
                   AND NEW.approved_by IS DISTINCT FROM public.nlc_current_user_id() THEN
                    RAISE EXCEPTION 'Document approver must match the signed runtime actor'
                        USING ERRCODE = '42501';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $nlc$;
    """)

    op.execute("""
        CREATE TRIGGER trg_enforce_document_human_approval_actor
        BEFORE INSERT OR UPDATE OF human_approved, approved_by, approved_at
        ON public.documents
        FOR EACH ROW
        EXECUTE FUNCTION public.enforce_document_human_approval_actor();
    """)

    # asyncpg prepared statements accept one SQL command per execution.
    # Keep each revocation explicit; none of the trigger functions is callable
    # by PUBLIC directly.
    op.execute(
        "REVOKE ALL ON FUNCTION public.enforce_rjsc_filing_verification() FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.prevent_verified_rjsc_evidence_mutation() FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.enforce_document_human_approval_actor() FROM PUBLIC"
    )


def downgrade() -> None:
    raise RuntimeError(
        "0152 is forward-only: verified RJSC evidence integrity must not be removed."
    )
