from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic/versions/0138_harden_proposition_validation_and_rls.py"


def test_validated_proposition_constraints_reject_null_proof_and_unmapped_event_dates():
    source = MIGRATION.read_text(encoding="utf-8")
    assert "COALESCE(authority->>'official_uri' ~" in source
    assert "COALESCE(authority->>'source_sha256' ~" in source
    assert "COALESCE(adjudication->>'reviewer_qualification_verified' = 'true', FALSE)" in source
    assert "nlc_jsonb_array_has_status(conditions, 'ADJUDICATED')" in source
    assert "nlc_jsonb_array_has_status(exceptions, 'ADJUDICATED')" in source
    assert "nlc_jsonb_temporal_versions_complete(temporal_versions)" in source
    assert "nlc_jsonb_evidence_uncontradicted(evidence_links, contradictory_evidence)" in source
    assert "adjudication->>'amendment_chain_status' = 'COMPLETE'" in source
    assert "required_fact_keys ? (event_date_mapping->>'selected_fact_key')" in source
    assert "COALESCE(adjudication->>'status' = 'APPROVED', FALSE)" in source
    assert "COALESCE(created_by IS NOT NULL, FALSE)" in source


def test_candidate_proposition_read_policy_is_creator_scoped_until_validated():
    source = MIGRATION.read_text(encoding="utf-8")
    upgrade = source.split("def downgrade()", 1)[0]
    assert "created_by = public.nlc_current_user_id()" in upgrade
    assert "OR validation_state = 'VALIDATED'" in upgrade
    assert "public.nlc_current_user_is_staff()" not in upgrade
    assert "public.nlc_current_user_is_staff()" in source.split("def downgrade()", 1)[1]
