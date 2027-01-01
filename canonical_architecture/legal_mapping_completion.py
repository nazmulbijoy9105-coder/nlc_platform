"""Per-rule legal mapping closure ledger for NLC's canonical 85-rule catalogue.

Diagnostic only: candidate links never become approved mappings, and a rule is
complete only when every source, temporal, applicability, input, evidence and
evaluator gate is evidenced.
"""
from __future__ import annotations
from typing import Any
from canonical_architecture.legal_rule_metadata import EXPECTED_RULE_COUNT, LEGAL_RULE_METADATA_REGISTRY
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

_COMPLETED_EVALUATOR_STATUS = "VERIFIED_DETERMINISTIC_EVALUATOR"


def rule_mapping_completion(rule_id: str) -> dict[str, Any]:
    if rule_id not in LEGAL_RULE_METADATA_REGISTRY:
        raise KeyError(rule_id)
    rule = LEGAL_RULE_METADATA_REGISTRY[rule_id]
    source = rule.legal_source
    blockers: list[str] = []
    if not source.candidate_provisions:
        blockers.append("EXACT_PROVISION_MAPPING_MISSING")
    if not source.official_source_uri:
        blockers.append("OFFICIAL_PRIMARY_SOURCE_URI_MISSING")
    if source.source_status != "VERIFIED_PRIMARY_SOURCE":
        blockers.append("PRIMARY_SOURCE_NOT_AUTHENTICATED")
    if not source.source_text_sha256:
        blockers.append("SOURCE_TEXT_SHA256_MISSING")
    elif len(source.source_text_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in source.source_text_sha256.lower()):
        blockers.append("SOURCE_TEXT_SHA256_INVALID")
    if source.source_status == "VERIFIED_PRIMARY_SOURCE" and source.source_capture_sha256 != source.source_text_sha256:
        blockers.append("AUTHENTICATED_HASH_DOES_NOT_MATCH_CAPTURED_BYTES")
    if not source.source_capture_sha256:
        blockers.append("SOURCE_CAPTURE_SHA256_MISSING")
    elif len(source.source_capture_sha256) != 64 or any(
        ch not in "0123456789abcdef" for ch in source.source_capture_sha256.lower()
    ):
        blockers.append("SOURCE_CAPTURE_SHA256_INVALID")
    if not source.source_capture_status:
        blockers.append("SOURCE_CAPTURE_STATUS_MISSING")
    if not source.issuing_authority:
        blockers.append("ISSUING_AUTHORITY_UNRESOLVED")
    if not source.source_record_ids:
        blockers.append("PRIMARY_SOURCE_RECORD_ID_MISSING")
    if not source.source_revisions:
        blockers.append("AMENDMENT_HISTORY_NOT_RECORDED")
    if len(source.source_revision_sha256) != 64 or any(
        ch not in "0123456789abcdef" for ch in source.source_revision_sha256
    ):
        blockers.append("AMENDMENT_CHAIN_FINGERPRINT_INVALID")
    invalid_revisions = [
        revision.instrument_title
        for revision in source.source_revisions
        if not revision.instrument_title
        or not revision.source_claim_status
        or not revision.rule_effect_status
        or not revision.source_notes
    ]
    if invalid_revisions:
        blockers.append("SOURCE_REVISION_HISTORY_INCOMPLETE")
    if not source.source_verified_by or not source.source_verified_at:
        blockers.append("SOURCE_VERIFICATION_AUDIT_MISSING")
    if source.operative_interval_status != "RESOLVED":
        blockers.append("RULE_SPECIFIC_OPERATIVE_INTERVAL_UNRESOLVED")
    if source.operative_interval_from is None:
        blockers.append("OPERATIVE_INTERVAL_START_MISSING")
    if source.legal_validation_status != "SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE":
        blockers.append("SOURCE_AND_TEMPORAL_VALIDATION_INCOMPLETE")
    if not rule.applicability_company_classes:
        blockers.append("COMPANY_CLASS_APPLICABILITY_MISSING")
    if rule.applicability_mapping_status != "VERIFIED_RULE_SPECIFIC_APPLICABILITY":
        blockers.append("APPLICABILITY_REQUIRES_RULE_SPECIFIC_VALIDATION")
    if not rule.exception_conditions:
        blockers.append("RULE_SPECIFIC_EXCEPTIONS_NOT_EXPLICITLY_RECORDED")
    provisional_types = [item.key for item in rule.fact_inputs if item.type_mapping_status == "PROVISIONAL_STRING_FALLBACK_REQUIRES_DOMAIN_VALIDATION"]
    if provisional_types:
        blockers.append("FACT_INPUT_TYPES_REQUIRE_DOMAIN_VALIDATION")
    declared_fact_keys = {item.key for item in rule.fact_inputs}
    malformed_fact_contracts = [
        item.key for item in rule.fact_inputs
        if not item.key
        or not item.validation_contract
        or not item.collection_prompt
        or not item.verification_guidance
        or not item.temporal_basis
        or not item.provenance_required
        or not set(item.provenance_fields) >= {"source_type", "source_reference", "source_date", "source_issuer"}
    ]
    if malformed_fact_contracts:
        blockers.append("FACT_INPUT_CONTRACT_OR_PROVENANCE_INCOMPLETE")
    approved_requiredness = [
        item.key for item in rule.fact_inputs
        if item.required_for_assessment and item.requiredness_status != "APPROVED_RULE_SPECIFIC_MANDATORY_INPUT"
    ]
    if approved_requiredness:
        blockers.append("FACT_REQUIREDNESS_APPROVAL_INVALID")
    approved_roles = [role for role in rule.evidence_information_requirements if role.mapping_approval_status == "APPROVED"]
    malformed_approvals = [
        role.evidence_type
        for role in approved_roles
        if not role.mapping_approved_by
        or not role.mapping_approved_at
        or not role.mapping_approval_rationale
        or not role.linked_fact_keys
        or not set(role.linked_fact_keys) <= declared_fact_keys
    ]
    if malformed_approvals:
        blockers.append("EVIDENCE_ROLE_APPROVAL_AUDIT_OR_FACT_BINDING_INVALID")
    approved_fact_keys = {
        fact_key
        for role in approved_roles
        if role.mapping_approved_by and role.mapping_approved_at and role.mapping_approval_rationale
        and set(role.linked_fact_keys) <= declared_fact_keys
        for fact_key in role.linked_fact_keys
    }
    unlinked_facts = [item.key for item in rule.fact_inputs if item.key not in approved_fact_keys]
    if unlinked_facts:
        blockers.append("FACT_TO_EVIDENCE_LINKS_MISSING")
    pending_roles = [
        item.evidence_type
        for item in rule.evidence_information_requirements
        if item.mapping_approval_status != "APPROVED" or not item.linked_fact_keys
    ]
    if pending_roles:
        blockers.append("EVIDENCE_ROLE_MAPPINGS_NOT_APPROVED")
    malformed_evidence_contracts = [
        role.evidence_type
        for role in rule.evidence_information_requirements
        if not role.evidence_type
        or not role.expected_issuer_class
        or not role.collection_guidance
        or not role.verification_guidance
        or not role.source_mapping_status
        or not role.linked_fact_keys
        or not set(role.linked_fact_keys) <= declared_fact_keys
    ]
    if malformed_evidence_contracts:
        blockers.append("EVIDENCE_ROLE_CONTRACT_OR_FACT_LINK_INVALID")
    if rule.evaluator_mapping_status != _COMPLETED_EVALUATOR_STATUS:
        blockers.append("DETERMINISTIC_EVALUATOR_NOT_RULE_SPECIFICALLY_VERIFIED")
    if rule.information_contract_status != "VERIFIED_RULE_SPECIFIC_INFORMATION_CONTRACT":
        blockers.append("INFORMATION_CONTRACT_REQUIRES_RULE_SPECIFIC_VALIDATION")
    return {
        "rule_id": rule_id,
        "legal_domain": rule.legal_domain,
        "candidate_citation": source.candidate_citation,
        "candidate_provisions": list(source.candidate_provisions),
        "official_source_uri": source.official_source_uri,
        "source_record_ids": list(source.source_record_ids),
        "source_revision_count": len(source.source_revisions),
        "source_revision_sha256": source.source_revision_sha256,
        "source_status": source.source_status,
        "source_text_sha256_present": bool(source.source_text_sha256),
        "source_capture_sha256_present": bool(source.source_capture_sha256),
        "source_capture_hash_matches_text": bool(
            source.source_text_sha256
            and source.source_capture_sha256
            and source.source_text_sha256.lower() == source.source_capture_sha256.lower()
        ),
        "source_capture_status": source.source_capture_status,
        "issuing_authority_present": bool(source.issuing_authority),
        "source_revision_count": len(source.source_revisions),
        "source_record_ids": list(source.source_record_ids),
        "operative_interval_status": source.operative_interval_status,
        "operative_interval_from": source.operative_interval_from.isoformat() if source.operative_interval_from else None,
        "operative_interval_to_exclusive": source.operative_interval_to_exclusive.isoformat() if source.operative_interval_to_exclusive else None,
        "applicability_mapping_status": rule.applicability_mapping_status,
        "exception_conditions": list(rule.exception_conditions),
        "exception_conditions_explicit": bool(rule.exception_conditions),
        "fact_input_count": len(rule.fact_inputs),
        "fact_input_contracts_complete": not malformed_fact_contracts,
        "malformed_fact_contract_keys": malformed_fact_contracts,
        "provisional_fact_type_keys": provisional_types,
        "unlinked_fact_keys": unlinked_facts,
        "evidence_role_count": len(rule.evidence_information_requirements),
        "pending_evidence_roles": pending_roles,
        "malformed_evidence_contracts": malformed_evidence_contracts,
        "malformed_approved_evidence_roles": malformed_approvals,
        "approved_fact_keys": sorted(approved_fact_keys),
        "evaluator_mapping_status": rule.evaluator_mapping_status,
        "information_contract_status": rule.information_contract_status,
        "closure_blockers": blockers,
        "mapping_complete": not blockers,
        "scoring_release_eligible": False,
        "file_upload_required": False,
    }


