import ast
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic" / "versions" / "0130_inc001_quarantine_parity_view.py"
LOADER = ROOT / "scripts" / "load_canonical_revision_candidates.py"
WORKFLOW = ROOT / ".github" / "workflows" / "production-0112-to-0122-rehearsal.yml"


def test_inc001_quarantine_parity_matches_active_zero_impact_policy():
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    view_sql = next(
        ast.literal_eval(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "VIEW_SQL" for target in node.targets)
    )
    assert "CREATE OR REPLACE VIEW audit.production_release_parity AS" in view_sql
    migration_source = MIGRATION.read_text(encoding="utf-8")
    assert "op.execute(VIEW_SQL)" in migration_source
    assert "SET LOCAL search_path TO pg_catalog, public, audit" in migration_source
    assert "FROM public.legal_rules" in view_sql
    assert "FROM public.alembic_version" in view_sql
    inc001 = re.search(r"\(EXISTS\s*\(.*?AS inc001_quarantined", view_sql, re.S)
    assert inc001 is not None
    inc001_clause = inc001.group(0)
    assert "lr.is_active IS TRUE" in inc001_clause
    assert "lr.default_severity::text = 'NOT_EVALUATED'" in inc001_clause
    assert "lr.score_impact = 0" in inc001_clause
    assert "NOT lr.is_black_override" in inc001_clause
    assert "lr.verification_status::text = 'PENDING'" in inc001_clause
    assert "Legacy INC-001 identity quarantined" in inc001_clause
    assert "i.identity_status::text = 'QUARANTINED'" in inc001_clause
    assert "i.creation_basis = 'NLC_ENGINE_RULE_ID_CANDIDATE:INC-001'" in inc001_clause
    assert "NOT EXISTS" in inc001_clause
    assert re.search(r"\bOR\b", inc001_clause, re.I) is None

    inc002 = re.search(r"\(EXISTS\s*\(.*?AS inc002_quarantined", view_sql, re.S)
    assert inc002 is not None
    inc002_clause = inc002.group(0)
    assert "'INC-002'::text" in inc002_clause
    assert "NOT legal_rules.is_active" in inc002_clause
    assert "legal_rules.score_impact = 0" in inc002_clause
    assert "legal_rules.verification_status::text = 'PENDING'::text" in inc002_clause
    assert re.search(r"\bOR\b", inc002_clause, re.I) is None

    source = MIGRATION.read_text(encoding="utf-8")
    assert "REVOKE ALL ON audit.production_release_parity FROM PUBLIC" in source
    assert "GRANT SELECT ON audit.production_release_parity TO nlc_ci_audit_role" in source


def test_rehearsal_requires_both_inc_collision_quarantine_invariants():
    source = REHEARSAL.read_text(encoding="utf-8")
    assert 'HEAD_REVISION = "0133_agm_multi_extraordinary"' in source
    assert '"inc001_quarantined", "inc002_quarantined"' in source
    assert 'REPORT = Path("artifacts/neon-production-0112-to-0133.json")' in source


def test_candidate_loader_pins_to_corrected_audit_head():
    source = LOADER.read_text(encoding="utf-8")
    assert 'EXPECTED_REVISION = "0133_agm_multi_extraordinary"' in source
def test_candidate_loader_pins_to_current_isolated_neon_project_and_head():
    source = LOADER.read_text(encoding="utf-8")
    assert 'PROJECT_ID = "winter-river-11333171"' in source
    assert 'PRODUCTION_BRANCH_ID = "br-shy-dew-biwey3yz"' in source
    assert 'REHEARSAL_PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in source
    assert 'EXPECTED_REVISION = "0148_director_event_date_provenance"' in source
    assert 'NLC_CANDIDATE_TARGET' in source
    assert 'MIGRATION_DATABASE_URL' in source


def test_retired_production_rehearsal_workflow_cannot_run():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "if: false" in source
