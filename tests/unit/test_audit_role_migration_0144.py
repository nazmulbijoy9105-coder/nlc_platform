from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_0144_keeps_audit_role_on_audit_schema_and_out_of_rls_helpers():
    source = (
        ROOT / "alembic" / "versions" / "0144_revoke_audit_role_rls_helpers.py"
    ).read_text(encoding="utf-8")

    assert 'down_revision = "0143_repair_agm001_migration_history"' in source
    assert "GRANT USAGE ON SCHEMA audit TO nlc_ci_audit_role" in source
    assert "REVOKE EXECUTE ON FUNCTION public.nlc_current_user_id()" in source
    assert "REVOKE EXECUTE ON FUNCTION public.nlc_can_access_company(uuid)" in source
    assert "REVOKE EXECUTE ON FUNCTION public.nlc_can_edit_company(uuid)" in source
