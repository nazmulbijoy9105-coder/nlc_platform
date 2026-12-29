"""Add evidence-backed verification provenance to RJSC filing records.

Revision ID: 0150_rjsc_filing_verification_provenance
Revises: 0149_sync_canonical_rule_definitions

Legacy FILED rows are conservatively reclassified as REPORTED_FILED because
the prior schema did not require a filing receipt document or reviewer trail.
No existing row is promoted to VERIFIED_FILED.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0150_rjsc_filing_verification_provenance"
down_revision = "0149_sync_canonical_rule_definitions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "rjsc_form_filings",
        sa.Column("legacy_unverified_due_date", sa.Date(), nullable=True),
        schema="public",
    )
    op.add_column(
        "rjsc_form_filings",
        sa.Column("legacy_unverified_filing_status", sa.String(20), nullable=True),
        schema="public",
    )
    op.add_column(
        "rjsc_form_filings",
        sa.Column("filing_evidence_document_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "rjsc_form_filings",
        sa.Column("filing_evidence_sha256", sa.String(64), nullable=True),
        schema="public",
    )
    op.add_column(
        "rjsc_form_filings",
        sa.Column("filing_verified_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "rjsc_form_filings",
        sa.Column("filing_verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        schema="public",
    )
    op.create_foreign_key(
        "fk_rjsc_form_filings_evidence_document",
        "rjsc_form_filings",
        "documents",
        ["filing_evidence_document_id"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_rjsc_form_filings_verified_by",
        "rjsc_form_filings",
        "users",
        ["filing_verified_by"],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="RESTRICT",
    )
    # A receipt document is evidence for at most one filing. The column is
    # newly added and NULL for legacy rows, so the unique constraint is safe
    # on upgrade and also closes concurrent reuse at the database boundary.
    op.create_unique_constraint(
        "uq_rjsc_form_filing_evidence_document",
        "rjsc_form_filings",
        ["filing_evidence_document_id"],
        schema="public",
    )

    # Preserve the previous status labels and due dates as non-operative history.
    # Neither the old FILED nor OVERDUE label has the evidence/trigger binding
    # required for a verified filing or statutory deadline conclusion.
    op.execute(
        sa.text(
            "UPDATE public.rjsc_form_filings "
            "SET legacy_unverified_filing_status = filing_status "
            "WHERE filing_status IN ('FILED', 'OVERDUE') "
            "AND legacy_unverified_filing_status IS NULL"
        )
    )
    # Historical due dates have no persisted trigger/evidence binding in this
    # table, so they cannot safely drive overdue labels. Clear them rather than
    # preserving an unsupported statutory conclusion.
    op.execute(
        sa.text(
            "UPDATE public.rjsc_form_filings "
            "SET legacy_unverified_due_date = due_date "
            "WHERE due_date IS NOT NULL AND legacy_unverified_due_date IS NULL"
        )
    )
    op.execute(sa.text("UPDATE public.rjsc_form_filings SET due_date = NULL WHERE due_date IS NOT NULL"))
    op.execute(
        sa.text(
            "UPDATE public.rjsc_form_filings SET filing_status = 'PENDING' "
            "WHERE filing_status = 'OVERDUE'"
        )
    )

    # A historical FILED label did not prove that a receipt was reviewed.
    # Preserve its date and receipt number, but remove the unsupported
    # implication of independent verification.
    op.execute(
        sa.text(
            "UPDATE public.rjsc_form_filings "
            "SET filing_status = 'REPORTED_FILED' "
            "WHERE filing_status = 'FILED'"
        )
    )
    op.create_check_constraint(
        "ck_rjsc_form_filing_status",
        "rjsc_form_filings",
        "filing_status IN ('PENDING', 'REPORTED_FILED', 'VERIFIED_FILED', 'OVERDUE')",
        schema="public",
    )
    op.execute(sa.text("""
        DO $nlc$
        DECLARE unsupported_count bigint;
        BEGIN
            SELECT count(*) INTO unsupported_count
            FROM public.rjsc_form_filings f
            JOIN public.companies c ON c.id = f.company_id
            WHERE c.company_type::text IS DISTINCT FROM 'PRIVATE_LIMITED';
            IF unsupported_count > 0 THEN
                RAISE EXCEPTION '0150 blocked: % existing RJSC filing rows belong to non-PRIVATE_LIMITED companies', unsupported_count;
            END IF;
        END;
        $nlc$;
    """))
    op.execute(sa.text("""
        CREATE OR REPLACE FUNCTION public.enforce_rjsc_form_private_limited_company()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $nlc$
        DECLARE company_kind text;
        BEGIN
            SELECT company_type::text INTO company_kind
            FROM public.companies WHERE id = NEW.company_id;
            IF company_kind IS DISTINCT FROM 'PRIVATE_LIMITED' THEN
                RAISE EXCEPTION 'RJSC form filings are restricted to PRIVATE_LIMITED companies'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $nlc$;
    """))
    op.execute(sa.text("""
        CREATE TRIGGER trg_rjsc_form_private_limited_company
        BEFORE INSERT OR UPDATE OF company_id ON public.rjsc_form_filings
        FOR EACH ROW EXECUTE FUNCTION public.enforce_rjsc_form_private_limited_company();
    """))
    op.execute(sa.text("""
        CREATE OR REPLACE FUNCTION public.prevent_company_type_change_with_rjsc_filings()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $nlc$
        BEGIN
            IF NEW.company_type::text IS DISTINCT FROM 'PRIVATE_LIMITED'
               AND EXISTS (SELECT 1 FROM public.rjsc_form_filings f WHERE f.company_id = NEW.id) THEN
                RAISE EXCEPTION 'Company type cannot leave PRIVATE_LIMITED while RJSC filing records exist'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $nlc$;
    """))
    op.execute(sa.text("""
        CREATE TRIGGER trg_company_type_rjsc_filing_boundary
        BEFORE UPDATE OF company_type ON public.companies
        FOR EACH ROW EXECUTE FUNCTION public.prevent_company_type_change_with_rjsc_filings();
    """))
    op.create_check_constraint(
        "ck_rjsc_form_verified_filing_provenance",
        "rjsc_form_filings",
        "filing_status <> 'VERIFIED_FILED' OR ("
        "filed_date IS NOT NULL "
        "AND filing_evidence_document_id IS NOT NULL "
        "AND filing_evidence_sha256 IS NOT NULL "
        "AND length(filing_evidence_sha256) = 64 "
        "AND translate(filing_evidence_sha256, '0123456789abcdef', '') = '' "
        "AND filing_verified_at IS NOT NULL "
        "AND filing_verified_by IS NOT NULL)",
        schema="public",
    )
    # Reporter/date/receipt provenance is immutable after the first report.
    # Verification may add evidence metadata and change only the status.
    op.execute(sa.text("""
        CREATE OR REPLACE FUNCTION public.prevent_rjsc_filing_report_rewrite()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $nlc$
        BEGIN
            IF OLD.filing_status IN ('REPORTED_FILED', 'VERIFIED_FILED')
               AND (
                   NEW.filed_by IS DISTINCT FROM OLD.filed_by
                   OR NEW.filed_date IS DISTINCT FROM OLD.filed_date
                   OR NEW.rjsc_receipt_number IS DISTINCT FROM OLD.rjsc_receipt_number
               ) THEN
                RAISE EXCEPTION 'RJSC filing report provenance is immutable once reported'
                    USING ERRCODE = '55000';
            END IF;
            IF OLD.filing_status = 'VERIFIED_FILED'
               AND NEW.filing_status IS DISTINCT FROM 'VERIFIED_FILED' THEN
                RAISE EXCEPTION 'Verified RJSC filing status cannot be downgraded'
                    USING ERRCODE = '55000';
            END IF;
            RETURN NEW;
        END;
        $nlc$;
    """))
    op.execute(sa.text("""
        CREATE TRIGGER trg_rjsc_form_report_provenance_immutable
        BEFORE UPDATE ON public.rjsc_form_filings
        FOR EACH ROW EXECUTE FUNCTION public.prevent_rjsc_filing_report_rewrite();
    """))


def downgrade() -> None:
    raise RuntimeError(
        "0150 is forward-only: preserve filing evidence and verification history. "
        "Do not restore legacy FILED labels without provenance."
    )