def legal_mapping_completion_report() -> dict[str, Any]:
    if len(LEGAL_RULE_METADATA_REGISTRY) != EXPECTED_RULE_COUNT or set(LEGAL_RULE_METADATA_REGISTRY) != set(STATUTORY_RULE_REGISTRY):
        raise RuntimeError("Legal mapping report requires exact parity with the canonical 85-rule registry")
    rules = [rule_mapping_completion(rule_id) for rule_id in sorted(LEGAL_RULE_METADATA_REGISTRY)]
    blocker_counts: dict[str, int] = {}
    for item in rules:
        for blocker in item["closure_blockers"]:
            blocker_counts[blocker] = blocker_counts.get(blocker, 0) + 1
    complete = sum(item["mapping_complete"] for item in rules)
    return {
        "schema_version": "1.0.0",
        "canonical_rule_count": EXPECTED_RULE_COUNT,
        "rules": rules,
        "coverage": {
            "rules": len(rules),
            "mapping_complete_rules": complete,
            "mapping_incomplete_rules": len(rules) - complete,
            "rules_with_authenticated_primary_source": sum(item["source_status"] == "VERIFIED_PRIMARY_SOURCE" for item in rules),
            "rules_with_source_capture_hash": sum(item["source_capture_sha256_present"] for item in rules),
            "rules_with_matching_source_capture_hash": sum(item["source_capture_hash_matches_text"] for item in rules),
            "rules_with_issuing_authority": sum(item["issuing_authority_present"] for item in rules),
            "rules_with_source_revision_history": sum(item["source_revision_count"] > 0 for item in rules),
            "rules_with_resolved_operative_interval": sum(item["operative_interval_status"] == "RESOLVED" for item in rules),
            "rules_with_complete_fact_input_contracts": sum(item["fact_input_contracts_complete"] for item in rules),
            "rules_with_all_fact_inputs_evidence_linked": sum(not item["unlinked_fact_keys"] for item in rules),
            "rules_with_approved_evidence_roles": sum(not item["pending_evidence_roles"] for item in rules),
            "rules_with_verified_deterministic_evaluators": sum(item["evaluator_mapping_status"] == _COMPLETED_EVALUATOR_STATUS for item in rules),
            "blocker_counts": dict(sorted(blocker_counts.items())),
            "scoring_release_eligible_rules": 0,
            "file_upload_required_rules": 0,
        },
        "policy": {
            "candidate_citations_are_not_legal_approval": True,
            "candidate_evidence_links_are_not_approved_mappings": True,
            "unresolved_dates_must_not_be_inferred": True,
            "missing_mandatory_information_state": "NOT_EVALUATED",
            "legal_score_release_enabled": False,
        },
    }
