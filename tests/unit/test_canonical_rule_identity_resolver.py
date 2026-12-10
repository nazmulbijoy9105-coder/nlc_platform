from datetime import date, datetime

import pytest

from app.rule_engine.canonical_identity import (
    canonical_definition_hash,
    canonical_definition_json,
    resolve_rule_identity,
)


NS = "engine-build:abc123"
LEGACY = "INC-001"
CANONICAL = "00000000-0000-0000-0000-000000000001"
REVISION = "00000000-0000-0000-0000-000000000002"
DEFINITION = {"provision": "Companies Act 1994, s. 81", "obligation": "hold_agm"}
REVISION_ROW = {
    "id": REVISION,
    "canonical_rule_id": CANONICAL,
    "revision_number": 1,
    "effective_from": "2020-01-01",
    "effective_to": None,
    "definition_json": DEFINITION,
    "definition_hash": canonical_definition_hash(DEFINITION),
    "evaluator_name": "nlc-statutory-evaluator",
    "evaluator_version": "2.0.0",
    "evaluator_artifact_hash": "a" * 64,
    "approval_state": "REVIEW_REQUIRED",
}
ALIAS_ROW = {
    "id": "00000000-0000-0000-0000-000000000003",
    "source_namespace": NS,
    "historical_rule_id": LEGACY,
    "canonical_rule_id": CANONICAL,
    "resolution_status": "RESOLVED",
    "valid_from": "2020-01-01",
    "valid_to": None,
}
IDENTITIES = {CANONICAL: {"identity_status": "ACTIVE"}}


def resolve(**overrides):
    args = {
        "source_namespace": NS,
        "historical_rule_id": LEGACY,
        "effective_date": date(2026, 1, 1),
        "aliases": [ALIAS_ROW],
        "identities": IDENTITIES,
        "revisions": [REVISION_ROW],
    }
    args.update(overrides)
    return resolve_rule_identity(**args)


def test_resolves_exact_namespaced_alias_and_effective_revision():
    result = resolve()
    assert result.status == "RESOLVED"
    assert result.canonical_rule_id == CANONICAL
    assert result.revision_id == REVISION
    assert result.revision_number == 1


def test_resolution_is_not_legal_or_scoring_approval():
    result = resolve()
    assert result.resolved
    assert result.approval_state == "REVIEW_REQUIRED"
    assert "not legal approval" in result.detail


def test_does_not_fallback_to_bare_legacy_identifier():
    result = resolve(source_namespace="different-engine-build")
    assert result.status == "UNRESOLVED"


def test_missing_alias_is_unresolved():
    result = resolve(aliases=[])
    assert result.status == "UNRESOLVED"


def test_multiple_applicable_aliases_are_ambiguous_even_same_target():
    result = resolve(aliases=[ALIAS_ROW, dict(ALIAS_ROW)])
    assert result.status == "AMBIGUOUS"


def test_explicit_ambiguous_alias_is_ambiguous():
    alias = dict(ALIAS_ROW, resolution_status="AMBIGUOUS")
    result = resolve(aliases=[alias])
    assert result.status == "AMBIGUOUS"


def test_unresolved_alias_never_resolves():
    alias = dict(ALIAS_ROW, resolution_status="UNRESOLVED")
    result = resolve(aliases=[alias])
    assert result.status == "UNRESOLVED"


def test_retired_alias_never_resolves():
    alias = dict(ALIAS_ROW, resolution_status="RETIRED")
    result = resolve(aliases=[alias])
    assert result.status == "RETIRED"


def test_alias_validity_uses_half_open_end_date():
    result = resolve(effective_date=date(2026, 1, 1),
                     aliases=[dict(ALIAS_ROW, valid_to="2026-01-01")])
    assert result.status == "ALIAS_OUT_OF_DATE"


def test_quarantined_identity_never_resolves():
    result = resolve(identities={CANONICAL: {"identity_status": "QUARANTINED"}})
    assert result.status == "IDENTITY_QUARANTINED"


def test_retired_identity_never_resolves():
    result = resolve(identities={CANONICAL: {"identity_status": "RETIRED"}})
    assert result.status == "RETIRED"


def test_unknown_identity_reference_fails_closed():
    alias = dict(ALIAS_ROW, canonical_rule_id="missing")
    result = resolve(aliases=[alias])
    assert result.status == "IDENTITY_MISSING"


def test_missing_effective_revision_fails_closed():
    result = resolve(revisions=[])
    assert result.status == "NO_EFFECTIVE_REVISION"


def test_overlapping_effective_revisions_are_ambiguous():
    second = dict(REVISION_ROW, id="revision-2", revision_number=2,
                  effective_from="2025-01-01")
    result = resolve(revisions=[REVISION_ROW, second])
    assert result.status == "AMBIGUOUS_REVISION"


def test_revision_hash_tampering_fails_closed():
    tampered = dict(REVISION_ROW, definition_json={"provision": "changed"})
    result = resolve(revisions=[tampered])
    assert result.status == "INVALID_REVISION_HASH"


def test_revision_missing_digest_fails_closed():
    missing = dict(REVISION_ROW, definition_hash="")
    result = resolve(revisions=[missing])
    assert result.status == "INVALID_REVISION_HASH"


def test_revision_end_date_is_exclusive():
    result = resolve(
        effective_date=date(2030, 1, 1),
        revisions=[dict(REVISION_ROW, effective_to="2030-01-01")],
    )
    assert result.status == "NO_EFFECTIVE_REVISION"


def test_definition_hash_is_key_order_independent():
    assert canonical_definition_hash({"a": 1, "b": 2}) == canonical_definition_hash(
        {"b": 2, "a": 1}
    )

