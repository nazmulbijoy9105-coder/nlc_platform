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
    op.execute("""
        CREATE POLICY legal_qualified_reviewer_signed_read
        ON public.legal_qualified_reviewer_credentials
        FOR SELECT TO nlc_app_role
        USING (
            public.nlc_current_user_context_valid()
            AND (
                public.nlc_current_user_principal() IN ('ADMIN', 'CATALOG')
                OR public.nlc_current_user_is_super_admin()
            )
        )
    """)
    op.execute("""
        REVOKE ALL PRIVILEGES
        ON TABLE public.legal_qualified_reviewer_credentials
        FROM PUBLIC, nlc_app_role, nlc_ci_audit_role
    """)
    op.execute("""
        GRANT SELECT
        ON TABLE public.legal_qualified_reviewer_credentials
        TO nlc_app_role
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
