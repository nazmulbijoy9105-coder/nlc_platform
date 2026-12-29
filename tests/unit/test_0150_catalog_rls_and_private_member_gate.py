"""Migration 0150 closes signed catalogue-read and classification-null gaps."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = (
    ROOT / "alembic" / "versions"
    / "0150_catalog_rls_and_private_member_gate.py"
)


def test_signed_catalog_principal_can_read_only_the_public_legal_catalogue():
    source = MIGRATION.read_text(encoding="utf-8")
    for table in (
        "legal_sources",
        "legal_rule_source_mappings",
        "legal_deadline_definitions",
        "legal_rule_release_events",
    ):
        assert f"ALTER POLICY {table}_read_policy" in source
    assert "public.nlc_current_user_context_valid()" in source
    assert "public.nlc_current_user_id() IS NOT NULL" in source
    assert "public.nlc_current_user_principal() = 'CATALOG'" in source
    assert "ALTER POLICY legal_source_authentication_staff_read" in source
    # CATALOG gets SELECT only; authentication INSERT remains staff-bound.
    assert "legal_source_authentication_staff_insert" not in source


def test_first_annual_list_is_allowed_by_the_deadline_ledger():
    source = MIGRATION.read_text(encoding="utf-8")
    assert "ck_legal_deadline_event_type" in source
    assert "'FIRST_ANNUAL_LIST'" in source


def test_unverified_departed_director_liability_is_nullable_unknown():
    source = MIGRATION.read_text(encoding="utf-8")
    model = (ROOT / "app" / "models" / "people.py").read_text(encoding="utf-8")
    assert "UPDATE public.directors SET departed_still_liable = NULL" in source
    assert source.index("op.alter_column(") < source.index(
        "UPDATE public.directors SET departed_still_liable = NULL"
    )
    assert '"departed_still_liable",\n        existing_type=sa.Boolean(),\n        nullable=True' in source
    assert "departed_still_liable: Mapped[bool | None]" in model
    assert "Boolean, nullable=True, default=None" in model


def test_verified_private_company_classification_requires_member_count():
    source = MIGRATION.read_text(encoding="utf-8")
    model = (ROOT / "app" / "models" / "company.py").read_text(encoding="utf-8")
    required = "private_company_member_count IS NOT NULL"
    assert required in model
    range_check = "private_company_member_count BETWEEN 1 AND 50"
    assert required in source
    assert range_check in source
    assert source.index(required) < source.index(range_check)
    assert "private_company_member_limit_evidence_ref IS NOT NULL" in source


def test_migration_is_forward_only_and_follows_canonical_rule_sync():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision = "0150_catalog_rls_and_private_member_gate"' in source
    assert 'down_revision = "0149_sync_canonical_rule_definitions"' in source
    assert "def downgrade()" in source
    assert "0150 is forward-only" in source
