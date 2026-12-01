"""Add an append-only staging ledger for canonical rule revision candidates.

Revision ID: 0129_canonical_rule_revision_candidate_ledger
Revises: 0128_agm001_calendar_month_definition

Candidate rows preserve source proposals without asserting statutory commencement,
canonical identity resolution, legal approval, or scoring eligibility. Effective
dates are nullable until supported by authoritative source evidence.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0129_canonical_rule_revision_candidate_ledger"
down_revision = "0128_agm001_calendar_month_definition"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_rule_revision_candidates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("jurisdiction", sa.String(8), nullable=False),
        sa.Column("source_namespace", sa.String(255), nullable=False),
        sa.Column("historical_rule_id", sa.String(100), nullable=False),
        sa.Column("source_revision_key", sa.String(255), nullable=False),
        sa.Column("candidate_sequence", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_candidate_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_revision_candidates.id", ondelete="RESTRICT"),
                  nullable=True),
        sa.Column("canonical_rule_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_rule_identities.id", ondelete="RESTRICT"),
                  nullable=True),
        sa.Column("candidate_revision_number", sa.Integer(), nullable=True),
        sa.Column("proposed_effective_from", sa.Date(), nullable=True),
        sa.Column("proposed_effective_to", sa.Date(), nullable=True),
        sa.Column("legal_source_ref", sa.String(2000), nullable=True),
        sa.Column("legal_source_sha256", sa.String(64), nullable=True),
        sa.Column("definition_json", postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False),
        sa.Column("definition_canonical_text", sa.Text(), nullable=False),
        sa.Column("definition_canonical_json", sa.Text(), nullable=False),
        sa.Column("definition_sha256", sa.String(64), nullable=False),
        sa.Column("evaluator_name", sa.String(255), nullable=True),
        sa.Column("evaluator_version", sa.String(100), nullable=True),
        sa.Column("evaluator_artifact_sha256", sa.String(64), nullable=True),
        sa.Column("candidate_status", sa.String(32), nullable=False,
                  server_default="SOURCE_CANDIDATE"),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("evidence_json", postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(160), nullable=True),
        sa.CheckConstraint(
            "candidate_status IN ('SOURCE_CANDIDATE', 'NEEDS_SOURCE_REVIEW', "
            "'NEEDS_IDENTITY_REVIEW', 'READY_FOR_REVIEW', 'REJECTED')",
            name="ck_legal_rule_revision_candidate_status",
        ),
        sa.CheckConstraint(
            "candidate_revision_number IS NULL OR candidate_revision_number > 0",
            name="ck_legal_rule_revision_candidate_number",
        ),
        sa.CheckConstraint(
            "candidate_sequence > 0",
            name="ck_legal_rule_revision_candidate_sequence",
        ),
        sa.CheckConstraint(
            "btrim(jurisdiction) <> '' AND btrim(source_namespace) <> '' "
            "AND btrim(historical_rule_id) <> '' AND btrim(source_revision_key) <> ''",
            name="ck_legal_rule_revision_candidate_source_keys_nonblank",
        ),
        sa.CheckConstraint(
            "(legal_source_ref IS NULL AND legal_source_sha256 IS NULL) OR "
            "(legal_source_ref IS NOT NULL AND btrim(legal_source_ref) <> '' "
            "AND legal_source_sha256 IS NOT NULL)",
            name="ck_legal_rule_revision_candidate_source_pair",
        ),
        sa.CheckConstraint(
            "(evaluator_name IS NULL AND evaluator_version IS NULL "
            "AND evaluator_artifact_sha256 IS NULL) OR "
            "(evaluator_name IS NOT NULL AND btrim(evaluator_name) <> '' "
            "AND evaluator_version IS NOT NULL AND btrim(evaluator_version) <> '' "
            "AND evaluator_artifact_sha256 IS NOT NULL)",
            name="ck_legal_rule_revision_candidate_evaluator_pair",
        ),
        sa.CheckConstraint(
            "candidate_status <> 'READY_FOR_PRODUCT_REVIEW' OR "
            "(canonical_rule_id IS NOT NULL AND legal_source_ref IS NOT NULL "
            "AND legal_source_sha256 IS NOT NULL AND evaluator_name IS NOT NULL "
            "AND evaluator_version IS NOT NULL AND evaluator_artifact_sha256 IS NOT NULL)",
            name="ck_legal_rule_revision_candidate_ready_evidence",
        ),
        sa.CheckConstraint(
            "(legal_source_ref IS NULL AND legal_source_sha256 IS NULL) OR "
            "(legal_source_ref IS NOT NULL AND btrim(legal_source_ref) <> '' "
            "AND legal_source_sha256 IS NOT NULL)",
            name="ck_legal_rule_revision_candidate_source_pair",
        ),
        sa.CheckConstraint(
            "(evaluator_name IS NULL AND evaluator_version IS NULL "
            "AND evaluator_artifact_sha256 IS NULL) OR "
            "(evaluator_name IS NOT NULL AND btrim(evaluator_name) <> '' "
            "AND evaluator_version IS NOT NULL AND btrim(evaluator_version) <> '' "
            "AND evaluator_artifact_sha256 IS NOT NULL)",
            name="ck_legal_rule_revision_candidate_evaluator_pair",
        ),
        sa.CheckConstraint(
            "candidate_status <> 'READY_FOR_REVIEW' OR "
            "(canonical_rule_id IS NOT NULL AND legal_source_ref IS NOT NULL "
            "AND legal_source_sha256 IS NOT NULL AND evaluator_name IS NOT NULL "
            "AND evaluator_version IS NOT NULL AND evaluator_artifact_sha256 IS NOT NULL)",
            name="ck_legal_rule_revision_candidate_ready_evidence",
        ),
        sa.CheckConstraint(
            "proposed_effective_to IS NULL OR proposed_effective_from IS NULL "
            "OR proposed_effective_to > proposed_effective_from",
            name="ck_legal_rule_revision_candidate_interval",
        ),
        sa.CheckConstraint(
            "definition_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_rule_revision_candidate_definition_sha256",
        ),
        sa.CheckConstraint(
            "legal_source_sha256 IS NULL OR legal_source_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_rule_revision_candidate_source_sha256",
        ),
        sa.CheckConstraint(
            "evaluator_artifact_sha256 IS NULL OR "
            "evaluator_artifact_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_rule_revision_candidate_evaluator_sha256",
        ),
        sa.UniqueConstraint(
            "source_namespace", "historical_rule_id", "source_revision_key",
            "candidate_sequence",
            name="uq_legal_rule_revision_candidate_source_sequence",
        ),
    )
    op.create_index(
        "ix_legal_rule_revision_candidate_identity",
        "legal_rule_revision_candidates",
        ["canonical_rule_id", "candidate_status"],
    )
    op.create_index(
        "ix_legal_rule_revision_candidate_source",
        "legal_rule_revision_candidates",
        ["source_namespace", "historical_rule_id"],
    )
    op.execute("""
        CREATE FUNCTION public.validate_legal_rule_revision_candidate_insert()
        RETURNS trigger LANGUAGE plpgsql AS $candidate_validate$
        DECLARE
            identity_jurisdiction text;
            previous_candidate public.legal_rule_revision_candidates%ROWTYPE;
        BEGIN
            IF NEW.definition_canonical_text::jsonb IS DISTINCT FROM NEW.definition_json
               OR encode(sha256(convert_to(NEW.definition_canonical_text, 'UTF8')), 'hex')
                    <> NEW.definition_sha256 THEN
                RAISE EXCEPTION 'candidate definition text, JSON and SHA-256 do not match';
            END IF;

            IF NEW.canonical_rule_id IS NOT NULL THEN
                SELECT jurisdiction INTO identity_jurisdiction
                  FROM public.legal_rule_identities
                 WHERE id = NEW.canonical_rule_id;
                IF identity_jurisdiction IS NULL
                   OR identity_jurisdiction <> NEW.jurisdiction THEN
                    RAISE EXCEPTION 'candidate jurisdiction must match its canonical identity';
                END IF;
            END IF;

            IF NEW.candidate_sequence = 1 THEN
                IF NEW.supersedes_candidate_id IS NOT NULL THEN
                    RAISE EXCEPTION 'first candidate sequence cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_candidate_id IS NULL THEN
                    RAISE EXCEPTION 'candidate correction must link its superseded candidate';
                END IF;
                SELECT * INTO previous_candidate
                  FROM public.legal_rule_revision_candidates
                 WHERE id = NEW.supersedes_candidate_id;
                IF NOT FOUND
                   OR previous_candidate.source_namespace <> NEW.source_namespace
                   OR previous_candidate.historical_rule_id <> NEW.historical_rule_id
                   OR previous_candidate.source_revision_key <> NEW.source_revision_key
                   OR previous_candidate.candidate_sequence <> NEW.candidate_sequence - 1 THEN
                    RAISE EXCEPTION 'superseded candidate must be the immediate prior sequence for the same source key';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $candidate_validate$;
    """)
    op.execute("""
        CREATE TRIGGER trg_legal_rule_revision_candidates_validate
        BEFORE INSERT ON public.legal_rule_revision_candidates
        FOR EACH ROW EXECUTE FUNCTION
            public.validate_legal_rule_revision_candidate_insert()
    """)
    op.execute("""
        REVOKE EXECUTE ON FUNCTION public.validate_legal_rule_revision_candidate_insert()
            FROM PUBLIC, nlc_app_role, nlc_ci_audit_role
    """)
    op.execute("""
        CREATE FUNCTION public.reject_legal_rule_revision_candidate_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $candidate_immutable$
        BEGIN
            RAISE EXCEPTION
                'legal_rule_revision_candidates is append-only; create a superseding candidate';
        END;
        $candidate_immutable$;
    """)
    op.execute("""
        CREATE TRIGGER trg_legal_rule_revision_candidates_immutable
        BEFORE UPDATE OR DELETE ON public.legal_rule_revision_candidates
        FOR EACH ROW EXECUTE FUNCTION
            public.reject_legal_rule_revision_candidate_mutation()
    """)
    op.execute("""
        CREATE TRIGGER trg_legal_rule_revision_candidates_no_truncate
        BEFORE TRUNCATE ON public.legal_rule_revision_candidates
        FOR EACH STATEMENT EXECUTE FUNCTION
            public.reject_legal_rule_revision_candidate_mutation()
    """)
    op.execute("""
        CREATE FUNCTION public.validate_legal_rule_revision_candidate()
        RETURNS trigger LANGUAGE plpgsql AS $candidate_validate$
        BEGIN
            IF NEW.definition_canonical_json::jsonb IS DISTINCT FROM NEW.definition_json
               OR encode(digest(convert_to(NEW.definition_canonical_json, 'UTF8'), 'sha256'), 'hex') <> NEW.definition_sha256 THEN
                RAISE EXCEPTION 'Candidate definition JSON or SHA-256 mismatch'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $candidate_validate$;
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.validate_legal_rule_revision_candidate() "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )
    op.execute("""
        CREATE TRIGGER trg_legal_rule_revision_candidates_validate
        BEFORE INSERT ON public.legal_rule_revision_candidates
        FOR EACH ROW EXECUTE FUNCTION public.validate_legal_rule_revision_candidate()
    """)
    op.execute("ALTER TABLE public.legal_rule_revision_candidates ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_rule_revision_candidates FORCE ROW LEVEL SECURITY")
    op.execute("""
        REVOKE ALL PRIVILEGES ON TABLE public.legal_rule_revision_candidates
            FROM PUBLIC, nlc_app_role, nlc_ci_audit_role
    """)
    op.execute("""
        REVOKE EXECUTE ON FUNCTION public.reject_legal_rule_revision_candidate_mutation()
            FROM PUBLIC, nlc_app_role, nlc_ci_audit_role
    """)
    op.execute("""
        COMMENT ON TABLE public.legal_rule_revision_candidates IS
            'Append-only evidence staging. Candidate rows are not canonical revisions, legal approval, or score authorisation.'
    """)


def downgrade() -> None:
    raise RuntimeError(
        "0129 is forward-only: preserve candidate provenance and use a reviewed "
        "forward migration for any future access or lifecycle change."
    )
