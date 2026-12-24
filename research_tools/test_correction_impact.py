#!/usr/bin/env python3
"""Synthetic tests for immutable correction-impact planning."""
import copy
import unittest

from correction_impact import affected_case_ids, plan_reassessment, validate_correction_event


def fixture():
    return {
        "legal_propositions": [
            {"proposition_id": "PARENT", "dependencies": {"proposition_ids": []}},
            {"proposition_id": "CHILD", "dependencies": {"proposition_ids": ["PARENT"]}},
            {"proposition_id": "GRANDCHILD", "dependencies": {"proposition_ids": ["CHILD"]}},
        ],
        "case_links": [
            {"case_id": "CASE-A", "proposition_ids": ["PARENT"], "evidence_ids": ["E1"]},
            {"case_id": "CASE-B", "proposition_ids": ["CHILD"], "evidence_ids": ["E2"]},
            {"case_id": "CASE-C", "proposition_ids": ["GRANDCHILD"], "evidence_ids": ["E3"]},
            {"case_id": "CASE-D", "proposition_ids": [], "evidence_ids": ["E1"]},
        ],
    }


def event(object_type="LEGAL_PROPOSITION", object_id="PARENT"):
    return {
        "correction_id": "CORR-001", "object_type": object_type, "object_id": object_id,
        "prior_version": 1, "new_version": 2, "reason": "synthetic correction test",
        "recorded_at": "2026-12-16T00:00:00Z", "new_object_ref": "TEST-OBJECT-v2"
    }


class CorrectionImpactTests(unittest.TestCase):
    def test_legal_correction_propagates_through_transitive_dependencies(self):
        self.assertEqual(affected_case_ids(fixture(), "LEGAL_PROPOSITION", "PARENT"),
                         ["CASE-A", "CASE-B", "CASE-C"])

    def test_evidence_correction_finds_all_directly_linked_cases(self):
        self.assertEqual(affected_case_ids(fixture(), "EVIDENCE", "E1"),
                         ["CASE-A", "CASE-D"])

    def test_reassessment_plan_preserves_prior_assessment_ids(self):
        prior = [
            {"assessment_id": "ASSESS-A-v1", "case_id": "CASE-A", "outcome": "WITHHELD"},
            {"assessment_id": "ASSESS-B-v1", "case_id": "CASE-B", "outcome": "UNRESOLVED"},
        ]
        snapshot = copy.deepcopy(prior)
        plan = plan_reassessment(fixture(), event(), prior)
        self.assertEqual(prior, snapshot)
        self.assertFalse(plan["historical_assessments_mutated"])
        self.assertEqual(plan["reassessments"][0]["prior_assessment_ids"], ["ASSESS-A-v1"])
        self.assertIsNone(plan["reassessments"][0]["new_assessment_id"])
        self.assertEqual(plan["reassessments"][0]["new_outcome"], "NOT_YET_ASSESSED")

    def test_invalid_version_jump_is_rejected(self):
        bad = event()
        bad["new_version"] = 3
        self.assertTrue(validate_correction_event(bad))
        with self.assertRaises(ValueError):
            plan_reassessment(fixture(), bad, [])

    def test_unlinked_correction_does_not_invent_affected_cases(self):
        self.assertEqual(affected_case_ids(fixture(), "EVIDENCE", "UNKNOWN"), [])


if __name__ == "__main__":
    unittest.main()
