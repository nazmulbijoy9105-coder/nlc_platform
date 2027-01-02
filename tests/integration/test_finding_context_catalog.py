from datetime import date, datetime, timezone
from types import MappingProxyType

import pytest

from app.rule_engine.finding_context import FindingContextCatalog, RuleFindingContext


def _context(rule_id="AGM-001", **overrides):
    values = {
        "historical_rule_id": rule_id,
        "source_namespace": "NLC_STATUTORY_REGISTRY",
        "jurisdiction": "BD",
        "effective_date": date(2026, 1, 1),
        "effective_date_basis": "Reviewed source commencement provision",
        "effective_date_source_ref": "source:companies-act:section-81",
        "required_fact_keys": ("incorporation_date", "last_agm_date"),
        "evidence_roles_by_fact_key": {
            "incorporation_date": "COMPANY_REGISTER",
            "last_agm_date": "AGM_MINUTES",
        },
    }
    values.update(overrides)
    return RuleFindingContext(**values)


def test_context_normalises_and_freezes_fact_and_evidence_contract():
    context = _context(
        historical_rule_id=" AGM-001 ",
        required_fact_keys=(" incorporation_date ", "last_agm_date"),
    )
    assert context.historical_rule_id == "AGM-001"
    assert context.required_fact_keys == ("incorporation_date", "last_agm_date")
    assert isinstance(context.evidence_roles_by_fact_key, MappingProxyType)
    with pytest.raises(TypeError):
        context.evidence_roles_by_fact_key["last_agm_date"] = "UNTRUSTED"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("historical_rule_id", "  ", "historical_rule_id"),
        ("source_namespace", "", "source_namespace"),
        ("jurisdiction", " " * 33, "jurisdiction"),
        ("effective_date_basis", "", "effective_date_basis"),
        ("effective_date_source_ref", "", "effective_date_source_ref"),
        ("effective_date", datetime(2026, 1, 1, tzinfo=timezone.utc), "date without a time"),
        ("required_fact_keys", "not-a-sequence-of-keys", "sequence of fact-key strings"),
        ("required_fact_keys", ("same", "same"), "must not contain duplicates"),
        ("evidence_roles_by_fact_key", [], "must be a mapping"),
        ("evidence_roles_by_fact_key", {"unknown_fact": "ROLE"}, "must reference declared"),
    ],
)
def test_context_rejects_malformed_or_unsupported_legal_fact_contract(field, value, message):
    with pytest.raises(ValueError, match=message):
        _context(**{field: value})


def test_catalog_requires_exact_context_types_and_matching_rule_ids():
    with pytest.raises(ValueError, match="catalog_version"):
        FindingContextCatalog(" ", {})
    with pytest.raises(ValueError, match="must be a mapping"):
        FindingContextCatalog("v1", [])
    with pytest.raises(ValueError, match="must be RuleFindingContext"):
        FindingContextCatalog("v1", {"AGM-001": object()})
    with pytest.raises(ValueError, match="does not match"):
        FindingContextCatalog("v1", {"AGM-002": _context("AGM-001")})
    with pytest.raises(ValueError, match="duplicate normalized"):
        FindingContextCatalog(
            "v1",
            {"AGM-001": _context("AGM-001"), " AGM-001 ": _context("AGM-001")},
        )


def test_catalog_returns_only_exact_immutable_coverage():
    context = _context()
    catalog = FindingContextCatalog("v1", {"AGM-001": context})
    result = catalog.require_exact_coverage(["AGM-001"])
    assert result["AGM-001"] is context
    assert isinstance(result, MappingProxyType)


@pytest.mark.parametrize(
    ("emitted", "message"),
    [
        (["AGM-001", "AGM-001"], "duplicate rule IDs"),
        (["AGM-002"], "missing contexts"),
        (["AGM-001"], "unused contexts"),
        ("AGM-001", "sequence of rule IDs"),
        ([" "], "emitted rule ID"),
    ],
)
def test_catalog_rejects_duplicate_partial_or_stale_finding_coverage(emitted, message):
    catalog = FindingContextCatalog("v1", {"AGM-001": _context()})
    with pytest.raises(ValueError, match=message):
        catalog.require_exact_coverage(emitted)
