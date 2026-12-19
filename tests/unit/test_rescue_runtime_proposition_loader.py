from contextlib import asynccontextmanager
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api import rescue
from app.models import database
from app.rule_engine import deadline_repository, deadlines, engine
from app.services import compliance_service, legal_proposition_runtime


@pytest.fixture
def direct_rescue(monkeypatch):
    company_id = uuid4()
    dhaka_date = date(2026, 12, 16)
    observed_on = date(2026, 12, 15)
    clock = Mock(return_value=dhaka_date)
    monkeypatch.setattr(rescue, "business_date_today", clock)
    fact = SimpleNamespace(
        id=uuid4(), supersedes_fact_id=None, fact_key="has_share_capital", fact_value=True,
        document_id=None, source_reference=None, source_type=None, source_date=None,
        source_issuer=None, trust_level="UNVERIFIED", observed_on=observed_on,
        verification_status="PENDING", verified_by=None, verified_at=None,
        to_fact_record=lambda: SimpleNamespace(finding_disclosure=None),
    )
    facts = SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [fact]))
    db = SimpleNamespace(execute=AsyncMock(side_effect=[None, facts, SimpleNamespace(all=list)]))
    company = SimpleNamespace(
        get_by_id_or_404=AsyncMock(),
        build_company_profile=AsyncMock(return_value={"company_id": str(company_id), "company_name": "Test"}),
    )
    plan_service = SimpleNamespace(get_active_plan=AsyncMock(return_value=None), generate_rescue_plan=AsyncMock())
    monkeypatch.setattr(rescue, "CompanyService", lambda session: company)
    monkeypatch.setattr(rescue, "RescueService", lambda session: plan_service)
    monkeypatch.setattr(rescue, "ActivityService", Mock())
    monkeypatch.setattr(rescue, "_assert_rescue_entitlement", AsyncMock())
    monkeypatch.setattr(compliance_service, "_catalogue_identity_conflicts", lambda rows: {})
    monkeypatch.setattr(compliance_service, "_reconcile_engine_output_identity_conflicts", Mock())
    verified = Mock(return_value=frozenset())
    freshness = Mock(return_value="CURRENT")
    monkeypatch.setattr(rescue, "verified_document_fact_keys", verified)
    monkeypatch.setattr(rescue, "fact_freshness_status", freshness)

    startup = (deadlines.DeadlineDefinition(
        "AGM-001", "Test form", "Test event", None, "Test section",
        "https://example.test/", "DISABLED", "startup",
    ),)
    # A successful empty snapshot must still mask the old process snapshot.
    monkeypatch.setattr(deadlines, "_ACTIVE_DEFINITIONS", startup)
    catalogue = object()
    events = []

    @asynccontextmanager
    async def catalogue_session():
        events.append("open")
        try:
            yield catalogue
        finally:
            events.append("close")

    async def sign(session):
        assert session is catalogue
        events.append("sign")

    async def load(session, *, as_of, install):
        assert session is catalogue
        assert as_of == dhaka_date
        assert install is False
        events.append("load")
        return ()

    approved_registry = {"sentinel": object()}
    reviewers = frozenset({"reviewer"})
    load_approvals = AsyncMock(return_value=(approved_registry, reviewers))
    evaluate = Mock(return_value=SimpleNamespace(rescue_sequence=[]))
    build_engine = Mock(return_value=SimpleNamespace(evaluate=evaluate))
    load_deadlines = AsyncMock(side_effect=load)
    sign_catalogue = AsyncMock(side_effect=sign)
    monkeypatch.setattr(database, "AsyncSessionLocal", catalogue_session)
    monkeypatch.setattr(database, "set_catalog_context", sign_catalogue)
    monkeypatch.setattr(deadline_repository, "load_deadline_registry", load_deadlines)
    monkeypatch.setattr(legal_proposition_runtime, "load_runtime_legal_propositions", load_approvals)
    monkeypatch.setattr(engine, "NLCRuleEngine", build_engine)

    async def run():
        await rescue.create_rescue_plan(
            rescue.RescuePlanCreateRequest(company_id=company_id), Mock(), Mock(), db,
        )

    return SimpleNamespace(
        run=run, db=db, company_id=company_id, company=company, plan_service=plan_service,
        dhaka_date=dhaka_date, clock=clock, fact=fact, verified=verified, freshness=freshness,
        startup=startup, events=events, load_deadlines=load_deadlines, sign_catalogue=sign_catalogue,
        load_approvals=load_approvals, approved_registry=approved_registry, reviewers=reviewers,
        evaluate=evaluate, build_engine=build_engine,
    )


@pytest.mark.asyncio
async def test_direct_rescue_binds_the_signed_snapshot_and_one_business_date(direct_rescue):
    case = direct_rescue

    def evaluate(profile, *, today):
        assert profile.legal_proposition_registry is case.approved_registry
        assert profile.qualified_legal_reviewer_ids == case.reviewers
        assert profile.catalogue_binding_required is True
        assert today == case.dhaka_date
        assert deadlines.active_deadline_table_hash() == deadlines.deadline_table_hash(())
        assert case.events == ["open", "sign", "load", "close"]
        return SimpleNamespace(rescue_sequence=[])

    case.evaluate.side_effect = evaluate
    with pytest.raises(HTTPException) as error:
        await case.run()

    assert error.value.status_code == 422
    case.clock.assert_called_once_with()
    case.company.build_company_profile.assert_awaited_once_with(
        case.company_id, refresh=True, as_of_date=case.dhaka_date,
    )
    assert case.verified.call_args == call([case.fact], as_of=case.dhaka_date)
    case.freshness.assert_called_once_with(case.fact.fact_key, case.fact.observed_on, case.dhaka_date)
    case.load_approvals.assert_awaited_once_with(case.db)
    case.build_engine.assert_called_once_with(today=case.dhaka_date)
    assert deadlines.active_deadline_table_hash() == deadlines.deadline_table_hash(case.startup)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["sign_catalogue", "load_deadlines"])
async def test_direct_rescue_withholds_evaluation_if_snapshot_is_unavailable(direct_rescue, failure):
    case = direct_rescue
    getattr(case, failure).side_effect = RuntimeError("catalogue unavailable")

    with pytest.raises(HTTPException) as error:
        await case.run()

    assert error.value.status_code == 503
    assert case.events[-1] == "close"
    if failure == "sign_catalogue":
        case.load_deadlines.assert_not_awaited()
    case.load_approvals.assert_not_awaited()
    case.build_engine.assert_not_called()
    case.plan_service.generate_rescue_plan.assert_not_awaited()
    assert deadlines.active_deadline_table_hash() == deadlines.deadline_table_hash(case.startup)


@pytest.mark.asyncio
async def test_direct_rescue_keeps_candidate_only_propositions_if_lock_is_unavailable(direct_rescue):
    from canonical_architecture.legal_proposition import QUALIFIED_LEGAL_PROPOSITION_REGISTRY

    case = direct_rescue
    case.load_approvals.side_effect = RuntimeError("proposition lock unavailable")

    with pytest.raises(HTTPException) as error:
        await case.run()

    assert error.value.status_code == 422
    evaluated_profile = case.evaluate.call_args.args[0]
    assert evaluated_profile.legal_proposition_registry is QUALIFIED_LEGAL_PROPOSITION_REGISTRY
    assert evaluated_profile.qualified_legal_reviewer_ids == frozenset()
    case.plan_service.generate_rescue_plan.assert_not_awaited()
