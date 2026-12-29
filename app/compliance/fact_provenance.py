"""Trust provenance for company facts and uploaded compliance documents."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo
from enum import Enum
from typing import Any
from uuid import UUID


BANGLADESH_TZ = ZoneInfo("Asia/Dhaka")


def business_date_today() -> date:
    """Bangladesh statutory calendar date; persisted timestamps remain UTC."""
    return datetime.now(BANGLADESH_TZ).date()


class _StrEnum(str, Enum):
    def __str__(self) -> str:
        return str(self.value)


class FactTrustLevel(_StrEnum):
    USER_ASSERTED = "USER_ASSERTED"
    AUTHORIZED_DOCUMENT_BACKED = "AUTHORIZED_DOCUMENT_BACKED"
    AUTHORIZED_REFERENCE_BACKED = "AUTHORIZED_REFERENCE_BACKED"


class FactVerificationStatus(_StrEnum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


@dataclass(frozen=True)
class CompanyFact:
    """A fact value plus the provenance needed to explain downstream findings."""

    fact_key: str
    value: Any
    trust_level: FactTrustLevel
    asserted_by: str
    observed_on: date
    source_reference: str | None = None
    source_type: str | None = None
    source_date: date | None = None
    source_issuer: str | None = None
    document_id: str | None = None
    authorized_uploader_id: str | None = None
    uploaded_at: datetime | None = None
    verification_status: FactVerificationStatus = FactVerificationStatus.UNVERIFIED
    verified_by: str | None = None
    verified_at: datetime | None = None
    verification_note: str | None = None
    record_id: str | None = None

    def __post_init__(self) -> None:
        if not self.fact_key.strip() or not self.asserted_by.strip():
            raise ValueError("fact_key and asserted_by are required")
        if self.trust_level is FactTrustLevel.USER_ASSERTED:
            if any((self.document_id, self.authorized_uploader_id, self.uploaded_at)):
                raise ValueError("user-asserted facts cannot claim document provenance")
            if self.verification_status is FactVerificationStatus.VERIFIED:
                raise ValueError("user-asserted facts cannot be marked verified")
            if any((self.source_type, self.source_date, self.source_issuer)):
                if not all((self.source_reference, self.source_type, self.source_date, self.source_issuer)):
                    raise ValueError("structured source metadata requires type, reference, date and issuer")
        if self.trust_level is FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED:
            if not all((self.document_id, self.authorized_uploader_id,
                        self.uploaded_at, self.source_reference)):
                raise ValueError(
                    "authorized document-backed facts require document, authorized uploader, "
                    "upload timestamp and source reference"
                )
        if self.trust_level is FactTrustLevel.AUTHORIZED_REFERENCE_BACKED:
            if any((self.document_id, self.authorized_uploader_id, self.uploaded_at)):
                raise ValueError("reference-backed facts cannot claim a document upload")
            if not all((self.source_reference, self.source_type, self.source_date, self.source_issuer)):
                raise ValueError("authorized reference-backed facts require source type, reference, date and issuer")
            if self.verification_status is FactVerificationStatus.VERIFIED and not self.verified_by:
                raise ValueError("verified reference-backed facts require an independent verifier")
        if self.verification_status is FactVerificationStatus.VERIFIED:
            if not self.verified_by or self.verified_at is None:
                raise ValueError("verified facts require verifier identity and timestamp")
            if self.trust_level not in {
                FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
                FactTrustLevel.AUTHORIZED_REFERENCE_BACKED,
            }:
                raise ValueError("verified facts require an authorized document or source-reference trust level")
        elif self.verified_by or self.verified_at:
            raise ValueError("verification metadata is only valid for VERIFIED facts")

    @property
    def is_verified_document_fact(self) -> bool:
        return (
            self.trust_level is FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED
            and self.verification_status is FactVerificationStatus.VERIFIED
        )

    @property
    def is_verified_authoritative_fact(self) -> bool:
        return (
            self.trust_level in {
                FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
                FactTrustLevel.AUTHORIZED_REFERENCE_BACKED,
            }
            and self.verification_status is FactVerificationStatus.VERIFIED
        )

    @property
    def finding_disclosure(self) -> str:
        if self.trust_level is FactTrustLevel.USER_ASSERTED:
            if self.source_reference:
                return "Based on user-asserted, user-reported information and a structured source reference; not independently verified."
            return "Based on user-asserted information; not independently verified."
        if self.trust_level is FactTrustLevel.AUTHORIZED_REFERENCE_BACKED:
            if self.verification_status is FactVerificationStatus.VERIFIED:
                return "Based on a structured official/source reference checked by the recorded verifier; no document upload was required."
            if self.verification_status is FactVerificationStatus.REJECTED:
                return "The structured source reference was reviewed and rejected; this fact is unverified."
            if self.verification_status is FactVerificationStatus.SUPERSEDED:
                return "The structured source-reference fact was superseded; use the current fact record."
            return "Based on a structured source reference that has not yet been verified."
        if self.verification_status is FactVerificationStatus.VERIFIED:
            return "Based on an authorized document checked by the recorded verifier."
        if self.verification_status is FactVerificationStatus.REJECTED:
            return "Supporting document was reviewed and rejected; this fact is unverified."
        if self.verification_status is FactVerificationStatus.SUPERSEDED:
            return "Supporting document was superseded; use the current fact record."
        return "Based on an authorized upload that has not yet been verified."


# NLC internal evidence freshness policy (calendar days from observed_on).
# These are conservative product controls, not statutory filing deadlines.
FACT_MAX_AGE_DAYS: dict[str, int] = {
    "current_director_count": 30,
    "is_private_subsidiary_of_public_company": 90,
    "member_count": 30,
    "company_operating": 30,
    "name_change_pending": 30,
    "object_clause_change_pending": 30,
    "aoa_alteration_pending": 30,
    "register_of_members_maintained": 90,
    "register_of_directors_maintained": 90,
    "register_of_charges_maintained": 90,
    "minutes_book_agm_maintained": 90,
    "minutes_book_board_maintained": 90,
    "register_location": 90,
    "trade_license_obtained": 90,
    "trade_license_expiry": 365,
    "annual_return_filed": 365,
    "annual_return_content_complete": 365,
    # Court orders remain operative until changed; refresh their status check every 30 days.
    "agm_court_order_evidence": 30,
}


INTERNAL_PROFILE_FACT_KEYS = frozenset({
    "verified_fact_keys",
    "verified_fact_context",
    "catalogue_binding_required",
    "catalogue_rule_versions",
    "catalogue_rule_active",
    "catalogue_rule_bases",
})


def is_internal_profile_fact_key(fact_key: str) -> bool:
    """Identify reviewer/system trust metadata that is never a user company fact."""
    key = fact_key.strip()
    if key in INTERNAL_PROFILE_FACT_KEYS or key.startswith("catalogue_"):
        return True
    # Reviewer identity/timestamp fields are always server-managed, even if an
    # old workpack accidentally lists them as candidate inputs.
    if key.endswith(("_verified_at", "_verified_by", "_evidence_reference")):
        return True
    # These legacy/profile-wide flags are server trust controls, not
    # independently assertable company facts. Keep them blocked even where an
    # older candidate workpack happens to list them as inputs.
    if key in {
        "moa_aoa_verified",
        "moa_aoa_evidence_ref",
        "first_auditor_appointment_verified",
        "agm_history_verified",
        "annual_return_filing_status_verified",
        "directors_verified",
        "subsidiary_status_verified",
        "section150_applicability_verified",
        "labour_license_status_verified",
        "event_verified",
        "filing_status_verified",
    }:
        return True
    # Form XII status/evidence are typed, rule-specific company assertions.
    # They remain USER_ASSERTED/UNVERIFIED in the fact ledger and cannot
    # establish independent verification or scoring eligibility by themselves.
    if key in {"form_xii_status_verified", "form_xii_evidence_ref"}:
        return False
    if key.endswith(("_verified", "_evidence_ref")):
        # Other rule-specific status/evidence assertions may be recorded only
        # when explicitly declared as canonical rule inputs. CompanyFactService
        # stores them as USER_ASSERTED/UNVERIFIED; this does not confer trust.
        try:
            from canonical_architecture.legal_rule_metadata import LEGAL_RULE_METADATA_REGISTRY
            return not any(
                key in {item.key for item in rule.fact_inputs}
                for rule in LEGAL_RULE_METADATA_REGISTRY.values()
            )
        except (ImportError, RuntimeError):
            return True
    return False


FACT_NO_EXPIRY_KEYS = frozenset({
    # Immutable identifiers / dates. Other historical events require a recent
    # evidence observation (default 365 days) so newer events cannot be missed.
    "incorporation_date",
    "company_registration_number",
    "tin_obtained",
    "agm_court_order_lawyer_decision",
})


COURT_ORDER_HOLD_FACT_KEYS = frozenset({
    "agm_court_order_evidence",
    "agm_court_order_lawyer_decision",
})


def _fact_status(value: Any) -> str:
    return str(getattr(value, "value", value))


def resolve_current_fact_versions(facts: Any) -> tuple[list[Any], list[Any]]:
    """Resolve one current fact per key while preserving verified court-order holds.

    An unverified/rejected successor is retained as an unresolved candidate but
    cannot erase a previously verified court-order fact. The verified ancestor
    remains the effective hold until a successor is independently verified.
    Ambiguous chains fail closed for every fact key.
    """
    grouped: dict[str, list[Any]] = {}
    for fact in facts:
        grouped.setdefault(str(fact.fact_key), []).append(fact)

    current: list[Any] = []
    pending_successors: list[Any] = []
    for fact_key, rows in grouped.items():
        by_id = {row.id: row for row in rows}
        superseded_ids = {
            row.supersedes_fact_id
            for row in rows
            if getattr(row, "supersedes_fact_id", None) is not None
        }
        tips = [row for row in rows if row.id not in superseded_ids]
        if len(tips) != 1:
            raise ValueError(
                f"Company fact version chain for {fact_key} is ambiguous; evaluation is withheld."
            )
        tip = tips[0]
        tip_status = _fact_status(getattr(tip, "verification_status", "UNVERIFIED"))

        if fact_key in COURT_ORDER_HOLD_FACT_KEYS and tip_status != "VERIFIED":
            ancestor_id = getattr(tip, "supersedes_fact_id", None)
            verified_ancestor = None
            visited: set[Any] = set()
            while ancestor_id is not None and ancestor_id not in visited:
                visited.add(ancestor_id)
                ancestor = by_id.get(ancestor_id)
                if ancestor is None:
                    break
                ancestor_status = _fact_status(
                    getattr(ancestor, "verification_status", "UNVERIFIED")
                )
                trust_level = _fact_status(getattr(ancestor, "trust_level", ""))
                has_verification = bool(
                    getattr(ancestor, "verified_by", None)
                    and getattr(ancestor, "verified_at", None)
                )
                if (
                    ancestor_status in {"VERIFIED", "SUPERSEDED"}
                    and trust_level in {
                        "AUTHORIZED_DOCUMENT_BACKED",
                        "AUTHORIZED_REFERENCE_BACKED",
                    }
                    and has_verification
                ):
                    verified_ancestor = ancestor
                    break
                ancestor_id = getattr(ancestor, "supersedes_fact_id", None)

            if verified_ancestor is not None:
                # The persisted row remains SUPERSEDED for immutable history.
                # Mark only this in-memory evaluation object as the effective
                # verified hold so downstream gates do not discard it.
                setattr(verified_ancestor, "effective_verification_status", "VERIFIED")
                setattr(verified_ancestor, "preserved_verified_hold", True)
                current.append(verified_ancestor)
                pending_successors.append(tip)
                continue

        if tip_status not in {"REJECTED", "SUPERSEDED"}:
            current.append(tip)

    return current, pending_successors


def fact_freshness_max_age_days(fact_key: str) -> int | None:
    """Return NLC's maximum age; unknown facts default to 365 days, not infinity."""
    if fact_key in FACT_NO_EXPIRY_KEYS:
        return None
    return FACT_MAX_AGE_DAYS.get(fact_key, 365)


