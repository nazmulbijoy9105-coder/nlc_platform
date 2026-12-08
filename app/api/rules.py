"""
app/api/rules.py — Legal Rules Router
NEUM LEX COUNSEL

AI Constitution Article 1: Only Super Admin may modify rules.
Every change creates an immutable legal_rule_versions snapshot.

Endpoints:
  GET   /rules                    List all ILRMF rules
  GET   /rules/{rule_id}          Get single rule with version history
  PATCH /rules/{rule_id}          Update a rule (SUPER_ADMIN only — creates version snapshot)
  GET   /rules/{rule_id}/history  Rule version history
  GET   /rules/black-overrides    List all BLACK override rules
  GET   /rules/summary            Aggregate stats per rule type / severity

Governance notes:
  - rule_id (e.g. "AGM-001") is immutable — cannot be changed after creation
  - score_impact cannot exceed the pre-set module maximum
  - Every update records changed_by, changed_at, change_reason
  - Rule engine picks up changes on next warm-up or cache refresh
"""



import structlog
import app.rule_engine.engine as engine_module
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import (
    get_current_user,
    get_db_for_user,
    get_catalog_db,
    require_roles,
)
from app.models.enums import SeverityLevel
from app.rule_engine.engine import (
    legal_score_is_released,
)
from app.models.user import User
from app.services.notification_service import ActivityService
from app.services.rules_service import RulesService

logger = structlog.get_logger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class RuleUpdateRequest(BaseModel):
    """
    Only the operational fields may be updated.
    rule_id, rule_type, and statutory_basis are immutable.
    """
    rule_name: str | None = Field(None, min_length=3, max_length=255)
    description: str | None = None
    default_severity: SeverityLevel | None = None
    score_impact: int | None = Field(None, ge=0, le=50)
    is_active: bool | None = None
    # Optimistic concurrency: the caller must edit the version it actually read.
    expected_version: str = Field(min_length=1, max_length=20)
    # Required for audit trail
    change_reason: str = Field(
        min_length=10,
        max_length=500,
        description="Mandatory: explain why this rule is being changed",
    )


class RuleResponse(BaseModel):
    rule_id: str
    rule_name: str
    rule_type: str
    statutory_basis: str
    description: str
    default_severity: str | None
    product_scoring_enabled: bool = Field(description="Whether this rule can contribute to customer score publication. True only when the rule is in the product catalogue and the global release switch plus complete RJSC source-verification allowlist pass; catalogue membership alone is insufficient.")
    score_impact: int
    revenue_tier: str
    is_black_override: bool
    is_active: bool
    verification_status: str = Field(description="Rule-specific primary-source verification and qualified legal-review status; PENDING means no trusted source-verification record exists. Authorised product-owner disposition is recorded separately; independent external-counsel sign-off is optional.")
    verified_at: str | None = Field(description="Independent legal/source verification timestamp; unavailable until a trusted verification record exists.")
    statutory_effective_date: str | None = Field(description="Authoritatively source-verified statutory effective date; omitted until source verification is recorded.")
    version: str
    created_at: str
    updated_at: str | None


class RuleVersionResponse(BaseModel):
    version_id: str
    rule_id: str
    version: str
    previous_severity: str | None
    new_severity: str | None
    previous_score_impact: int | None
    new_score_impact: int | None
    change_reason: str
    changed_by_id: str | None
    actor_type: str
    migration_revision: str | None
    changed_at: str


class RuleSummaryResponse(BaseModel):
    total_rules: int
    active_rules: int
    inactive_rules: int
    black_override_rules: int
    by_module: dict[str, int]
    by_severity: dict[str, int]
    total_max_deduction: int


class MessageResponse(BaseModel):
    message: str
    success: bool = True


# ---------------------------------------------------------------------------
# Serialiser
# ---------------------------------------------------------------------------

