from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic" / "versions" / "0130_inc001_quarantine_parity_view.py"
REHEARSAL = ROOT / "scripts" / "rehearse_production_0112_to_0128.py"
LOADER = ROOT / "scripts" / "load_canonical_revision_candidates.py"
WORKFLOW = ROOT / ".github" / "workflows" / "production-0112-to-0122-rehearsal.yml"


def test_inc001_quarantine_parity_matches_active_zero_impact_policy():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision = "0130_inc001_quarantine_parity_view"' in source
    assert 'down_revision = "0129_canonical_rule_revision_candidate_ledger"' in source
    assert "lr.is_active IS TRUE" in source
    assert "lr.default_severity::text = 'NOT_EVALUATED'" in source
    assert "lr.score_impact = 0" in source
    assert "NOT lr.is_black_override" in source
    assert "lr.verification_status::text = 'PENDING'" in source
    assert "Legacy INC-001 identity quarantined" in source
    assert "i.identity_status::text = 'QUARANTINED'" in source
    assert "i.creation_basis = 'NLC_ENGINE_RULE_ID_CANDIDATE:INC-001'" in source
    assert "NOT EXISTS" in source
    assert "REVOKE ALL ON audit.production_release_parity FROM PUBLIC" in source
    assert "GRANT SELECT ON audit.production_release_parity TO nlc_ci_audit_role" in source


def test_rehearsal_requires_both_inc_collision_quarantine_invariants():
    source = REHEARSAL.read_text(encoding="utf-8")
    assert 'HEAD_REVISION = "0131_finding_binding_invalid_evaluator_status"' in source
    assert '"inc001_quarantined", "inc002_quarantined"' in source
    assert 'REPORT = Path("artifacts/neon-production-0112-to-0131.json")' in source


def test_candidate_loader_pins_to_corrected_audit_head():
    source = LOADER.read_text(encoding="utf-8")
    assert 'EXPECTED_REVISION = "0131_finding_binding_invalid_evaluator_status"' in source


def test_rehearsal_checks_out_and_hashes_exact_pr_head():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "ref: ${{ github.event.pull_request.head.sha || github.sha }}" in source
    assert "NLC_EXPECTED_SOURCE_SHA: ${{ github.event.pull_request.head.sha || github.sha }}" in source
