"""Read-only loaders for the current 85-rule source and evidence workpacks.

The JSON inventories are research snapshots, not legal approval. The operating
interval register is the current amendment/source ledger; the fact/evidence
workpack is the candidate information inventory. Both are parity-checked
against the live statutory registry by legal_rule_metadata.py.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
WORKPACK_PATH = ROOT / "docs" / "legal" / "85_rule_source_and_evidence_workpack_v1.json"
INTERVAL_REGISTER_PATH = ROOT / "docs" / "legal" / "85_rule_operating_interval_register_v1.json"


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot load required legal metadata source: {path}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"Legal metadata source must be a JSON object: {path}")
    return value


WORKPACK = _load(WORKPACK_PATH)
INTERVAL_REGISTER = _load(INTERVAL_REGISTER_PATH)
WORKPACK_RULES = {item["rule_id"]: item for item in WORKPACK.get("rules", [])}
INTERVAL_RULES = {item["rule_id"]: item for item in INTERVAL_REGISTER.get("rules", [])}


@dataclass(frozen=True)
class PrimarySourceRecord:
    source_id: str
    instrument_title: str
    official_uri: str | None
    issuer: str
    publication_date: str | None
    effective_from: str | None
    effective_to: str | None
    authentication_status: str
    artifact_sha256: str | None
    limitations: tuple[str, ...]


PRIMARY_SOURCE_CATALOGUE: dict[str, PrimarySourceRecord] = {
    item["source_id"]: PrimarySourceRecord(
        source_id=item["source_id"],
        instrument_title=item.get("instrument", ""),
        official_uri=(
            item.get("issuer_official_url")
            or item.get("official_consolidated_text_url")
            or item.get("gazette_pdf_url")
        ),
        issuer=item.get("issuer", ""),
        publication_date=item.get("publication_date"),
        effective_from=item.get("effective_from"),
        effective_to=item.get("effective_to"),
        authentication_status=item.get("document_authentication_status", "NOT_REVIEWED"),
        artifact_sha256=item.get("artifact_sha256"),
        limitations=tuple(item.get("limitations", [])),
    )
    for item in INTERVAL_REGISTER.get("located_primary_record_anchors", [])
}


def source_records_for_rule(rule_id: str) -> tuple[PrimarySourceRecord, ...]:
    rule = INTERVAL_RULES[rule_id]
    source_ids: list[str] = []
    primary_id = (rule.get("primary_instrument") or {}).get("official_primary_record_id")
    if primary_id:
        source_ids.append(primary_id)
    for candidate in rule.get("amendment_candidates", []):
        source_id = candidate.get("primary_record_id")
        if source_id:
            source_ids.append(source_id)
    return tuple(
        PRIMARY_SOURCE_CATALOGUE[source_id]
        for source_id in dict.fromkeys(source_ids)
        if source_id in PRIMARY_SOURCE_CATALOGUE
    )


def source_revisions_for_rule(rule_id: str) -> tuple[dict[str, Any], ...]:
    """Return the full dated candidate amendment chain, including superseded items."""
    return tuple(INTERVAL_RULES[rule_id].get("amendment_candidates", []))


def interval_rule_for(rule_id: str) -> dict[str, Any]:
    return cast(dict[str, Any], INTERVAL_RULES[rule_id])


def workpack_rule_for(rule_id: str) -> dict[str, Any]:
    return cast(dict[str, Any], WORKPACK_RULES[rule_id])