def _rule_to_response(rule) -> RuleResponse:
    scoring_catalogue_member = rule.rule_id in engine_module.PRODUCT_SCORING_RULE_IDS
    legally_verified = rule.rule_id in engine_module.VERIFIED_RULE_IDS
    product_scoring_enabled = (
        legal_score_is_released()
        and rule.rule_id in engine_module.SCORE_DEDUCTION_RULE_IDS
    )
    return RuleResponse(
        rule_id=rule.rule_id,
        rule_name=rule.rule_name,
        rule_type=str(rule.rule_type),
        statutory_basis=(
            rule.statutory_basis if scoring_catalogue_member
            else "Informational catalogue entry; no score deduction is applied."
        ),
        description=(
            rule.description if scoring_catalogue_member
            else "Informational catalogue entry only. No score deduction is applied."
        ),
        default_severity=(
            str(getattr(rule.default_severity, "value", rule.default_severity))
            if legally_verified
            and str(getattr(rule.default_severity, "value", rule.default_severity)).upper() != "NOT_EVALUATED"
            else None
        ),
        product_scoring_enabled=product_scoring_enabled,
        score_impact=(
            rule.score_impact
            if product_scoring_enabled
            else 0
        ),
        revenue_tier=str(rule.revenue_tier) if scoring_catalogue_member else "COMPLIANCE_PACKAGE",
        # Catalogue configuration remains visible while score publication is paused.
        # This field describes product policy, not independent legal verification.
        is_black_override=(
            product_scoring_enabled
            and scoring_catalogue_member
            and rule.rule_id in engine_module.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
        ),
        is_active=bool(rule.is_active),
        verification_status="VERIFIED" if legally_verified else "PENDING",
        # Owner attestation does not establish independent legal/source
        # verification. Do not expose legacy timestamps or dates as verified.
        verified_at=None,
        statutory_effective_date=None,
        version=rule.rule_version,
        created_at=rule.created_at.isoformat(),
        updated_at=rule.updated_at.isoformat() if rule.updated_at else None,
    )


# ---------------------------------------------------------------------------
# GET /rules — All rules
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=list[RuleResponse],
    summary="List all ILRMF legal rules",
    description="Returns public rule metadata, product-scoring eligibility, catalogue activation and independent legal/source review status. Product-owner release does not constitute independent legal verification; tenant and user data are not exposed.",
)
async def list_rules(
    rule_type: str | None = None,
    severity: SeverityLevel | None = None,
    is_active: bool | None = None,
    is_black_override: bool | None = None,
    db: AsyncSession = Depends(get_catalog_db),
):
    svc = RulesService(db)
    rules = await svc.get_all(
        rule_type=rule_type,
        severity=severity,
        is_active=is_active,
        is_black_override=is_black_override,
    )
    return [_rule_to_response(r) for r in rules]


# ---------------------------------------------------------------------------
# GET /rules/summary — Aggregate stats
# ---------------------------------------------------------------------------

