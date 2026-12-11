"""Bind every evaluation run to exact rule-registry and deadline-table hashes."""
from alembic import op
import sqlalchemy as sa

revision = "0134_evaluation_registry_deadline_hashes"
down_revision = "0133_declarative_legal_deadline_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("compliance_evaluation_runs", sa.Column("rule_registry_hash", sa.String(64), nullable=True), schema="public")
    op.add_column("compliance_evaluation_runs", sa.Column("deadline_table_hash", sa.String(64), nullable=True), schema="public")
    op.create_check_constraint(
        "ck_eval_run_rule_registry_hash",
        "compliance_evaluation_runs",
        "rule_registry_hash IS NULL OR rule_registry_hash ~ '^[0-9a-f]{64}$'",
        schema="public",
    )
    op.create_check_constraint(
        "ck_eval_run_deadline_table_hash",
        "compliance_evaluation_runs",
        "deadline_table_hash IS NULL OR deadline_table_hash ~ '^[0-9a-f]{64}

def downgrade() -> None:
    raise RuntimeError(
        "0134 is forward-only: evaluation evidence hashes must remain attached "
        "to historical score records."
    )
",
        schema="public",
    )
    op.add_column("compliance_score_history", sa.Column("rule_registry_hash", sa.String(64), nullable=True), schema="public")
    op.add_column("compliance_score_history", sa.Column("deadline_table_hash", sa.String(64), nullable=True), schema="public")
    op.create_check_constraint(
        "ck_score_history_rule_registry_hash",
        "compliance_score_history",
        "rule_registry_hash IS NULL OR rule_registry_hash ~ '^[0-9a-f]{64}

def downgrade() -> None:
    raise RuntimeError(
        "0134 is forward-only: evaluation evidence hashes must remain attached "
        "to historical score records."
    )
",
        schema="public",
    )
    op.create_check_constraint(
        "ck_score_history_deadline_table_hash",
        "compliance_score_history",
        "deadline_table_hash IS NULL OR deadline_table_hash ~ '^[0-9a-f]{64}

def downgrade() -> None:
    raise RuntimeError(
        "0134 is forward-only: evaluation evidence hashes must remain attached "
        "to historical score records."
    )
",
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0134 is forward-only: evaluation evidence hashes must remain attached "
        "to historical score records."
    )
