"""Repair missing 0125 AGM-001 migration history if a later migration clobbered it.

If migration 0125 ran successfully, it must have inserted exactly one
legal_rule_versions row for AGM-001 with migration_revision
'0125_reconcile_agm001_statutory_basis'. If a subsequent migration or a
re-seed destroyed that row, the historical audit trail is incomplete.
This migration restores it using the current AGM-001 row plus the
known 0125 legacy definition, without touching the current catalogue
state.

Idempotent: no-op when the row is present, a loud error if there are
multiple such rows. Downgrade is a no-op — the restored row is the
audit trail we are repairing, not a schema change.
"""

from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa

revision = "0143_repair_agm001_migration_history"
down_revision = "0142_grant_rls_helpers_to_runtime_roles"
branch_labels = None
depends_on = None

RULE_ID = "AGM-001"
MIGRATION_REVISION = "0125_reconcile_agm001_statutory_basis"
LEGACY_BASIS = "Section 81, Companies Act 1994 (Bangladesh)"
LEGACY_RULE_NAME = "First AGM Default"
LEGACY_RULE_TYPE = "DEADLINE"
LEGACY_DESCRIPTION = (
    "First AGM not held within 18 months (548 days) of incorporation. "
    "Section 81 is mandatory; no waiver for private companies. "
    "Default counts from day after deadline."
)
LEGACY_RULE_CONDITION = {
    "check_fn": "check_agm_001",
    "data_points": ["incorporation_date", "first_agm_held", "agm_count"],
    "trigger": "first_agm_held == False AND days_since_incorporation > 548",
}
REPAIR_REASON = (
    "Restore the 0125 AGM-001 statutory-basis reconciliation provenance. "
    "The catalogue row remains at its current state; only the historical "
    "before-image record is re-created so the audit chain stays complete."
)


def upgrade() -> None:
    bind = op.get_bind()

    existing = bind.execute(
        sa.text(
            """
            SELECT COUNT(*) FROM public.legal_rule_versions
             WHERE rule_id = :rule_id
               AND migration_revision = :migration_revision
            """
        ),
        {"rule_id": RULE_ID, "migration_revision": MIGRATION_REVISION},
    ).scalar_one()

    if existing == 1:
        return
    if existing > 1:
        raise RuntimeError(
            f"0143 found {existing} 0125 AGM-001 history rows; refusing to "
            "guess which to keep"
        )

    current = bind.execute(
        sa.text(
            """
            SELECT to_jsonb(rule) AS row_json, rule.rule_version
              FROM public.legal_rules AS rule
             WHERE rule.rule_id = :rule_id
             FOR UPDATE
            """
        ),
        {"rule_id": RULE_ID},
    ).mappings().one_or_none()

    if current is None:
        raise RuntimeError("0143: AGM-001 catalogue row is missing")

    current_row = current["row_json"]
    if isinstance(current_row, str):
        current_row = json.loads(current_row)
    if not isinstance(current_row, dict):
        raise RuntimeError("0143: current AGM-001 row is not a JSON object")

    earliest_version = bind.execute(
        sa.text(
            """
            SELECT version FROM public.legal_rule_versions
             WHERE rule_id = :rule_id
             ORDER BY changed_at ASC, id ASC
             LIMIT 1
            """
        ),
        {"rule_id": RULE_ID},
    ).scalar_one_or_none()

    if earliest_version:
        before_version = str(earliest_version)
    else:
        parts = str(current["rule_version"]).split(".")
        if not parts or not parts[-1].isdigit():
            raise RuntimeError(
                "0143 cannot derive before_version from rule_version "
                f"{current['rule_version']!r}"
            )
        parts[-1] = str(max(0, int(parts[-1]) - 1))
        before_version = ".".join(parts)

    before = dict(current_row)
    before["rule_id"] = RULE_ID
    before["rule_name"] = LEGACY_RULE_NAME
    before["rule_type"] = LEGACY_RULE_TYPE
    before["statutory_basis"] = LEGACY_BASIS
    before["description"] = LEGACY_DESCRIPTION
    before["rule_condition"] = LEGACY_RULE_CONDITION
    before["is_active"] = True
    before["rule_version"] = before_version

    bind.execute(
        sa.text(
            """
            INSERT INTO public.legal_rule_versions
                (rule_id, version, change_reason, changed_by, changed_at,
                 previous_definition, sro_reference, actor_type,
                 migration_revision)
            VALUES
                (:rule_id, :version, :change_reason, NULL, now(),
                 CAST(:previous_definition AS jsonb), NULL,
                 'MIGRATION', :migration_revision)
            """
        ),
        {
            "rule_id": RULE_ID,
            "version": before_version,
            "change_reason": REPAIR_REASON,
            "previous_definition": json.dumps(
                before,
                sort_keys=True,
                separators=(",", ":"),
                default=str,
            ),
            "migration_revision": MIGRATION_REVISION,
        },
    )


def downgrade() -> None:
    # Intentionally a no-op: this migration repairs the audit trail rather
    # than modifying the schema, and removing the restored row would leave
    # the database in the same broken state the migration just fixed.
    pass
