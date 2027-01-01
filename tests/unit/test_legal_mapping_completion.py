from canonical_architecture.legal_mapping_completion import legal_mapping_completion_report, rule_mapping_completion


def test_completion_ledger_covers_exactly_the_pinned_85_rules():
    report = legal_mapping_completion_report()
    assert report["canonical_rule_count"] == 85
    assert report["coverage"]["rules"] == 85
    assert len(report["rules"]) == 85
    assert report["coverage"]["mapping_complete_rules"] == 0
    assert report["coverage"]["mapping_incomplete_rules"] == 85


def test_candidate_source_and_candidate_evidence_do_not_count_as_approval():
    row = rule_mapping_completion("AGM-001")
    assert row["candidate_provisions"]
    assert row["source_status"] == "UNVERIFIED_CANDIDATE"
    assert row["operative_interval_status"] != "RESOLVED"
    assert "PRIMARY_SOURCE_NOT_AUTHENTICATED" in row["closure_blockers"]
    assert "RULE_SPECIFIC_OPERATIVE_INTERVAL_UNRESOLVED" in row["closure_blockers"]
    assert "EVIDENCE_ROLE_MAPPINGS_NOT_APPROVED" in row["closure_blockers"]
    assert row["mapping_complete"] is False


def test_rule_mapping_ledger_keeps_uploads_optional_and_release_closed():
    report = legal_mapping_completion_report()
    assert report["coverage"]["file_upload_required_rules"] == 0
    assert report["coverage"]["scoring_release_eligible_rules"] == 0
    for metric in (
        "rules_with_source_capture_hash",
        "rules_with_matching_source_capture_hash",
        "rules_with_issuing_authority",
        "rules_with_source_revision_history",
        "rules_with_complete_fact_input_contracts",
        "rules_with_all_fact_inputs_evidence_linked",
    ):
        assert metric in report["coverage"]
    assert report["policy"]["legal_score_release_enabled"] is False
    assert report["policy"]["missing_mandatory_information_state"] == "NOT_EVALUATED"


def test_unknown_rule_has_no_implicit_mapping():
    import pytest
    with pytest.raises(KeyError):
        rule_mapping_completion("UNKNOWN-999")


def test_ledger_exposes_only_auditable_approved_fact_bindings():
    report = legal_mapping_completion_report()
    for row in report["rules"]:
        assert "approved_fact_keys" in row
        assert "malformed_approved_evidence_roles" in row
        assert row["approved_fact_keys"] == []
        assert row["malformed_approved_evidence_roles"] == []



def test_source_capture_and_fact_contract_gates_are_exposed_for_all_rules():
    report = legal_mapping_completion_report()
    assert report["canonical_rule_count"] == 85
    for row in report["rules"]:
        assert "source_capture_sha256_present" in row
        assert "source_capture_hash_matches_text" in row
        assert "source_capture_status" in row
        assert "issuing_authority_present" in row
        assert "source_revision_count" in row
        assert "fact_input_contracts_complete" in row
        assert "malformed_fact_contract_keys" in row
        assert "malformed_evidence_contracts" in row
        assert row["scoring_release_eligible"] is False
    assert report["coverage"]["scoring_release_eligible_rules"] == 0


def test_amendment_chain_fingerprint_and_exception_contract_are_exposed_per_rule():
    report = legal_mapping_completion_report()
    assert len(report["rules"]) == 85
    for row in report["rules"]:
        assert len(row["source_revision_sha256"]) == 64
        assert row["exception_conditions_explicit"] is bool(row["exception_conditions"])
        assert row["scoring_release_eligible"] is False
    assert report["coverage"]["scoring_release_eligible_rules"] == 0
