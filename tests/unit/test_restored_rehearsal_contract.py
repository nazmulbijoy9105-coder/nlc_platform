from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_retired_neon_snapshot_workflow_is_inert_and_contains_no_legacy_target():
    workflow = (
        ROOT / ".github" / "workflows" / "neon-restored-snapshot-rehearsal.yml"
    ).read_text(encoding="utf-8")

    assert "if: false" in workflow
    assert "rapid-bonus-26545234" not in workflow
    assert "br-little-cake-aovrrz0y" not in workflow
    assert "NLC_RESTORED_REHEARSAL_DATABASE_URL" not in workflow


def test_backup_restore_drill_uses_current_winter_river_upgrade_rehearsal():
    workflow = (
        ROOT / ".github" / "workflows" / "backup-restore-drill.yml"
    ).read_text(encoding="utf-8")

    assert "scripts/rehearse_neon_staging_upgrade.py" in workflow
    assert "scripts/rehearse_restored_neon_branch.py" not in workflow
    assert "NLC_RESTORED_REHEARSAL_DATABASE_URL" not in workflow


def test_current_upgrade_rehearsal_targets_single_0150_head():
def test_current_upgrade_rehearsal_targets_single_0149_head():
    script = (
        ROOT / "scripts" / "rehearse_neon_staging_upgrade.py"
    ).read_text(encoding="utf-8")

    assert 'PROJECT_ID = "winter-river-11333171"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'EXPECTED_HEAD = "0150_reconcile_sh002_readiness_contract"' in script
    assert 'EXPECTED_HEAD = "0149_sync_canonical_rule_definitions"' in script
