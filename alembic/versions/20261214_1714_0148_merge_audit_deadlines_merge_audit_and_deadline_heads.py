"""merge audit and deadline heads

NEUM LEX COUNSEL — Database Migration
Revision:  0148_merge_audit_deadlines
Previous:  0145_lock_runtime_legal_proposition_revisions, 0147_director_event_date_provenance
Created:   2026-12-14 17:14:19.204602+06:00

Release Governance Protocol (Part III §7):
  [ ] Legal review completed
  [ ] AI Constitution compliance verified
  [ ] Staging tested (minimum 48 hours)
  [ ] Super Admin approval obtained
  [ ] Rollback plan documented (downgrade() below)
  [ ] Client communication prepared if schema affects UI

NEVER run downgrade() on production without explicit approval.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# ── Revision identifiers ──────────────────────────────────────────────
revision: str = '0148_merge_audit_deadlines'
down_revision: Union[str, None] = ('0145_lock_runtime_legal_proposition_revisions', '0147_director_event_date_provenance')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply this migration."""
    pass


def downgrade() -> None:
    """
    Roll back this migration.
    Document what data may be lost on downgrade.
    """
    pass
