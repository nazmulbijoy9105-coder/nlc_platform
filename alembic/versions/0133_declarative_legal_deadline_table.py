"""Create the declarative, versioned legal deadline table.

Deadline rows are data, not Python constants. No candidate deadline is seeded
without the checklist's source-backed rule/event mapping. The release gate
remains closed until the controlled registry loader has complete in-scope rows.
"""
from alembic import op
import sqlalchemy as sa

revision = "0133_declarative_legal_deadline_table"
down_revision = "0132_merge_legal_traceability_and_candidate_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_deadline_definitions",
        sa.Column("rule_id", sa.String(length=20), primary_key=True),
        sa.Column("form", sa.String(length=40), nullable=False),
        sa.Column("anchor_event", sa.String(length=100), nullable=False),
        sa.Column("deadline_days", sa.Integer(), nullable=False),
        sa.Column("statutory_section", sa.String(length=160), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False, server_default="DISABLED"),
        sa.Column("definition_version", sa.String(length=40), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("deadline_days >= 0", name="ck_legal_deadline_days_nonnegative"),
        sa.CheckConstraint("scope IN ('RJSC_ONLY','OUT_OF_SCOPE','DISABLED')", name="ck_legal_deadline_scope"),
        sa.CheckConstraint(
            "source_sha256 IS NULL OR source_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_legal_deadline_source_sha256",
        ),
        schema="public",
    )
    op.create_index(
        "ix_legal_deadline_enabled_scope",
        "legal_deadline_definitions",
        ["enabled", "scope"],
        schema="public",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0133 is forward-only: deadline definitions are versioned legal data; "
        "retire or supersede rows instead of dropping the table."
    )