def fact_freshness_status(fact_key: str, observed_on: date, as_of: date) -> str:
    """Classify whether a verified document fact is current enough for scoring."""
    if not isinstance(observed_on, date) or observed_on > as_of:
        return "FUTURE_DATED"
    max_age = fact_freshness_max_age_days(fact_key)
    if max_age is None:
        return "NOT_TIME_LIMITED"
    return "FRESH" if (as_of - observed_on).days <= max_age else "STALE"


def verified_authoritative_fact_keys(facts: Any, *, as_of: date) -> frozenset[str]:
    """Only fresh, independently verified document- or source-reference-backed facts authorize scoring."""
    keys: set[str] = set()
    for fact in facts:
        trust_level = getattr(fact.trust_level, "value", fact.trust_level)
        effective_status = getattr(
            fact, "effective_verification_status", fact.verification_status
        )
        verification_status = getattr(effective_status, "value", effective_status)
        if (
            not is_internal_profile_fact_key(fact.fact_key)
            and trust_level in {
                FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED.value,
                FactTrustLevel.AUTHORIZED_REFERENCE_BACKED.value,
            }
            and verification_status == FactVerificationStatus.VERIFIED.value
            and fact_freshness_status(fact.fact_key, fact.observed_on, as_of)
            in {"FRESH", "NOT_TIME_LIMITED"}
        ):
            keys.add(fact.fact_key)
    return frozenset(keys)


