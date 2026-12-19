#!/usr/bin/env python3
"""Unit tests for structural object validation; uses only synthetic test data."""
import hashlib
import unittest

from gate_object_validator import (
    factual_gate_state, legal_gate_state, validate_evidence_object,
    validate_legal_proposition,
)


def legal_record():
    return {
        "proposition_id":"TEST-PROP-001","version":1,"jurisdiction":"BD",
        "instrument_id":"SYNTHETIC-INSTRUMENT","provision_ref":"TEST-SECTION",
        "source_object":{"source_id":"TEST-SOURCE","uri":"test://synthetic/source",
                         "sha256":None,"issuer_authentication":"TEST_STUB"},
        "operative_period":{"valid_from":"2020-01-01","valid_to":None,"temporal_status":"UNRESOLVED"},
        "applicability":{"status":"UNRESOLVED","scope_basis":"Synthetic fixture only"},
        "dependencies":{"status":"UNRESOLVED","proposition_ids":[]},
        "exceptions":{"status":"UNRESOLVED","assessment":"Not assessed"},
        "conflicts":{"status":"UNRESOLVED","conflict_ids":[]},
        "review":{"reviewer_role":"TEST_REVIEWER","status":"PENDING","decision_ref":None},
    }


def evidence_record(payload):
    return {
        "evidence_id":"TEST-EVID-001","version":1,"predicate_id":"TEST-PREDICATE",
        "media_type":"text/plain","byte_length":len(payload),
        "sha256":hashlib.sha256(payload).hexdigest(),
        "origin":{"issuer":"Synthetic generator","source_uri":"test://synthetic/evidence",
                  "acquisition_method":"IN_MEMORY_TEST"},
        "acquired_at":"2026-12-15T00:00:00Z",
        "custody_events":[{"actor":"test","event":"generated","at":"2026-12-15T00:00:00Z",
                           "integrity_ref":"test-run"}],
        "authentication":"TEST_STUB","temporal_relevance":"UNRESOLVED",
        "contradiction_state":"UNASSESSED",
        "review":{"reviewer_role":"TEST_REVIEWER","status":"PENDING","decision_ref":None},
    }


class GateObjectTests(unittest.TestCase):
    def test_legal_record_is_structurally_complete_but_not_approved(self):
        record = legal_record()
        self.assertEqual(validate_legal_proposition(record), [])
        self.assertEqual(legal_gate_state(record), "UNRESOLVED_OR_NOT_APPROVED")

    def test_evidence_hash_and_length_are_checked_against_actual_bytes(self):
        payload = b"synthetic-only test bytes"
        record = evidence_record(payload)
        self.assertEqual(validate_evidence_object(record, payload), [])
        self.assertEqual(validate_evidence_object(record, payload + b"!"), [
            "evidence object TEST-EVID-001: payload byte length mismatch",
            "evidence object TEST-EVID-001: payload SHA-256 mismatch",
        ])

    def test_missing_custody_blocks_structural_validation(self):
        record = evidence_record(b"x")
        record["custody_events"] = []
        self.assertTrue(any("custody event" in e for e in validate_evidence_object(record)))

    def test_test_stub_never_counts_as_verified_fact(self):
        record = evidence_record(b"x")
        self.assertEqual(factual_gate_state(record), "UNRESOLVED_OR_NOT_SUFFICIENT")

    def test_test_stub_and_missing_source_hash_never_open_legal_gate(self):
        record = legal_record()
        self.assertEqual(legal_gate_state(record), "UNRESOLVED_OR_NOT_APPROVED")
        record["source_object"]["issuer_authentication"] = "VERIFIED"
        record["review"]["status"] = "APPROVED"
        self.assertEqual(legal_gate_state(record), "UNRESOLVED_OR_NOT_APPROVED")