def test_canonical_json_contract_v1_is_exact_and_unicode_preserving():
    value = {"z": None, "বাংলা": "আইন", "a": [True, False, 1, 1.5]}
    assert canonical_definition_json(value) == '{"a":[true,false,1,1.5],"z":null,"বাংলা":"আইন"}'
    assert canonical_definition_hash(value) == canonical_definition_hash(
        {"বাংলা": "আইন", "a": [True, False, 1, 1.5], "z": None}
    )


@pytest.mark.parametrize("value", [
    {"not_finite": float("nan")},
    {"not_finite": float("inf")},
    {"not_finite": float("-inf")},
])
def test_canonical_json_contract_rejects_non_finite_numbers(value):
    with pytest.raises(ValueError):
        canonical_definition_json(value)


def test_invalid_alias_date_fails_closed():
    result = resolve(aliases=[dict(ALIAS_ROW, valid_from="not-a-date")])
    assert result.status == "INVALID_ALIAS_INTERVAL"


def test_missing_alias_start_date_fails_closed():
    result = resolve(aliases=[dict(ALIAS_ROW, valid_from=None)])
    assert result.status == "INVALID_ALIAS_INTERVAL"


def test_invalid_revision_interval_fails_closed():
    bad = dict(REVISION_ROW, effective_from="2026-02-01",
               effective_to="2026-01-01")
    result = resolve(revisions=[bad])
    assert result.status == "INVALID_REVISION_INTERVAL"


@pytest.mark.parametrize("source_namespace,historical_rule_id", [("", LEGACY), (NS, "")])
def test_empty_lookup_key_is_rejected(source_namespace, historical_rule_id):
    result = resolve(source_namespace=source_namespace,
                     historical_rule_id=historical_rule_id)
    assert result.status == "INVALID_LOOKUP_KEY"



def test_datetime_is_not_accepted_as_effective_date():
    result = resolve(effective_date=datetime(2026, 1, 1, 12, 0))
    assert result.status == "INVALID_EFFECTIVE_DATE"


def test_missing_revision_number_fails_closed():
    invalid = dict(REVISION_ROW)
    invalid.pop("revision_number")
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_REVISION_METADATA"


def test_non_positive_revision_number_fails_closed():
    invalid = dict(REVISION_ROW, revision_number=0)
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_REVISION_METADATA"

@pytest.mark.parametrize("invalid_number", [True, 1.5, "1"])
def test_revision_number_rejects_coercible_non_integer_values(invalid_number):
    invalid = dict(REVISION_ROW, revision_number=invalid_number)
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_REVISION_METADATA"


def test_resolved_alias_without_registry_row_id_is_rejected():
    alias = dict(ALIAS_ROW)
    alias.pop("id")
    result = resolve(aliases=[alias])
    assert result.status == "INVALID_ALIAS_METADATA"



@pytest.mark.parametrize(
    "field", ["evaluator_name", "evaluator_version", "evaluator_artifact_hash"]
)
def test_revision_without_evaluator_linkage_fails_closed(field):
    invalid = dict(REVISION_ROW)
    invalid[field] = None
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_EVALUATOR_METADATA"
    # Non-resolved bindings must not carry a revision foreign key or metadata.
    assert result.revision_id is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("evaluator_name", " evaluator "),
        ("evaluator_version", " 1.0 "),
        ("evaluator_artifact_hash", "A" * 64),
    ],
)
def test_revision_rejects_noncanonical_evaluator_metadata(field, value):
    invalid = dict(REVISION_ROW)
    invalid[field] = value
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_EVALUATOR_METADATA"


def test_revision_rejects_uppercase_definition_digest():
    invalid = dict(REVISION_ROW, definition_hash=REVISION_ROW["definition_hash"].upper())
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_REVISION_HASH"


def test_revision_with_malformed_evaluator_digest_fails_closed():
    invalid = dict(REVISION_ROW, evaluator_artifact_hash="not-a-sha256")
    result = resolve(revisions=[invalid])
    assert result.status == "INVALID_EVALUATOR_METADATA"



def test_inc001_engine_and_legacy_namespaces_never_collapse_by_bare_id():
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

    assert "INC-001" in STATUTORY_RULE_REGISTRY
    assert "INC-002" not in STATUTORY_RULE_REGISTRY

    engine_alias = dict(ALIAS_ROW, source_namespace="NLC_ENGINE_REGISTRY_V2")
    legacy_alias = dict(
        ALIAS_ROW,
        source_namespace="nlc_platform.legal_rules",
        resolution_status="UNRESOLVED",
        canonical_rule_id="legacy-inc001-quarantine",
    )
    identities = {
        CANONICAL: {"identity_status": "ACTIVE"},
        "legacy-inc001-quarantine": {"identity_status": "QUARANTINED"},
    }
    engine_result = resolve(
        source_namespace="NLC_ENGINE_REGISTRY_V2",
        historical_rule_id="INC-001",
        aliases=[engine_alias, legacy_alias],
        identities=identities,
    )
    legacy_result = resolve(
        source_namespace="nlc_platform.legal_rules",
        historical_rule_id="INC-001",
        aliases=[ALIAS_ROW, legacy_alias],
        identities=identities,
    )
    assert engine_result.status == "RESOLVED"
    assert legacy_result.status == "UNRESOLVED"


def test_inc002_remains_outside_the_pinned_engine_registry():
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

    assert len(STATUTORY_RULE_REGISTRY) == 85
    assert "INC-002" not in STATUTORY_RULE_REGISTRY
