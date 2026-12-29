from pathlib import Path

import yaml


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


def test_current_upgrade_rehearsal_targets_the_single_0149_head():
    script = (
        ROOT / "scripts" / "rehearse_neon_staging_upgrade.py"
    ).read_text(encoding="utf-8")

    assert 'PROJECT_ID = "winter-river-11333171"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'EXPECTED_HEAD = "0149_sync_canonical_rule_definitions"' in script


def test_archived_production_rehearsal_upload_matches_its_report_path():
    workflow_path = (
        ROOT / ".github" / "workflows" / "production-0112-to-0122-rehearsal.yml"
    )
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    script = (
        ROOT / "scripts" / "rehearse_production_0112_to_0128.py"
    ).read_text(encoding="utf-8")
    report_line = next(
        line.strip() for line in script.splitlines()
        if line.strip().startswith("REPORT = Path(")
    )
    report_path = report_line.split('Path("', 1)[1].split('"', 1)[0]

    job = workflow["jobs"]["rehearse"]
    assert job.get("if") is False  # pinned Neon project is retired
    uploads = [
        step for step in job["steps"]
        if step.get("name") == "Upload isolated migration rehearsal report"
    ]
    assert len(uploads) == 1
    upload = uploads[0]
    assert upload["with"]["path"] == report_path
    assert report_path in upload.get("if", "")
    assert f"hashFiles('{report_path}')" in upload["if"]


def test_disposable_branch_cleanup_uses_bounded_retry_helper_for_delete():
    source = (
        ROOT / ".github" / "workflows" / "production-0112-to-0122-rehearsal.yml"
    ).read_text(encoding="utf-8")
    assert 'neon_request DELETE "${API}/branches/${BRANCH_ID}"' in source
    assert '--request "${method}"' in source
    assert "cleanup failed after bounded 423 retries" in source
    assert "300-second retry deadline" in source
    assert "while (( SECONDS < deadline && attempt < 8 ))" in source
