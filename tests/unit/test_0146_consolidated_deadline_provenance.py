"""Contract tests for the consolidated 0146 migration."""
from pathlib import Path
import ast


ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "alembic" / "versions"


def test_consolidated_deadline_migration_is_single_successor_to_0145():
    path = MIGRATIONS / "0146_consolidated_deadline_provenance.py"
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assignments = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in {"revision", "down_revision"}
    }
    assert assignments == {
        "revision": "0146_consolidated_deadline_provenance",
        "down_revision": "0145_lock_runtime_legal_proposition_revisions",
    }
    assert sum(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "upgrade"
        for node in tree.body
    ) == 1
    assert sum(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "downgrade"
        for node in tree.body
    ) == 1


def test_consolidated_migration_chain_has_one_successor_per_revision():
    private = (MIGRATIONS / "0147_private_limited_company_boundary.py").read_text(
        encoding="utf-8"
    )
    director = (MIGRATIONS / "0148_director_event_date_provenance.py").read_text(
        encoding="utf-8"
    )
    assert 'revision = "0147_private_limited_company_boundary"' in private
    assert 'down_revision = "0146_consolidated_deadline_provenance"' in private
    assert 'revision = "0148_director_event_date_provenance"' in director
    assert 'down_revision = "0147_private_limited_company_boundary"' in director

    names = {path.name for path in MIGRATIONS.glob("*.py")}
    assert "0148_auditor_appointment_info_received_date.py" not in names
    assert "0149_director_event_date_provenance.py" not in names
    assert "0151_first_annual_list_provenance.py" not in names
    assert "0152_private_limited_company_boundary.py" not in names


def test_0146_preserves_deadline_first_annual_list_and_director_provenance():
    source = (MIGRATIONS / "0146_consolidated_deadline_provenance.py").read_text(
        encoding="utf-8"
    )
    required = (
        "legal_deadline_definitions",
        "rule_registry_hash",
        "deadline_table_hash",
        "auditor_appointment_info_received_date",
        "first_annual_list_status_verified",
        "ck_companies_first_annual_list_status_provenance",
        "appointment_date_verified",
        "appointment_date_evidence_ref",
        "appointment_date_verified_at",
        "appointment_date_verified_by",
        "departure_date_verified",
        "departure_date_evidence_ref",
        "departure_date_verified_at",
        "departure_date_verified_by",
        "ck_directors_appointment_date_provenance",
        "ck_directors_departure_date_provenance",
    )
    assert all(token in source for token in required)
    assert "raise RuntimeError(" in source
    assert "forward-only" in source


def test_0148_does_not_duplicate_director_event_date_schema():
    source = (MIGRATIONS / "0148_director_event_date_provenance.py").read_text(
        encoding="utf-8"
    )
    assert "appointment_date_verified" not in source.split("def upgrade", 1)[1]
    assert "departure_date_verified" not in source.split("def upgrade", 1)[1]
    assert "op.add_column" not in source
    assert "op.create_check_constraint" not in source
    assert "forward-only" in source
