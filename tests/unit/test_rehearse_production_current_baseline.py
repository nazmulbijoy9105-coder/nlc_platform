"""Contract tests for a disposable rehearsal cloned from live production 0127."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "rehearse_production_0127_to_0133.py"
WORKFLOW = ROOT / ".github" / "workflows" / "production-0127-to-0133-rehearsal.yml"
SPEC = importlib.util.spec_from_file_location("rehearsal_0127_to_0133", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
rehearsal = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rehearsal)


def test_live_production_rehearsal_has_exact_0127_to_0133_baseline():
    assert SCRIPT.is_file()
    ast.parse(SCRIPT.read_text(encoding="utf-8"), filename=str(SCRIPT))
    assert callable(rehearsal.main)
    assert rehearsal.START_REVISION == "0127_one_active_rescue_plan_per_company"
    assert rehearsal.HEAD_REVISION == "0133_agm_multi_extraordinary"
    assert rehearsal.PARENT_BRANCH_ID == "br-purple-fog-aodj8s04"
    assert rehearsal.REPORT.as_posix() == "artifacts/neon-production-0127-to-0133.json"


def test_live_production_baseline_reuses_0125_history_without_replaying_old_migrations():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "resume_from_0127 = True" in source
    assert "resume_after_agm_migration = True" in source
    assert "legal_rule_versions.previous_definition" in source
    assert "0125 history does not contain the exact AGM-001 legacy before-image" in source
    assert "if revisions != [START_REVISION]:" in source
    assert "Fresh disposable rehearsal must start at exactly" in source


def test_workflow_clones_default_production_but_migrates_only_the_disposable_child():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "NEON_PARENT_BRANCH_ID: br-purple-fog-aodj8s04" in workflow
    assert 'parent_name}" == "production"' in workflow
    assert 'parent_default}" == "true"' in workflow
    assert 'BRANCH_NAME="nlc-0133-live-production-rehearsal-' in workflow
    assert 'parent_id:$parent' in workflow
    assert 'branch_id=${BRANCH_ID}' in workflow
    assert 'NLC_TARGET_BRANCH_ID="${BRANCH_ID}"' in workflow
    assert "scripts/rehearse_production_0127_to_0133.py" in workflow
    assert "artifacts/neon-production-0127-to-0133.json" in workflow
    assert 'BRANCH_NAME="nlc-0133-live-production-rehearsal-' in workflow
    assert "delete failed after bounded 423 retries" in workflow or "cleanup failed after bounded 423 retries" in workflow
