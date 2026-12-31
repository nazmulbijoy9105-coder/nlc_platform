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
        assert "0153_merge_traceability_and_rjsc_filing_heads" in source
    assert "env -u NLC_ATOMIC_MIGRATION_CHAIN alembic upgrade head" in workflow
    assert 'os.environ["NLC_ATOMIC_MIGRATION_CHAIN"] = "0"' in upgrade
    assert 'os.environ["NLC_ATOMIC_MIGRATION_CHAIN"] = "0"' in fresh
    assert "repeated_upgrade_heads" in upgrade
    assert "repeated_upgrade_heads" in fresh


def test_migration_graph_has_one_head_and_merges_both_0150_branches():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config(str(ROOT / "alembic.ini"))
    script = ScriptDirectory.from_config(config)

    assert script.get_heads() == ["0153_merge_traceability_and_rjsc_filing_heads"]

    merge = script.get_revision("0150_merge_rescue_and_rjsc_filing_heads")
    assert set(merge.down_revision) == {
        "0150_rescue_evaluation_lineage",
        "0150_rjsc_filing_verification_provenance",
    }
    assert (
        script.get_revision("0151_sync_register_and_director_rule_metadata").down_revision
        == "0150_merge_rescue_and_rjsc_filing_heads"
    )
    head_merge = script.get_revision("0153_merge_traceability_and_rjsc_filing_heads")
    assert set(head_merge.down_revision) == {
        "0151_legal_traceability_hardening",
        "0152_immutable_rjsc_filing_verification",
    }
