from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic/versions/0139_runtime_legal_proposition_loader.py"


def test_runtime_loader_returns_latest_revision_and_checks_reviewer_registry():
    source = MIGRATION.read_text(encoding="utf-8")
    assert "DISTINCT ON (v.rule_id)" in source
    assert "ORDER BY v.rule_id, v.revision DESC" in source
    assert "legal_reviewer_qualification_registry" in source
    assert "q.verification_status = 'VERIFIED'" in source
    assert "q.verified_by::text" in source
    assert "THEN to_jsonb(q) - 'reviewer_ok' - 'source_ok'" in source
    assert "'validation_state'," in source
    assert "THEN 'REVIEW_REQUIRED'" in source


def test_runtime_loader_requires_retained_hash_matched_source_artifacts():
    source = MIGRATION.read_text(encoding="utf-8")
    assert "legal_sources" in source
    assert "ls.artifact_sha256" in source
    assert "version.value->>'source_record_id'" in source
    assert "temporal_source.artifact_sha256" in source
    assert "temporal_source.official_url" in source
    assert "temporal_source.artifact_uri" in source
    assert "temporal_source.issuing_authority" in source
    assert "ls.artifact_uri" in source
    assert "ls.issuing_authority" in source


def test_runtime_loader_is_restricted_to_the_application_role():
    source = MIGRATION.read_text(encoding="utf-8")
    assert "SECURITY DEFINER" in source
    assert "SET row_security = off" in source
    assert "REVOKE ALL ON FUNCTION" in source
    assert "TO nlc_app_role" in source
