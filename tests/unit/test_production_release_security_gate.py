from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
GATE_COMMAND = "python scripts/check_security_closure.py"


def _workflow_steps(path: str, job_name: str) -> list[dict]:
    workflow = yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))
    return workflow["jobs"][job_name]["steps"]


def _gate_index(steps: list[dict]) -> int:
    matches = [
        index
        for index, step in enumerate(steps)
        if step.get("run", "").strip() == GATE_COMMAND
    ]
    assert len(matches) == 1, f"expected exactly one security gate, found {len(matches)}"
    return matches[0]


def test_controlled_production_release_checks_security_closure_before_operations():
    steps = _workflow_steps(".github/workflows/production-release.yml", "release")
    gate_index = _gate_index(steps)

    assert any(
        step.get("uses", "").startswith("actions/checkout")
        for step in steps[:gate_index]
    )
    names = [step.get("name", "") for step in steps]
    for production_step in (
        "Verify production branch, preserved backup and Render target",
        "Obtain direct migration, runtime, audit and backup connection URIs",
        "Apply and verify production migrations 0112 through 0129",
        "Rehearse fresh install and 0144-to-0148 upgrade; then migrate production",
        "Deploy exact main SHA and verify Render deployment",
    ):
        assert gate_index < names.index(production_step), production_step

    migration_step = next(
        step for step in steps
        if step.get("name") == "Rehearse fresh install and 0144-to-0148 upgrade; then migrate production"
    )
    assert "NLC_ATOMIC_MIGRATION_CHAIN=1 alembic upgrade head" in migration_step.get("run", "")

    gate = steps[gate_index]
    assert not gate.get("continue-on-error")
    assert "if" not in gate
    assert any(
        step.get("name") == "Install pinned pip-audit release-gate tool"
        and index < gate_index
        for index, step in enumerate(steps)
    )
    assert any(
        step.get("uses") == "actions/upload-artifact@v4"
        and step.get("with", {}).get("path") == "artifacts/security/pip-audit-current.json"
        and index > gate_index
        for index, step in enumerate(steps)
    )


def test_ci_triggered_render_deploy_checks_security_closure_before_migrations():
    steps = _workflow_steps(".github/workflows/deploy-vercel-backend.yml", "deploy-render")
    gate_index = _gate_index(steps)
    names = [step.get("name", "") for step in steps]

    assert gate_index < names.index("Apply production migrations before Render deploy")
    gate = steps[gate_index]
    assert gate.get("if") == "steps.freshness.outputs.current == 'true'"
    assert not gate.get("continue-on-error")
    assert any(
        step.get("name") == "Install pinned pip-audit release-gate tool"
        and index < gate_index
        and step.get("if") == "steps.freshness.outputs.current == 'true'"
        for index, step in enumerate(steps)
    )
    assert any(
        step.get("uses") == "actions/upload-artifact@v4"
        and step.get("with", {}).get("path") == "artifacts/security/pip-audit-current.json"
        and index > gate_index
        for index, step in enumerate(steps)
    )


def test_manual_release_confirmation_and_artifact_are_enforced():
    steps = _workflow_steps(".github/workflows/production-release.yml", "release")
    confirmation = next(
        step for step in steps
        if step.get("name") == "Require explicit release confirmation and credentials"
    )
    run = confirmation.get("run", "")
    assert 'CONFIRM_PRODUCTION_RELEASE" != "APPLY_0148_AND_DEPLOY"' in run
    assert "exit 1" in run

    uploads = [
        step for step in steps
        if step.get("uses") == "actions/upload-artifact@v4"
        and step.get("with", {}).get("name") == "nlc-production-release-0148-evidence"
    ]
    assert len(uploads) == 1
    assert uploads[0]["with"]["path"] == "artifacts/*.json"
def test_main_security_closure_workflow_retains_audit_report_after_gate():
    steps = _workflow_steps(
        ".github/workflows/security-closure-release-reminder.yml", "full-closure"
    )
    gate_index = _gate_index(steps)

    retained = [
        (index, step)
        for index, step in enumerate(steps)
        if step.get("uses") == "actions/upload-artifact@v4"
        and step.get("with", {}).get("path") == "artifacts/security/pip-audit-current.json"
    ]
    assert len(retained) == 1
    index, step = retained[0]
    assert index > gate_index
    assert step.get("if") == "always()"
    assert step.get("with", {}).get("if-no-files-found") == "warn"


def test_security_closure_audits_dependency_changes_on_pull_requests():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/security-closure-release-reminder.yml").read_text(
            encoding="utf-8"
        )
    )
    triggers = workflow.get("on", workflow.get(True, {}))
    assert "main" in triggers["push"]["branches"]
    assert "pull_request" in triggers
    paths = set(triggers["pull_request"]["paths"])
    assert {
        "requirements.txt",
        "requirements-runtime.txt",
        "scripts/check_security_closure.py",
        "docs/SECURITY_RISK_ACCEPTANCE.md",
        ".github/workflows/security-closure-release-reminder.yml",
    } <= paths


def test_automatic_render_migration_and_deploy_remain_disabled_until_release_gates_pass():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/deploy-vercel-backend.yml").read_text(
            encoding="utf-8"
        )
    )
    assert workflow["jobs"]["deploy-render"]["if"] is False
    assert workflow["jobs"]["deploy-render"]["environment"] == "production"
