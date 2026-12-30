import unittest
from copy import deepcopy

from app.rule_engine.nlc_scoring_guard import (
    REQUIRED_CASES,
    assess_rule,
    canonical_hash,
    score_rules,
)


def sample():
    rule = {
        "rule_id": "R001",
        "rule_text": "Synthetic test proposition only",
        "logic": "b" * 64,
        "effective_from": "2025-01-01",
        "effective_to": "2026-01-01",
        "sources": [{
            "type": "Act",
            "pinpoint": "s. 1",
            "reviewer": "Counsel",
            "supports_conclusion": True,
            "source_sha256": "a" * 64,
            "version": "synthetic-v1",
            "applicability": {"company_type": "PRIVATE_LIMITED"},
        }],
        "legal_analysis": "Synthetic test only; not a legal conclusion",
        "applicability": {"company_type": "PRIVATE_LIMITED"},
        "conditions": [],
        "exceptions": [],
        "dependencies": [],
        "required_fact_keys": [],
        "required_evidence_roles": [],
        "event_date_mapping": {"status": "RESOLVED"},
        "selected_version_id": "synthetic-v1",
        "catalogue_rule_version": "test-catalogue-v1",
        "approval": {"status": "APPROVED", "reviewer": "Counsel"},
    }
    digest = canonical_hash(rule)
    rule["approval"]["hash"] = digest
    rule["logic_tests"] = [
        {"type": case_type, "passed": True, "hash": digest, "ci_run_id": "12345", "ci_commit_sha": "c" * 40, "logic_build_sha256": rule["logic"]}
        for case_type in sorted(REQUIRED_CASES)
    ]
    return rule


def rehash(rule):
    digest = canonical_hash(rule)
    rule["approval"]["hash"] = digest
    for case in rule["logic_tests"]:
        case["hash"] = digest


def guarded_score(rules, facts_date, evaluator):
    rule_ids = {rule["rule_id"] for rule in rules}
    return score_rules(
        rules,
        facts_date,
        evaluator,
        expected_rule_ids=rule_ids,
        inventory_rule_ids=rule_ids,
        expected_inventory_ids=rule_ids,
    )


class ScoringGuardTests(unittest.TestCase):
    def test_green_with_complete_synthetic_evidence(self):
        self.assertEqual(
            guarded_score([sample()], "2025-02-01", lambda rule, day: "PASS")["status"],
            "GREEN",
        )


    def test_missing_inventory_contract_never_green(self):
        self.assertEqual(
            score_rules([sample()], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_empty_ruleset_never_green(self):
        self.assertEqual(
            guarded_score([], "2025-02-01", lambda rule, day: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_blocked_not_green(self):
        rule = sample()
        rule["blocked"] = True
        self.assertEqual(
            guarded_score([rule], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_stale_on_logic_change(self):
        rule = sample()
        rule["logic"] = "changed-build-digest"
        self.assertEqual(
            assess_rule(rule, "2025-02-01", lambda r, d: "PASS")["status"],
            "STALE",
        )


    def test_applicability_change_invalidates_approval(self):
        rule = sample()
        rule["applicability"]["company_type"] = "PUBLIC_LIMITED"
        self.assertEqual(
            assess_rule(rule, "2025-02-01", lambda r, d: "PASS")["status"],
            "STALE",
        )

    def test_boundary_end_is_exclusive(self):
        self.assertEqual(
            guarded_score([sample()], "2026-01-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_missing_logic_case_blocks(self):
        rule = sample()
        rule["logic_tests"].pop()
        self.assertEqual(
            guarded_score([rule], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_source_not_supported_blocks(self):
        rule = sample()
        rule["sources"][0]["supports_conclusion"] = False
        rehash(rule)
        self.assertEqual(
            guarded_score([rule], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_missing_source_hash_blocks(self):
        rule = sample()
        rule["sources"][0].pop("source_sha256")
        rehash(rule)
        self.assertEqual(
            guarded_score([rule], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_evaluator_exception_blocks(self):
        def boom(rule, day):
            raise RuntimeError("failure")

        self.assertEqual(
            guarded_score([sample()], "2025-02-01", boom)["status"],
            "UNDETERMINED",
        )

    def test_unknown_evaluator_result_blocks(self):
        self.assertEqual(
            guarded_score([sample()], "2025-02-01", lambda r, d: "MAYBE")["status"],
            "UNDETERMINED",
        )

    def test_red_when_verified_evaluator_finds_failure(self):
        self.assertEqual(
            guarded_score([sample()], "2025-02-01", lambda r, d: "FAIL")["status"],
            "RED",
        )

    def test_duplicate_rule_id_blocks(self):
        rule = sample()
        self.assertEqual(
            guarded_score([rule, deepcopy(rule)], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_missing_expected_rule_blocks(self):
        self.assertEqual(
            score_rules(
                [sample()],
                "2025-02-01",
                lambda r, d: "PASS",
                expected_rule_ids={"R001", "R002"},
                inventory_rule_ids={"R001"},
                expected_inventory_ids={"R001"},
            )["status"],
            "UNDETERMINED",
        )

    def test_85_rule_inventory_mismatch_blocks(self):
        expected = {f"R{i:03d}" for i in range(1, 86)}
        supplied = set(expected)
        supplied.remove("R085")
        self.assertEqual(
            score_rules(
                [sample()],
                "2025-02-01",
                lambda r, d: "PASS",
                expected_rule_ids={"R001"},
                expected_inventory_ids=expected,
                inventory_rule_ids=supplied,
            )["status"],
            "UNDETERMINED",
        )


    def test_ci_provenance_is_required_for_logic_attestations(self):
        rule = sample()
        rule["logic_tests"][0].pop("ci_run_id")
        self.assertEqual(
            guarded_score([rule], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_duplicate_logic_test_case_blocks(self):
        rule = sample()
        rule["logic_tests"].append(dict(rule["logic_tests"][0]))
        rehash(rule)
        self.assertEqual(
            guarded_score([rule], "2025-02-01", lambda r, d: "PASS")["status"],
            "UNDETERMINED",
        )

    def test_rule_specific_event_date_is_required(self):
        self.assertEqual(
            guarded_score(
                [sample()],
                {"R001": None},
                lambda r, d: "PASS",
            )["status"],
            "UNDETERMINED",
        )


if __name__ == "__main__":
    unittest.main()
