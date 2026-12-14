"""Integration contract for the 0125 AGM-001 reconciliation.

Migration before-images are inspected with the isolated test administrator,
not the restricted application role whose RLS policy intentionally hides
migration-only history rows.
"""
from __future__ import annotations

import json
import os

import asyncpg
import pytest

pytestmark = pytest.mark.integration


LEGACY_BASIS = "Section 81, Companies Act 1994 (Bangladesh)"
CANONICAL_BASIS = "Section 81(1), Companies Act 1994 (Bangladesh)"
MIGRATION_REVISION = "0125_reconcile_agm001_statutory_basis"

BEFORE_IMAGE_FIELDS = frozenset({
    "id", "rule_id", "rule_name", "rule_type", "statutory_basis",
    "statutory_effective_date", "description", "verification_status",
    "verified_by", "verified_at", "verification_notes", "rule_condition",
    "default_severity", "score_impact", "revenue_tier", "is_black_override",
    "rule_version", "is_active", "created_by", "last_modified_by",
    "last_modified_at", "created_at", "updated_at",
})
MIGRATION_MUTATED_FIELDS = frozenset({
    "statutory_basis", "description", "rule_condition", "rule_version",
    "last_modified_at", "updated_at",
})


def _json_object(value):
    return json.loads(value) if isinstance(value, str) else value