def verified_document_fact_keys(facts: Any, *, as_of: date) -> frozenset[str]:
    """Backward-compatible alias for verified_authoritative_fact_keys."""
    return verified_authoritative_fact_keys(facts, as_of=as_of)


def _json_safe_fact_value(value: Any) -> Any:
    # bool subclasses int; preserve the JSON boolean type before any numeric
    # handling so False is never serialized as 0 or a truthy string.
    if isinstance(value, bool):
        return value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _json_safe_fact_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe_fact_value(item) for item in value]
    return value


def fact_provenance_payload(fact: CompanyFact) -> dict[str, Any]:
    """JSON-safe provenance copied into immutable finding/evaluation snapshots."""
    return {
        "fact_id": fact.record_id,
        "fact_key": fact.fact_key,
        "fact_value": _json_safe_fact_value(fact.value),
        "trust_level": fact.trust_level.value,
        "asserted_by": fact.asserted_by,
        "observed_on": fact.observed_on.isoformat(),
        "source_reference": fact.source_reference,
        "source_type": fact.source_type,
        "source_date": fact.source_date.isoformat() if fact.source_date else None,
        "source_issuer": fact.source_issuer,
        "document_id": fact.document_id,
        "authorized_uploader_id": fact.authorized_uploader_id,
        "uploaded_at": fact.uploaded_at.isoformat() if fact.uploaded_at else None,
        "verification_status": fact.verification_status.value,
        "verified_by": fact.verified_by,
        "verified_at": fact.verified_at.isoformat() if fact.verified_at else None,
        "verification_note": fact.verification_note,
        "finding_disclosure": fact.finding_disclosure,
        "disclosure": fact.finding_disclosure,
    }


