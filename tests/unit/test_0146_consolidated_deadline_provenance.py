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


def test_competing_0147_to_0149_migration_chain_is_not_present():
    names = {path.name for path in MIGRATIONS.glob("*.py")}
    assert not any(
        name.startswith(("0147_", "0148_", "0149_"))
        for name in names
    )


def test_0146_preserves_deadline_and_event_provenance_contracts():
    source = (MIGRATIONS / "0146_consolidated_deadline_provenance.py").read_text(
        encoding="utf-8"
    )
    required = (
        "legal_deadline_definitions",
        "rule_registry_hash",
        "deadline_table_hash",
        "auditor_appointment_info_received_date",
        "appointment_date_verified",
        "departure_date_verified",
        "first_annual_list_status_verified",
        "ck_companies_first_annual_list_status_provenance",
    )
    assert all(token in source for token in required)
    assert "raise RuntimeError(" in source
    assert "forward-only" in source
