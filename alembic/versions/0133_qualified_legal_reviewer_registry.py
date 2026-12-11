"""Add the independently verified Bangladesh legal-reviewer credential registry.

Revision ID: 0133_qualified_legal_reviewer_registry
Revises: 0132_merge_legal_traceability_and_candidate_ledger

The registry is intentionally empty on installation. Only the migration owner
can create credential records after an independent qualification check.
The runtime receives SELECT under a signed privileged service principal only.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0133_qualified_legal_reviewer_registry"
down_revision = "0132_merge_legal_traceability_and_candidate_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_qualified_reviewer_credentials",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "reviewer_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column("jurisdiction", sa.String(20), nullable=False, server_default="BD"),
        sa.Column("enrolment_number", sa.String(160), nullable=False),
        sa.Column("credential_evidence_uri", sa.Text(), nullable=False),
        sa.Column("credential_sha256", sa.String(64), nullable=False),
        sa.Column(
            "verified_by", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("credential_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "jurisdiction = 'BD'",
            name="ck_legal_qualified_reviewer_jurisdiction",
        ),
        sa.CheckConstraint(
            "length(btrim(enrolment_number)) > 0",
            name="ck_legal_qualified_reviewer_enrolment",
        ),
        sa.CheckConstraint(
            "length(btrim(credential_evidence_uri)) > 0",
            name="ck_legal_qualified_reviewer_evidence_uri",
        ),
        sa.CheckConstraint(
            "credential_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_qualified_reviewer_credential_sha256",
        ),
        sa.CheckConstraint(
            "verified_by <> reviewer_id",
            name="ck_legal_qualified_reviewer_two_person",
        ),
        sa.CheckConstraint(
            "credential_version > 0",
            name="ck_legal_qualified_reviewer_positive_version",
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')",
            name="ck_legal_qualified_reviewer_status",
        ),
        sa.CheckConstraint(
            "valid_to IS NULL OR valid_to > valid_from",
            name="ck_legal_qualified_reviewer_validity",
        ),
        sa.UniqueConstraint(
            "reviewer_id", "credential_version",
            name="uq_legal_qualified_reviewer_credential_version",
        ),
    )
    op.create_index(
        "ix_legal_qualified_reviewer_latest",
        "legal_qualified_reviewer_credentials",
        ["reviewer_id", "credential_version"],
    )

    op.execute(
        "ALTER TABLE public.legal_qualified_reviewer_credentials "
        "ENABLE ROW LEVEL SECURITY"
    )
    op.execute(
        "ALTER TABLE public.legal_qualified_reviewer_credentials "
        "FORCE ROW LEVEL SECURITY"
    )
    # The application receives no direct credential-table SELECT. This narrow
    # security-definer lookup exposes only the exact credential row referenced
    # by a legal review, and only to a valid signed application principal.
    op.execute("""
        CREATE FUNCTION public.nlc_get_trusted_legal_reviewer_credential(
            p_record_id uuid,
            p_reviewer_id uuid,
            p_enrolment_number text,
            p_credential_sha256 text,
            p_reviewed_at date,
            p_effective_date date
        )
        RETURNS TABLE (
            id uuid,
            reviewer_id uuid,
            jurisdiction text,
            enrolment_number text,
            credential_evidence_uri text,
            credential_sha256 text,
            verified_by uuid,
            verified_at timestamptz,
            valid_from date,
            valid_to date,
            credential_version integer,
            status text
        )
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT c.id, c.reviewer_id, c.jurisdiction, c.enrolment_number,
                   c.credential_evidence_uri, c.credential_sha256,
                   c.verified_by, c.verified_at, c.valid_from, c.valid_to,
                   c.credential_version, c.status
              FROM public.legal_qualified_reviewer_credentials c
              JOIN public.users reviewer ON reviewer.id = c.reviewer_id
              JOIN public.users verifier ON verifier.id = c.verified_by
             WHERE public.nlc_current_user_context_valid()
               AND (
                   public.nlc_current_user_id() IS NOT NULL
                   OR public.nlc_current_user_principal() IN ('ADMIN', 'CATALOG')
               )
               AND c.id = p_record_id
               AND c.reviewer_id = p_reviewer_id
               AND c.jurisdiction = 'BD'
               AND c.enrolment_number = p_enrolment_number
               AND c.credential_sha256 = p_credential_sha256
               AND c.status = 'ACTIVE'
               AND c.credential_version = (
                   SELECT max(latest.credential_version)
                     FROM public.legal_qualified_reviewer_credentials latest
                    WHERE latest.reviewer_id = c.reviewer_id
               )
               AND c.valid_from <= p_reviewed_at
               AND (c.valid_to IS NULL OR p_reviewed_at < c.valid_to)
               AND c.valid_from <= p_effective_date
               AND (c.valid_to IS NULL OR p_effective_date < c.valid_to)
               AND c.verified_at::date <= p_reviewed_at
               AND c.verified_by <> c.reviewer_id
               AND length(btrim(c.credential_evidence_uri)) > 0
               AND reviewer.is_active IS TRUE
               AND verifier.is_active IS TRUE
               AND verifier.role::text = 'SUPER_ADMIN'
        $$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION public.nlc_get_trusted_legal_reviewer_credential(
            uuid, uuid, text, text, date, date
        ) FROM PUBLIC, nlc_ci_audit_role
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION public.nlc_get_trusted_legal_reviewer_credential(
            uuid, uuid, text, text, date, date
        ) TO nlc_app_role
    """)
    op.execute("""
        REVOKE ALL PRIVILEGES
        ON TABLE public.legal_qualified_reviewer_credentials
        FROM PUBLIC, nlc_app_role, nlc_ci_audit_role
    """)
    op.execute("""
        CREATE TRIGGER legal_qualified_reviewer_credentials_append_only
        BEFORE UPDATE OR DELETE
        ON public.legal_qualified_reviewer_credentials
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_reject_legal_traceability_mutation()
    """)


def downgrade() -> None:
    raise RuntimeError(
        "0133 is forward-only: verified legal-reviewer credentials are append-only."
    )