async def test_0125_persists_complete_agm001_before_image_and_version():
    database_url = os.environ["DATABASE_URL_TEST"].replace("+asyncpg", "", 1)
    connection = await asyncpg.connect(database_url)
    try:
        history_rows = await connection.fetch(
            """
            SELECT version, change_reason, changed_by, actor_type,
                   migration_revision, previous_definition
              FROM public.legal_rule_versions
             WHERE rule_id = 'AGM-001'
               AND migration_revision = $1
            """,
            MIGRATION_REVISION,
        )
        assert len(history_rows) == 1
        history = history_rows[0]
        before = _json_object(history["previous_definition"])

        current = _json_object(await connection.fetchval(
            """
            SELECT to_jsonb(rule)
              FROM public.legal_rules AS rule
             WHERE rule.rule_id = 'AGM-001'
            """
        ))

        assert history["actor_type"] == "MIGRATION"
        assert history["changed_by"] is None
        assert history["migration_revision"] == MIGRATION_REVISION
        assert history["change_reason"]
        assert set(before) == BEFORE_IMAGE_FIELDS
        assert before["rule_id"] == "AGM-001"
        assert before["statutory_basis"] == LEGACY_BASIS
        assert before["rule_name"] == "First AGM Default"
        assert before["rule_type"] == "DEADLINE"
        assert before["description"] == (
            "First AGM not held within 18 months (548 days) of incorporation. "
            "Section 81 is mandatory; no waiver for private companies. "
            "Default counts from day after deadline."
        )
        assert before["rule_condition"] == {
            "check_fn": "check_agm_001",
            "data_points": ["incorporation_date", "first_agm_held", "agm_count"],
            "trigger": "first_agm_held == False AND days_since_incorporation > 548",
        }
        assert before["is_active"] is True
        assert before["rule_version"] == history["version"]

        for field in sorted(BEFORE_IMAGE_FIELDS - MIGRATION_MUTATED_FIELDS):
            assert before[field] == current[field], field

        version_parts = str(history["version"]).split(".")
        assert all(part.isdigit() for part in version_parts)
        version_parts[-1] = str(int(version_parts[-1]) + 1)
        version_after_0125 = ".".join(version_parts)

        history_0128_rows = await connection.fetch(
            """
            SELECT version, change_reason, changed_by, actor_type,
                   migration_revision, previous_definition
              FROM public.legal_rule_versions
             WHERE rule_id = 'AGM-001'
               AND migration_revision = '0128_agm001_calendar_month_definition'
            """
async def test_0125_persists_complete_agm001_before_image_and_version(migration_db):
    history_rows = (
        await migration_db.execute(
            text(
                """
                SELECT version, change_reason, changed_by, actor_type,
                       migration_revision, previous_definition
                  FROM public.legal_rule_versions
                 WHERE rule_id = 'AGM-001'
                   AND migration_revision = :revision
                """
            ),
            {"revision": MIGRATION_REVISION},
        )
    ).mappings().all()

    assert len(history_rows) == 1
    history = history_rows[0]
    before = _json_object(history["previous_definition"])

    current = _json_object(
        (
            await migration_db.execute(
                text(
                    """
                    SELECT to_jsonb(rule) AS row_json
                      FROM public.legal_rules AS rule
                     WHERE rule.rule_id = 'AGM-001'
                    """
                )
            )
        ).scalar_one()
    )

    assert history["actor_type"] == "MIGRATION"
    assert history["changed_by"] is None
    assert history["migration_revision"] == MIGRATION_REVISION
    assert history["change_reason"]
    assert set(before) == BEFORE_IMAGE_FIELDS
    assert before["rule_id"] == "AGM-001"
    assert before["statutory_basis"] == LEGACY_BASIS
    assert before["rule_name"] == "First AGM Default"
    assert before["rule_type"] == "DEADLINE"
    assert before["description"] == (
        "First AGM not held within 18 months (548 days) of incorporation. "
        "Section 81 is mandatory; no waiver for private companies. "
        "Default counts from day after deadline."
    )
    assert before["rule_condition"] == {
        "check_fn": "check_agm_001",
        "data_points": ["incorporation_date", "first_agm_held", "agm_count"],
        "trigger": "first_agm_held == False AND days_since_incorporation > 548",
    }
    assert before["is_active"] is True
    assert before["rule_version"] == history["version"]

    for field in sorted(BEFORE_IMAGE_FIELDS - MIGRATION_MUTATED_FIELDS):
        assert before[field] == current[field], field

    # 0125 records the pre-migration version; its current catalogue version
    # is one increment later. 0128 then records that complete intermediate
    # row and advances the catalogue version a second time.
    version_parts = str(history["version"]).split(".")
    assert all(part.isdigit() for part in version_parts)
    version_parts[-1] = str(int(version_parts[-1]) + 1)
    version_after_0125 = ".".join(version_parts)

    history_0128_rows = (
        await migration_db.execute(
            text(
                """
                SELECT version, change_reason, changed_by, actor_type,
                       migration_revision, previous_definition
                  FROM public.legal_rule_versions
                 WHERE rule_id = 'AGM-001'
                   AND migration_revision = '0128_agm001_calendar_month_definition'
                """
            )
        )
        assert len(history_0128_rows) == 1
        history_0128 = history_0128_rows[0]
        before_0128 = _json_object(history_0128["previous_definition"])
        assert history_0128["actor_type"] == "MIGRATION"
        assert history_0128["changed_by"] is None
        assert history_0128["migration_revision"] == "0128_agm001_calendar_month_definition"
        assert history_0128["change_reason"]
        assert history_0128["version"] == version_after_0125
        assert set(before_0128) == BEFORE_IMAGE_FIELDS
        assert before_0128["rule_version"] == version_after_0125
        assert before_0128["statutory_basis"] == CANONICAL_BASIS
        for field in sorted(BEFORE_IMAGE_FIELDS - MIGRATION_MUTATED_FIELDS):
            assert before_0128[field] == current[field], field
        assert before_0128["description"] == before["description"]
        assert before_0128["rule_condition"] == before["rule_condition"]

        version_parts[-1] = str(int(version_parts[-1]) + 1)
        assert current["rule_version"] == ".".join(version_parts)
        assert current["statutory_basis"] == CANONICAL_BASIS
        assert current["rule_name"] == before["rule_name"]
        assert current["rule_type"] == before["rule_type"]
        assert current["description"] == (
            "First AGM must be held within 18 calendar months of incorporation. "
            "Calculate with calendar-month arithmetic; do not use a fixed-day approximation."
        )
        assert current["rule_condition"] == {
            "check_fn": "check_agm_001",
            "trigger": (
                "agm_history_verified == True AND agm_count == 0 AND "
                "today > add_calendar_months(incorporation_date, 18)"
            ),
            "data_points": ["agm_history_verified", "incorporation_date", "agm_count"],
        }
        assert current["is_active"] is True
    finally:
        await connection.close()
