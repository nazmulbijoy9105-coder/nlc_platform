"""Regression tests for Alembic transaction ownership around SET ROLE."""
from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ENV_PY = ROOT / "alembic" / "env.py"


def test_set_role_implicit_transaction_is_committed_before_alembic_configure():
    source = ENV_PY.read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "do_run_migrations"
    )

    calls = [
        (
            node.lineno,
            ast.unparse(node.func),
            [ast.unparse(arg) for arg in node.args],
        )
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
    ]
    set_role_line = next(
        line for line, func, args in calls
        if func.endswith("execute")
        and args
        and "SET ROLE nlc_migration_owner" in args[0]
    )
    commit_lines = [
        line for line, func, _args in calls if func.endswith("commit")
    ]
    configure_line = next(
        line for line, func, _args in calls if func.endswith("configure")
    )
    assert commit_lines, "SET ROLE must not leave SQLAlchemy's implicit transaction open"
    assert set_role_line < min(commit_lines) < configure_line


def test_atomic_release_chain_is_explicitly_bounded_by_workflow_and_rehearsals():
    workflow = (ROOT / ".github/workflows/production-release.yml").read_text()
    upgrade = (ROOT / "scripts/rehearse_neon_staging_upgrade.py").read_text()
    fresh = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text()

    for source in (workflow, upgrade, fresh):
        assert "0148_director_event_date_provenance" in source
        assert "0152_immutable_rjsc_filing_verification" in source
    assert "env -u NLC_ATOMIC_MIGRATION_CHAIN alembic upgrade head" in workflow
    assert 'os.environ["NLC_ATOMIC_MIGRATION_CHAIN"] = "0"' in upgrade
    assert 'os.environ["NLC_ATOMIC_MIGRATION_CHAIN"] = "0"' in fresh
    assert "repeated_upgrade_heads" in upgrade
    assert "repeated_upgrade_heads" in fresh
