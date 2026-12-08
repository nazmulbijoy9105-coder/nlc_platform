from __future__ import annotations

import ast
import json
import runpy
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "audit_rule_source_reconciliation.py"


def test_ast_rule_source_reconciliation_is_complete_and_fail_closed(tmp_path: Path) -> None:
    output = tmp_path / "rule_source_reconciliation.json"
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output", str(output)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(output.read_text(encoding="utf-8"))

    current_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()
    assert report["baseline_commit"] == current_commit
    assert report["schema_version"] == "1.5.0"
    assert report["report_type"] == "AST_SOURCE_DEFINITION_RECONCILIATION_NOT_LEGAL_APPROVAL"
    expected_source_paths = {
        "scripts/seed_rules.py",
        "canonical_architecture/statutory_rules.py",
        "app/rule_engine/engine.py",
        "canonical_architecture/evidence_model.py",
        "canonical_architecture/applicability_model.py",
        "canonical_architecture/legal_reconciliation.py",
        "canonical_architecture/statutory_rescue.py",
        "tools/audit_rule_source_reconciliation.py",
        "tools/build_rule_fact_evidence_contracts.py",
        "app/rule_engine/canonical_identity.py",
        "alembic/versions/0116_canonical_rule_identity_registry.py",
        "alembic/versions/0123_seed_quarantined_rule_identity_candidates.py",
        "docs/legal/legal_approval_register.yaml",
        "docs/product/product_rule_approval_register.yaml",
    }
    assert {source["path"] for source in report["source_artifacts"]} == expected_source_paths
    source_blobs = {source["path"]: source["blob_sha"] for source in report["source_artifacts"]}
    for source in report["source_artifacts"]:
        committed_blob = subprocess.run(
            ["git", "rev-parse", "HEAD:" + source["path"]],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
        assert source["blob_sha"] == committed_blob

    assert report["rule_count"] == 85
    assert len(report["rules"]) == 85
    assert report["runtime_evaluator_missing_rule_ids"] == []
    assert report["unregistered_runtime_rule_ids"] == []
    assert report["unresolved_runtime_constructor_sites"] == []
    coverage = report["coverage_summary"]
    assert coverage["canonical_seed_ids"] == 85
    assert coverage["effective_statutory_registry_ids"] == 85
    assert coverage["typed_statutory_definitions"] + coverage["legacy_converted_statutory_definitions"] == 85
    assert coverage["typed_applicability_mappings"] + len(report["applicability_missing_rule_ids"]) == 85
    assert coverage["typed_evidence_mappings"] + len(report["evidence_missing_rule_ids"]) == 85
    assert coverage["rules_with_runtime_evaluator_sites"] == 85
    assert report["statutory_missing_rule_ids"] == []
    approvals = report["approval_registry_summary"]
    assert approvals["product_approved_rule_ids"] == 85
    assert approvals["product_approved_matches_scoring"] is True
    assert approvals["product_approval_list_missing_rule_ids"] == []
    assert approvals["product_approval_list_extra_rule_ids"] == []
    assert approvals["product_status_approved_rule_ids"] == 85
    assert approvals["product_active_rule_ids"] == 85
    assert approvals["product_score_eligible_rule_ids"] == 85
    assert approvals["legal_disposition_approved_rule_ids"] == 0
    assert approvals["legal_disposition_matches_verified"] is True
    assert approvals["legal_review_required_rule_ids"] == 85
    assert approvals["legal_review_verified_rule_ids"] == 0
    evaluator = report["evaluator_registry_summary"]
    assert evaluator["product_scoring_rule_ids"] == 85
    assert evaluator["product_scoring_ids_match_canonical"] is True
    assert evaluator["verified_rule_ids"] == []
    assert evaluator["verified_rule_ids_count"] == 0
    assert evaluator["score_deduction_rule_ids"] == 85
    assert evaluator["score_deduction_ids_match_product_scoring"] is True
    assert evaluator["authorized_black_override_rule_ids"] == ["INC-003"]
    identity = report["identity_registry_summary"]
    assert identity["source_scope"] == "MIGRATION_STATIC_EXPECTATIONS_NOT_LIVE_DATABASE_EVIDENCE"
    assert identity["technical_identity_ids_seeded_by_0116"] == 85
    assert identity["engine_alias_ids_seeded_by_0116"] == 85
    assert identity["quarantined_candidate_ids_seeded_by_0123"] == 85
    assert identity["legacy_alias_candidates_in_0123"] == 84
    assert identity["legacy_alias_exclusions_in_0123"] == ["INC-001", "INC-002"]
    assert identity["expected_identity_rows_after_0116_and_0123"] == 170
    assert identity["expected_alias_rows_after_0116_and_0123"] == 169
    assert identity["engine_alias_exclusions_in_0116"] == []
    assert identity["effective_revision_rows_seeded"] == 0
    assert identity["resolved_aliases_seeded"] == 0
    assert identity["live_database_verified"] is False

    ids = [rule["historical_rule_id"] for rule in report["rules"]]
    assert ids == sorted(set(ids))
    for rule in report["rules"]:
        assert rule["identity_resolution"] in {
            "UNRESOLVED_ALIASES_AND_NO_EFFECTIVE_REVISION",
            "AMBIGUOUS_KNOWN_PRODUCTION_SEED_COLLISION",
        }
        assert rule["seed_rule_name"]
        approval_row = rule["approval_registry"]
        assert approval_row["product_approved"] is True
        assert approval_row["product_status_approved"] is True
        assert approval_row["product_active"] is True
        assert approval_row["product_score_eligible"] is True
        assert approval_row["legal_disposition_approved"] is False
        assert approval_row["legal_review_status"] == "REVIEW_REQUIRED"
        assert approval_row["legal_review_verified"] is False
        assert rule["product_decision_status"] == "PRODUCT_APPROVED"
        assert rule["legal_review_status"] == "REVIEW_REQUIRED"
        evaluator_row = rule["evaluator_registry"]
        assert evaluator_row["product_scoring_member"] is True
        assert evaluator_row["verified_counsel_member"] is False
        assert evaluator_row["score_deduction_member"] is True
        assert evaluator_row["authorized_black_override_member"] is (rule["historical_rule_id"] == "INC-003")
        identity_row = rule["identity_registry"]
        assert identity_row["technical_identity_seeded_in_0116"] is True
        assert identity_row["technical_identity_status_in_0116"] == "ACTIVE"
        assert identity_row["engine_alias_seeded_in_0116"] is True
        assert identity_row["engine_alias_resolution_status_in_0116"] == "UNRESOLVED"
        assert identity_row["quarantined_candidate_seeded_in_0123"] is True
        assert identity_row["candidate_identity_status_in_0123"] == "QUARANTINED"
        assert identity_row["effective_revision_seeded"] is False
        if rule["historical_rule_id"] == "INC-001":
            assert identity_row["legacy_alias_candidate_in_0123"] is False
            assert identity_row["legacy_alias_excluded_by_collision_guard"] is True
            assert rule["identity_resolution"] == "AMBIGUOUS_KNOWN_PRODUCTION_SEED_COLLISION"
        else:
            assert identity_row["legacy_alias_candidate_in_0123"] is True
            assert identity_row["legacy_alias_resolution_status_in_0123"] == "UNRESOLVED"
            assert rule["identity_resolution"] == "UNRESOLVED_ALIASES_AND_NO_EFFECTIVE_REVISION"
        assert rule["historical_origin"] == "NOT_ESTABLISHED"
        assert rule["legal_review_status"] == "REVIEW_REQUIRED"
        assert rule["runtime_evaluator_status"] == "CONSTRUCTOR_SITE_FOUND"
        assert rule["runtime_evaluator_sites"]
        assert rule["statutory_definition_kind"] in {
            "TYPED_STATUTORY_RULE",
            "LEGACY_RULE_CONVERTED_TO_TYPED",
        }
        if rule["statutory_definition_kind"] == "TYPED_STATUTORY_RULE":
            assert any(
                candidate["artifact"] == "statutory_legacy_fallback"
                for candidate in rule["source_candidates"]
            )
        else:
            assert "statutory_legacy_fallback" not in rule["missing_artifacts"]
        assert all(
            site["function_path"] and site["line"] > 0
            and isinstance(site["branch_conditions"], list)
            for site in rule["runtime_evaluator_sites"]
        )
        assert rule["evidence_contract"]["status"] in {"MAPPED", "MISSING"}
        assert rule["applicability_contract"]["status"] in {"MAPPED", "MISSING"}
        assert all(
            candidate["blob_sha"] == source_blobs[candidate["path"]]
            for candidate in rule["source_candidates"]
        )
        assert isinstance(rule["seed_fact_inputs"], list)
        assert isinstance(rule["fact_evidence_gaps"], list)
        assert all(
            len(candidate["definition_sha256"]) == 64
            and len(candidate["blob_sha"]) == 40
            for candidate in rule["source_candidates"]
        )

    inc001 = next(rule for rule in report["rules"] if rule["historical_rule_id"] == "INC-001")
    assert inc001["identity_resolution"] == "AMBIGUOUS_KNOWN_PRODUCTION_SEED_COLLISION"
    assert "statutory_registry" in {
        candidate["artifact"] for candidate in inc001["source_candidates"]
    }
    assert inc001["evidence_contract"]["status"] in {"MAPPED", "MISSING"}
    assert inc001["applicability_contract"]["status"] in {"MAPPED", "MISSING"}

    assert all(
        rule["seed_vs_statutory_basis"] != "EXACT_TEXT_MATCH"
        or "statutory_registry" in {candidate["artifact"] for candidate in rule["source_candidates"]}
        for rule in report["rules"]
    )



def test_identity_seed_sql_parser_rejects_malformed_and_duplicate_rows() -> None:
    audit = runpy.run_path(str(SCRIPT), run_name="rule_audit_test")
    parse_ids = audit["sql_values_cte_rule_ids"]
    valid = (
        "WITH engine_rule_ids (rule_id) AS (VALUES "
        "('INC-001'), ('INC-003')) "
        "INSERT INTO public.legal_rule_identities"
    )
    assert parse_ids(valid, "engine_rule_ids") == {"INC-001", "INC-003"}

    malformed = (
        "WITH engine_rule_ids (rule_id) AS (VALUES "
        "('INC-001'), ('not-a-rule')) "
        "INSERT INTO public.legal_rule_identities"
    )
    duplicate = (
        "WITH engine_rule_ids (rule_id) AS (VALUES "
        "('INC-001'), ('INC-001')) "
        "INSERT INTO public.legal_rule_identities"
    )
    import pytest
    with pytest.raises(ValueError, match="malformed SQL values"):
        parse_ids(malformed, "engine_rule_ids")
    with pytest.raises(ValueError, match="duplicate IDs"):
        parse_ids(duplicate, "engine_rule_ids")


def test_unresolved_runtime_constructor_cannot_be_certified() -> None:
    audit = runpy.run_path(str(SCRIPT), run_name="rule_audit_test")
    visitor = audit["RuntimeEvaluatorVisitor"]()
    visitor.visit(ast.parse(
        "def emit(dynamic_id):\n"
        "    return ComplianceFlag(rule_id=dynamic_id)\n"
    ))
    assert visitor.unresolved
    assert visitor.unresolved[0]["rule_id_expression"] == "dynamic_id"


def test_alias_seed_parser_reconciles_insert_and_exclusions() -> None:
    audit = runpy.run_path(str(SCRIPT), run_name="rule_audit_test")
    parse_aliases = audit["alias_seed_rule_ids"]
    sql = """
        INSERT INTO public.legal_rule_aliases (
            canonical_rule_id, source_namespace, historical_rule_id,
            resolution_status, mapping_basis
        )
        SELECT identity.id, 'nlc_platform.legal_rules', substring(identity.creation_basis
            from length('NLC_ENGINE_RULE_ID_CANDIDATE:') + 1),
            'UNRESOLVED', 'candidate only'
        FROM public.legal_rule_identities identity
        JOIN public.legal_rules legacy
          ON legacy.rule_id = substring(
              identity.creation_basis
              from length('NLC_ENGINE_RULE_ID_CANDIDATE:') + 1
          )
        WHERE identity.creation_basis LIKE 'NLC_ENGINE_RULE_ID_CANDIDATE:%'
          AND legacy.is_active IS TRUE
          AND legacy.rule_id <> 'INC-001'
          AND legacy.rule_id <> 'INC-002'
        ON CONFLICT (source_namespace, historical_rule_id, canonical_rule_id)
        DO NOTHING
    """
    aliases, exclusions = parse_aliases(
        sql, "nlc_platform.legal_rules",
        {"INC-001", "INC-003", "INC-004"},
        expected_exclusions={"INC-001", "INC-002"},
    )
    assert aliases == {"INC-003", "INC-004"}
    assert exclusions == {"INC-001", "INC-002"}
