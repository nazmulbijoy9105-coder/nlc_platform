"""Bind every evaluation run and monthly score to exact registry hashes."""
from alembic import op
import sqlalchemy as sa

revision = "0134_evaluation_registry_deadline_hashes"
down_revision = "0133_declarative_legal_deadline_table"
branch_labels = None
depends_on = None

_HASH_CHECK = (
    "rule_registry_hash IS NULL OR "
    "(length(rule_registry_hash) = 64 AND "
    "translate(rule_registry_hash, '0123456789abcdef', '') = '')"
)
_DEADLINE_HASH_CHECK = (
    "deadline_table_hash IS NULL OR "
    "(length(deadline_table_hash) = 64 AND "
    "translate(deadline_table_hash, '0123456789abcdef', '') = '')"
)


def _add_hash_columns(table_name: str, prefix: str) -> None:
    op.add_column(
        table_name,
        sa.Column("rule_registry_hash", sa.String(64), nullable=True),
        schema="public",
    )
    op.add_column(
        table_name,
        sa.Column("deadline_table_hash", sa.String(64), nullable=True),
        schema="public",
    )
    op.create_check_constraint(
        f"ck_{prefix}_rule_registry_hash",
        table_name,
        _HASH_CHECK,
        schema="public",
    )
    op.create_check_constraint(
        f"ck_{prefix}_deadline_table_hash",
        table_name,
        _DEADLINE_HASH_CHECK,
        schema="public",
    )


def upgrade() -> None:
    _add_hash_columns("compliance_evaluation_runs", "eval_run")
    _add_hash_columns("compliance_score_history", "score_history")


def downgrade() -> None:
    raise RuntimeError(
        "0134 is forward-only: evaluation evidence hashes must remain attached "
        "to historical score records."
    )