def coerce_company_profile_fact_value(fact_key: str, value: Any) -> Any:
    """Validate JSON fact values against the declared scalar CompanyProfile field type."""
    from typing import get_args, get_origin, get_type_hints

    from app.rule_engine import CompanyProfile

    annotation = get_type_hints(CompanyProfile).get(fact_key)
    if annotation is None:
        raise ValueError(f"Unsupported CompanyProfile fact key: {fact_key}")
    candidates = get_args(annotation) or (annotation,)
    is_dict_value = get_origin(annotation) is dict or any(
        get_origin(candidate) is dict for candidate in candidates
    )
    if is_dict_value:
        if not isinstance(value, dict):
            raise ValueError(f"Company fact {fact_key} must be an object.")
        try:
            if fact_key == "agm_court_order_evidence":
                from app.compliance.agm_court_order import AgmCourtOrderEvidence
                AgmCourtOrderEvidence.from_mapping(value)
            elif fact_key == "agm_court_order_lawyer_decision":
                from app.compliance.agm_court_order import AgmLawyerDecision
                AgmLawyerDecision.from_mapping(value)
            else:
                raise ValueError(f"Structured fact {fact_key} has no typed validator.")
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid {fact_key}: {exc}") from exc
        return value
    if value is None:
        if type(None) in candidates:
            return None
        raise ValueError(f"Company fact {fact_key} cannot be null.")
    if datetime in candidates and isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Company fact {fact_key} must be an ISO datetime.") from exc
    if date in candidates and isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Company fact {fact_key} must be an ISO date.") from exc
    if bool in candidates and not isinstance(value, bool):
        if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
            return value.strip().lower() == "true"
        raise ValueError(f"Company fact {fact_key} must be a boolean.")
    if int in candidates and isinstance(value, bool):
        raise ValueError(f"Company fact {fact_key} must be an integer.")
    if int in candidates and not isinstance(value, int):
        if isinstance(value, float) and not value.is_integer():
            raise ValueError(f"Company fact {fact_key} must be an integer.")
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Company fact {fact_key} must be an integer.") from exc
    if float in candidates and not isinstance(value, (int, float)):
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Company fact {fact_key} must be numeric.") from exc
    if str in candidates and not isinstance(value, str):
        raise ValueError(f"Company fact {fact_key} must be a string.")
    return value