@router.get(
    "/summary",
    response_model=RuleSummaryResponse,
    summary="Rule engine summary statistics",
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def get_rule_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = RulesService(db)
    rules = await svc.get_all()

    by_module: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    total_max_deduction = 0
    black_overrides = 0
    score_release_available = legal_score_is_released()
    active_count = 0

    for r in rules:
        # Module = prefix before first hyphen (AGM-001 → AGM)
        module = r.rule_id.split("-")[0]
        by_module[module] = by_module.get(module, 0) + 1
        by_severity[r.default_severity] = by_severity.get(r.default_severity, 0) + 1
        if r.is_active and r.rule_id in engine_module.PRODUCT_SCORING_RULE_IDS:
            active_count += 1
            if score_release_available:
                total_max_deduction += r.score_impact
        if (
            r.rule_id in engine_module.PRODUCT_SCORING_RULE_IDS
            and r.rule_id in engine_module.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
        ):
            black_overrides += 1

    return RuleSummaryResponse(
        total_rules=len(rules),
        active_rules=active_count,
        inactive_rules=len(rules) - active_count,
        black_override_rules=black_overrides,
        by_module=by_module,
        by_severity=by_severity,
        total_max_deduction=total_max_deduction,
    )


# ---------------------------------------------------------------------------
# GET /rules/black-overrides — BLACK override rules
# ---------------------------------------------------------------------------

@router.get(
    "/black-overrides",
    response_model=list[RuleResponse],
    summary="List all BLACK override rules",
    description="Returns BLACK override rules enabled by the product-owner authorization allowlist.",
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def get_black_overrides(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = RulesService(db)
    rules = await svc.get_all()
    return [
        _rule_to_response(rule)
        for rule in rules
        if rule.rule_id in engine_module.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS
        and rule.rule_id in engine_module.PRODUCT_SCORING_RULE_IDS
        and legal_score_is_released()
    ]


# ---------------------------------------------------------------------------
# GET /rules/{rule_id} — Single rule with history
# ---------------------------------------------------------------------------

@router.get(
    "/{rule_id}",
    response_model=RuleResponse,
    summary="Get a single rule by its rule_id",
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
)
async def get_rule(
    rule_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = RulesService(db)
    rule = await svc.get_by_rule_id(rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")
    return _rule_to_response(rule)


# ---------------------------------------------------------------------------
# PATCH /rules/{rule_id} — Update (SUPER_ADMIN only)
# ---------------------------------------------------------------------------

@router.patch(
    "/{rule_id}",
    response_model=RuleResponse,
    dependencies=[Depends(require_roles("SUPER_ADMIN"))],
    summary="Update a legal rule (Super Admin only — creates version snapshot)",
    description=(
        "AI Constitution Article 1: Only Super Admin may modify rules. "
        "Every update creates an immutable version record in legal_rule_versions. "
        "rule_id and statutory_basis are immutable."
    ),
)
async def update_rule(
    rule_id: str,
    body: RuleUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    # Super Admin rule maintenance is independent of customer score publication.
    # When product scoring is disabled, edits remain versioned/audited but cannot
    # affect customer-facing scores until the product owner re-enables release.
    svc = RulesService(db)
    activity = ActivityService(db)

    existing = await svc.get_by_rule_id(rule_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")

    # Validate BLACK override rules cannot have severity changed to non-BLACK
    update_data = body.model_dump(
        exclude={"change_reason", "expected_version"}, exclude_none=True
    )
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields provided for update.")

    if existing.is_black_override:
        new_severity = update_data.get("default_severity")
        if new_severity and new_severity != "BLACK":
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Rule '{rule_id}' is a BLACK override rule. "
                    f"Its severity cannot be changed to a non-BLACK value. "
                    f"Contact NLC legal technology team if this change is intentional."
                ),
            )

    try:
        updated_rule = await svc.update_rule(
            rule_id=rule_id,
            **update_data,
            change_reason=body.change_reason,
            changed_by=current_user.id,
            expected_version=body.expected_version,
        )
    except ValueError as exc:
        # Stale version or malformed version string: caller must reload and
        # explicitly reconcile; never silently overwrite a concurrent edit.
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    await activity.log(
        action="LEGAL_RULE_UPDATED",
        resource_type="legal_rule",
        resource_id=rule_id,
        description=(
            f"Rule '{rule_id}' updated by Super Admin. "
            f"Fields: {list(update_data.keys())}. "
            f"Reason: {body.change_reason}"
        ),
        ip_address=request.client.host if request.client else None,
        actor_user_id=current_user.id,
    )

    logger.warning(
        "legal_rule_updated",
        rule_id=rule_id,
        changed_by=str(current_user.id),
        fields=list(update_data.keys()),
        change_reason=body.change_reason,
    )

    # UPDATE/flush may leave server-generated timestamp columns expired.
    # Explicitly refresh while the AsyncSession is active so response
    # serialization cannot trigger an implicit async lazy load (MissingGreenlet).
    await db.refresh(updated_rule)
    response = _rule_to_response(updated_rule)
    return response


# ---------------------------------------------------------------------------
# GET /rules/{rule_id}/history — Version history
# ---------------------------------------------------------------------------

@router.get(
    "/{rule_id}/history",
    response_model=list[RuleVersionResponse],
    dependencies=[Depends(require_roles("ADMIN_STAFF", "SUPER_ADMIN"))],
    summary="Get the version history for a rule",
)
async def get_rule_history(
    rule_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_for_user),
):
    svc = RulesService(db)
    existing = await svc.get_by_rule_id(rule_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")

    versions = await svc.get_version_history(rule_id)
    responses: list[RuleVersionResponse] = []

    # History is returned newest first. Each snapshot stores the state BEFORE
    # its change; the next newer snapshot (or the current rule) supplies the
    # state AFTER that change.
    for index, version_record in enumerate(versions):
        previous = version_record.previous_definition or {}
        if index == 0:
            newer = {
                "default_severity": existing.default_severity,
                "score_impact": existing.score_impact,
            }
        else:
            newer = versions[index - 1].previous_definition or {}

        previous_severity = previous.get("default_severity")
        new_severity = newer.get("default_severity")
        previous_score_impact = previous.get("score_impact")
        new_score_impact = newer.get("score_impact")

        responses.append(
            RuleVersionResponse(
                version_id=str(version_record.id),
                rule_id=version_record.rule_id,
                version=version_record.version,
                previous_severity=(
                    str(getattr(previous_severity, "value", previous_severity))
                    if previous_severity is not None else None
                ),
                new_severity=(
                    str(getattr(new_severity, "value", new_severity))
                    if new_severity is not None else None
                ),
                previous_score_impact=previous_score_impact,
                new_score_impact=new_score_impact,
                change_reason=version_record.change_reason,
                changed_by_id=(
                    str(version_record.changed_by)
                    if version_record.changed_by is not None
                    else None
                ),
                actor_type=getattr(version_record, "actor_type", "USER"),
                migration_revision=getattr(version_record, "migration_revision", None),
                changed_at=version_record.changed_at.isoformat(),
            )
        )

    return responses
