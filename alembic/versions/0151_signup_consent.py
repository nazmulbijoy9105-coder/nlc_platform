"""Record terms acceptance for public signups.

Revision ID: 0151_signup_consent
Revises: 0150_rescue_evaluation_lineage
"""
import sqlalchemy as sa
from alembic import op

revision = "0151_signup_consent"
down_revision = "0150_rescue_evaluation_lineage"
branch_labels = None
depends_on = None


_POLICY = (
    "CREATE POLICY users_auth_insert ON public.users FOR INSERT "
    "WITH CHECK (public.nlc_current_user_principal() = 'AUTH' "
    "AND role::text = 'CLIENT_VIEW_ONLY' AND is_active IS {state})"
)


def _replace_policy(state: str) -> None:
    op.execute("DROP POLICY IF EXISTS users_auth_insert ON public.users")
    op.execute(_POLICY.format(state=state))


def upgrade() -> None:
    # Public signup creates pending (inactive) accounts; the old policy only
    # admitted active ones, so every real signup was rejected.
    _replace_policy("FALSE")
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("terms_version", sa.String(32), nullable=True))


def downgrade() -> None:
    _replace_policy("TRUE")
    op.drop_column("users", "terms_version")
    op.drop_column("users", "terms_accepted_at")
