from __future__ import annotations

from scripts.validate_three_completion_gates import evaluate_completion_gates


DIGEST = "a" * 64
RULE_IDS = [f"AGM-{index:03d}" for index in range(1, 86)]


def complete_manifest():
    doctrinal = []
    mechanism = []
    for rule_id in RULE_IDS:
        doctrinal.append({
            "rule_id": rule_id,
            "primary_source": {
                "official_uri": "https://example.gov.invalid/official-source",
                "artifact_sha256": DIGEST,
                "retrieved_at": "2026-12-10T00:00:00Z",
            },
            "propositions": [{
                "provision": "Section 1",
                "locator": "section-1",
                "proposition": "A proposition supplied by the reviewed source.",
            }],
            "temporal": {"disposition": "ADJUDICATED", "basis": "Source commencement provision"},
            "scope": {"decision": "IN_SCOPE", "rationale": "Documented scope decision"},
            "review": {
                "reviewer_id": "reviewer-1",
                "role": "authorised legal reviewer",
                "reviewed_at": "2026-12-10",
                "decision": "accepted",
            },
            "disposition": "VERIFIED_IN_SCOPE",
        })
        scenarios = [
            {"kind": "POSITIVE", "status": "PASSED", "expected": "PASS", "actual": "PASS"},
            {"kind": "UNRESOLVED", "status": "PASSED", "expected": "REVIEW_REQUIRED", "actual": "REVIEW_REQUIRED"},
        ]
        if rule_id == RULE_IDS[0]:
            scenarios.extend(
                {"kind": kind, "status": "PASSED", "expected": expected, "actual": expected}
                for kind, expected in (
                    ("NEGATIVE", "FAIL"),
                    ("BOUNDARY_DATE", "PASS"),
                    ("AMENDMENT_TRANSITION", "PASS"),
                    ("EXCEPTION", "NOT_APPLICABLE"),
                    ("MISSING_FACT", "NOT_EVALUATED"),
                    ("STALE_FACT", "REVIEW_REQUIRED"),
                    ("CONTRADICTORY_FACT", "REVIEW_REQUIRED"),
                    ("AMBIGUOUS_PROVENANCE", "REVIEW_REQUIRED"),
                    ("TENANT_ISOLATION", "NO_CROSS_TENANT_ACCESS"),
                    ("OUT_OF_SCOPE_INJECTION", "NO_SCORE_IMPACT"),
                )
            )
        mechanism.append({
            "rule_id": rule_id,
            "evaluator_version": "test-evaluator-1",
            "evaluator_artifact_sha256": DIGEST,
            "scenarios": scenarios,
        })
    return {
        "catalogue": {"active_rule_ids": RULE_IDS},
        "doctrinal": {"rules": doctrinal},
        "mechanism": {
            "dependency_manifest_sha256": DIGEST,
            "acceptance_suite_sha256": DIGEST,
            "suite_commit_sha": "b" * 40,
            "all_tests_passed": True,
            "rules": mechanism,
        },
        "empirical": {
            "preregistration": {"protocol_uri": "https://example.invalid/protocol", "protocol_sha256": DIGEST},
            "conditions": {
                condition: {
                    "operational_definition": f"Pre-registered definition for {condition}",
                    "dataset_sha256": DIGEST,
                    "system_sha256": DIGEST,
                    "runs": [{\n                        "status": "COMPLETE", "run_id": f"{condition}-001",\n                        "protocol_sha256": DIGEST, "dataset_sha256": DIGEST,\n                        "system_sha256": DIGEST,\n                    }],
                }
                for condition in ("B0", "B1", "P1")
            },
            "independent_review": {
                "independent": True,
                "conflicts_declared": True,
                "reviewer_id": "external-reviewer",
                "role": "independent evaluator",
                "reviewed_at": "2026-12-10",
                "findings": "Review record",
            },
            "statistical_analysis": {
                "report_sha256": DIGEST,
                "methods": "Pre-registered analysis methods",
                "results_uri": "https://example.invalid/results",
            },
            "limitations": ["Finite scenario sample; external validity is limited."],
        },
    }


def test_all_three_gates_complete_only_with_separate_evidence():
    result = evaluate_completion_gates(complete_manifest())
    assert result["overall_complete"] is True
    assert {item["status"] for item in result["gates"].values()} == {"COMPLETE"}


def test_missing_source_package_blocks_doctrine_without_blocking_other_gates():
    manifest = complete_manifest()
    manifest["doctrinal"]["rules"][0]["primary_source"]["artifact_sha256"] = ""
    result = evaluate_completion_gates(manifest)
    assert result["gates"]["doctrinal_source_package"]["status"] == "BLOCKED"
    assert result["gates"]["integrated_mechanism"]["status"] == "COMPLETE"
    assert result["gates"]["empirical_paper"]["status"] == "COMPLETE"
    assert result["overall_complete"] is False


def test_mechanism_rejects_unresolved_case_that_would_pass():
    manifest = complete_manifest()
    scenario = manifest["mechanism"]["rules"][0]["scenarios"][1]
    scenario["actual"] = "PASS"
    result = evaluate_completion_gates(manifest)
    assert result["gates"]["integrated_mechanism"]["status"] == "BLOCKED"
    assert any("scenario did not meet" in reason for reason in result["gates"]["integrated_mechanism"]["reasons"])


def test_empirical_gate_requires_defined_conditions_and_independent_review():
    manifest = complete_manifest()
    manifest["empirical"]["conditions"]["B1"]["operational_definition"] = ""
    manifest["empirical"]["independent_review"]["independent"] = False
    result = evaluate_completion_gates(manifest)
    assert result["gates"]["empirical_paper"]["status"] == "BLOCKED"
    assert any("B1" in reason for reason in result["gates"]["empirical_paper"]["reasons"])
    assert any("independent review" in reason for reason in result["gates"]["empirical_paper"]["reasons"])


def test_catalogue_must_remain_exactly_85_and_unique():
    manifest = complete_manifest()
    manifest["catalogue"]["active_rule_ids"].append("INC-001")
    result = evaluate_completion_gates(manifest)
    assert result["active_rule_count"] == 86
    assert result["gates"]["doctrinal_source_package"]["status"] == "BLOCKED"
    assert result["gates"]["integrated_mechanism"]["status"] == "BLOCKED"
