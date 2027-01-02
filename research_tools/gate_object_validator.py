#!/usr/bin/env python3
"""Structural validator for research dual-gate objects.

It validates object completeness and referential integrity only. It does not
authenticate sources, interpret Bangladesh law, decide evidential sufficiency,
or authorise any production conclusion.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


def _required(
    obj: dict[str, Any],
    keys: tuple[str, ...],
    label: str,
    errors: list[str],
    nullable: tuple[str, ...] = (),
) -> None:
    """Require key presence; permit explicit null only for declared nullable fields."""
    for key in keys:
        if key not in obj or obj[key] == "" or (obj[key] is None and key not in nullable):
            errors.append(f"{label}: missing required field {key}")


def validate_legal_proposition(item: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    label = f"legal proposition {item.get('proposition_id', '<unknown>')}"
    _required(item, ("proposition_id", "version", "jurisdiction", "instrument_id",
                     "provision_ref", "source_object", "operative_period",
                     "applicability", "dependencies", "exceptions", "conflicts", "review"),
              label, errors)
    source = item.get("source_object", {})
    _required(source, ("source_id", "uri", "issuer_authentication"), label + ".source", errors)
    if source.get("sha256") is not None and not HEX64.fullmatch(str(source["sha256"])):
        errors.append(f"{label}: source sha256 must be 64 hex characters or null")
    if source.get("issuer_authentication") == "VERIFIED" and not source.get("sha256"):
        errors.append(f"{label}: verified source requires a captured SHA-256")
    period = item.get("operative_period", {})
    _required(period, ("valid_from", "valid_to", "temporal_status"), label + ".period", errors,
              nullable=("valid_from", "valid_to"))
    for field in ("valid_from", "valid_to"):
        value = period.get(field)
        if value is not None:
            try:
                date.fromisoformat(value)
            except (TypeError, ValueError):
                errors.append(f"{label}: {field} must be ISO date or null")
    if period.get("valid_from") and period.get("valid_to"):
        if period["valid_to"] < period["valid_from"]:
            errors.append(f"{label}: valid_to precedes valid_from")
    for name, keys in {
        "applicability": ("status", "scope_basis"),
        "dependencies": ("status", "proposition_ids"),
        "exceptions": ("status", "assessment"),
        "conflicts": ("status", "conflict_ids"),
        "review": ("reviewer_role", "status", "decision_ref"),
    }.items():
        _required(item.get(name, {}), keys, label + "." + name, errors,
                  nullable=("decision_ref",) if name == "review" else ())
    return errors


def validate_evidence_object(item: dict[str, Any], payload: bytes | None = None) -> list[str]:
    errors: list[str] = []
    label = f"evidence object {item.get('evidence_id', '<unknown>')}"
    _required(item, ("evidence_id", "version", "predicate_id", "media_type", "byte_length",
                     "sha256", "origin", "acquired_at", "custody_events",
                     "authentication", "temporal_relevance", "contradiction_state", "review"),
              label, errors)
    if not HEX64.fullmatch(str(item.get("sha256", ""))):
        errors.append(f"{label}: sha256 must be 64 hexadecimal characters")
    if not isinstance(item.get("byte_length"), int) or item.get("byte_length", 0) <= 0:
        errors.append(f"{label}: byte_length must be a positive integer")
    origin = item.get("origin", {})
    _required(origin, ("issuer", "source_uri", "acquisition_method"), label + ".origin", errors)
    if not isinstance(item.get("custody_events"), list) or not item["custody_events"]:
        errors.append(f"{label}: at least one custody event is required")
    else:
        for index, event in enumerate(item["custody_events"]):
            _required(event, ("actor", "event", "at", "integrity_ref"), f"{label}.custody[{index}]", errors)
    try:
        datetime.fromisoformat(item.get("acquired_at", "").replace("Z", "+00:00"))
    except (TypeError, ValueError):
        errors.append(f"{label}: acquired_at must be ISO datetime")
    if payload is not None:
        if len(payload) != item.get("byte_length"):
            errors.append(f"{label}: payload byte length mismatch")
        if hashlib.sha256(payload).hexdigest() != item.get("sha256"):
            errors.append(f"{label}: payload SHA-256 mismatch")
    return errors


def validate_bundle(bundle: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if bundle.get("contract_version") != "1.0":
        errors.append("contract_version must be 1.0")
    if bundle.get("classification") != "RESEARCH_FIXTURE_ONLY":
        errors.append("classification must be RESEARCH_FIXTURE_ONLY")
    propositions = bundle.get("legal_propositions", [])
    evidence = bundle.get("evidence_objects", [])
    links = bundle.get("case_links", [])
    for item in propositions:
        errors.extend(validate_legal_proposition(item))
    for item in evidence:
        payload = item.get("test_payload_utf8")
        payload_bytes = payload.encode("utf-8") if isinstance(payload, str) else None
        if payload_bytes is None:
            errors.append(f"evidence object {item.get('evidence_id')}: actual payload bytes are required to verify byte length and SHA-256")
        errors.extend(validate_evidence_object(item, payload_bytes))
    proposition_ids = [x.get("proposition_id") for x in propositions]
    evidence_ids = [x.get("evidence_id") for x in evidence]
    if len(proposition_ids) != len(set(proposition_ids)):
        errors.append("duplicate proposition_id")
    if len(evidence_ids) != len(set(evidence_ids)):
        errors.append("duplicate evidence_id")
    pset, eset = set(proposition_ids), set(evidence_ids)
    for link in links:
        _required(link, ("case_id", "proposition_ids", "evidence_ids", "predicate_id"),
                  f"case link {link.get('case_id', '<unknown>')}", errors)
        if not set(link.get("proposition_ids", [])).issubset(pset):
            errors.append(f"case link {link.get('case_id')}: unresolved proposition reference")
        if not set(link.get("evidence_ids", [])).issubset(eset):
            errors.append(f"case link {link.get('case_id')}: unresolved evidence reference")
    return errors


def legal_gate_state(item: dict[str, Any]) -> str:
    """Conservative state derivation; never equates structure with legal approval."""
    source = item.get("source_object", {})
    period = item.get("operative_period", {})
    gates = (
        source.get("issuer_authentication") == "VERIFIED",
        bool(HEX64.fullmatch(str(source.get("sha256", "")))),
        not str(source.get("uri", "")).startswith("test://"),
        period.get("temporal_status") == "VERIFIED",
        item.get("applicability", {}).get("status") in ("APPLIES", "DOES_NOT_APPLY"),
        item.get("dependencies", {}).get("status") == "RESOLVED",
        item.get("exceptions", {}).get("status") in ("ASSESSED_NONE", "ASSESSED_PRESENT"),
        item.get("conflicts", {}).get("status") in ("RESOLVED", "NO_KNOWN_CONFLICT"),
        item.get("review", {}).get("status") == "APPROVED",
    )
    return "ELIGIBLE_FOR_SEPARATE_CASE_EVALUATION" if all(gates) else "UNRESOLVED_OR_NOT_APPROVED"


def factual_gate_state(item: dict[str, Any]) -> str:
    """Evidence-object readiness is not itself proof of the underlying fact."""
    gates = (
        item.get("authentication") == "VERIFIED",
        item.get("temporal_relevance") == "RELEVANT",
        item.get("contradiction_state") in ("NONE_IDENTIFIED", "RESOLVED"),
        item.get("review", {}).get("status") == "SUFFICIENT",
    )
    return "ELIGIBLE_FOR_SEPARATE_CASE_EVALUATION" if all(gates) else "UNRESOLVED_OR_NOT_SUFFICIENT"


def main() -> int:
    import sys
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        "docs/research/DUAL_GATE_OBJECT_TEST_FIXTURES_v1.json"
    )
    bundle = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_bundle(bundle)
    if errors:
        for error in errors:
            print("FAIL", error)
        print(f"RESULT=FAIL ERRORS={len(errors)}")
        return 1
    print("PASS structural schema and reference checks")
    for item in bundle.get("legal_propositions", []):
        print("LEGAL", item["proposition_id"], legal_gate_state(item))
    for item in bundle.get("evidence_objects", []):
        print("FACT", item["evidence_id"], factual_gate_state(item))
    print("NOTE=No legal conclusion, factual finding, or production authorisation is made.")
    print("RESULT=PASS STRUCTURE_ONLY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
