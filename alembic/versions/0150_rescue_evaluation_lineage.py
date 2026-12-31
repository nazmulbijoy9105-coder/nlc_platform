"""Bind rescue plans to their originating immutable evaluation.

Revision ID: 0150_rescue_evaluation_lineage
Revises: 0149_sync_canonical_rule_definitions

Historical plans remain explicitly unbound; new plan creation is guarded in
the application and requires a complete evaluation snapshot tuple.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0150_rescue_evaluation_lineage"
down_revision = "0149_sync_canonical_rule_definitions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "compliance_evaluation_runs",
        sa.Column("legal_proposition_release_version", sa.String(length=64), nullable=True),
    )
    op.create_check_constraint(
        "ck_evaluation_run_legal_proposition_release_hash",
        "compliance_evaluation_runs",
        "legal_proposition_release_version IS NULL OR "
        "legal_proposition_release_version ~ '^[0-9a-f]{64}$'",
    )
    op.add_column("rescue_plans", sa.Column("evaluation_run_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("rescue_plans", sa.Column("evaluation_outcome_hash", sa.String(length=64), nullable=True))
    op.add_column("rescue_plans", sa.Column("evidence_snapshot_hash", sa.String(length=64), nullable=True))
    op.add_column("rescue_plans", sa.Column("legal_proposition_release_version", sa.String(length=200), nullable=True))
    op.create_foreign_key(
        "fk_rescue_plans_evaluation_run_id",
        "rescue_plans", "compliance_evaluation_runs",
        ["evaluation_run_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_rescue_plan_evaluation_lineage_complete",
        "rescue_plans",
        "(evaluation_run_id IS NULL AND evaluation_outcome_hash IS NULL AND "
        "evidence_snapshot_hash IS NULL AND legal_proposition_release_version IS NULL) OR "
        "(evaluation_run_id IS NOT NULL AND evaluation_outcome_hash ~ '^[0-9a-f]{64}$' "
        "AND evidence_snapshot_hash ~ '^[0-9a-f]{64}$' "
        "AND legal_proposition_release_version IS NOT NULL "
        "AND btrim(legal_proposition_release_version) <> '')",
    )
    op.execute("""
        CREATE FUNCTION public.nlc_guard_rescue_plan_evaluation_lineage()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.evaluation_run_id IS DISTINCT FROM OLD.evaluation_run_id
             OR NEW.evaluation_outcome_hash IS DISTINCT FROM OLD.evaluation_outcome_hash
             OR NEW.evidence_snapshot_hash IS DISTINCT FROM OLD.evidence_snapshot_hash
             OR NEW.legal_proposition_release_version IS DISTINCT FROM OLD.legal_proposition_release_version
             OR NEW.source_rule_ids IS DISTINCT FROM OLD.source_rule_ids
          THEN
            RAISE EXCEPTION 'rescue plan evaluation lineage is immutable';
          END IF;
          RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER trg_rescue_plan_evaluation_lineage_immutable
        BEFORE UPDATE ON public.rescue_plans
        FOR EACH ROW EXECUTE FUNCTION public.nlc_guard_rescue_plan_evaluation_lineage()
    """)


def downgrade() -> None:
    raise RuntimeError("0150 is forward-only; preserve rescue evaluation lineage.")