def resolve_company_fact_tips(rows: Any, *, profile_field_names: set[str] | None = None) -> dict[str, Any]:
    """Resolve version chains consistently for compliance and rescue evaluation."""
    grouped: dict[str, list[Any]] = {}
    for row in rows:
        grouped.setdefault(row.fact_key, []).append(row)
    resolved: dict[str, Any] = {}
    for fact_key, versions in grouped.items():
        superseded_ids = {
            item.supersedes_fact_id
            for item in versions if item.supersedes_fact_id is not None
        }
        tips = [item for item in versions if item.id not in superseded_ids]
        if len(tips) != 1:
            if (
                fact_key == "agm_court_order_evidence"
                or profile_field_names is None
                or fact_key in profile_field_names
            ):
                raise ValueError(
                    f"Company fact version chain for {fact_key} is ambiguous; reconciliation is required."
                )
            continue
        selected = tips[0]
        # A pending successor cannot remove a still-verified court-order hold.
        if fact_key == "agm_court_order_evidence" and selected.verification_status != "VERIFIED":
            by_id = {item.id: item for item in versions}
            cursor = selected
            visited: set[Any] = set()
            while cursor.supersedes_fact_id is not None and cursor.supersedes_fact_id not in visited:
                visited.add(cursor.supersedes_fact_id)
                ancestor = by_id.get(cursor.supersedes_fact_id)
                if ancestor is None:
                    break
                if ancestor.verification_status == "VERIFIED":
                    selected = ancestor
                    break
                cursor = ancestor
        if selected.verification_status not in {"REJECTED", "SUPERSEDED"}:
            resolved[fact_key] = selected
    return resolved
