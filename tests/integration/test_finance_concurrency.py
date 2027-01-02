"""Real PostgreSQL multi-session race tests for finance invariants.

These tests intentionally use committed, uniquely identified fixtures and independent
connections. The CI integration job provisions a disposable nlc_test database; rows
from the approval test include append-only ledger evidence and are not deleted.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models.company import Company, CompanyUserAccess
from app.models.database import set_admin_context, set_rls_context
from app.models.enums import CompanyStatus, RiskBand, UserRole
from app.models.finance import (
    ClientSubscription,
    Invoice,
    Payment,
    PaymentAllocation,
    PaymentLedgerEvent,
    PaymentSubmission,
)
from app.models.subscription import SubscriptionPlan, SubscriptionPlanPrice
from app.models.user import User
from app.services.finance_service import FinanceConflictError, FinanceService
from app.services.subscription_service import SubscriptionService


async def _committed_finance_fixture(test_engine, *, with_submission: bool):
    """Create and commit a unique tenant, reviewer, issued invoice and optional claim."""
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    company_id = uuid.uuid4()
    user_id = uuid.uuid4()

    async with sessions() as session:
        company = Company(
            id=company_id,
            company_name=f"Concurrent Finance {company_id.hex[:8]} Ltd",
            registration_number=f"CF-{company_id.hex[:12].upper()}",
            incorporation_date=date(2023, 1, 1),
            registered_address="Test address, Dhaka, Bangladesh",
            company_type="PRIVATE_LIMITED",
            member_count=5,
            financial_year_end=date(2025, 12, 31),
            current_compliance_score=85,
            current_risk_band=RiskBand.GREEN,
            company_status=CompanyStatus.ACTIVE,
            is_active=True,
            is_dormant=False,
            is_fdi_registered=False,
        )
        user = User(
            id=user_id,
            email=f"concurrent-{user_id.hex}@nlctest.com",
            full_name="Concurrent Finance Test",
            password_hash="!test-only-no-login",
            role=UserRole.ADMIN_STAFF,
            is_active=True,
            totp_enabled=False,
        )
        # Bootstrap fixtures under the signed service principal. A newly
        # created company has no membership row yet, so a tenant principal
        # cannot legitimately INSERT it through companies_tenant_insert.
        # Switch to the actor's signed UUID only after trusted fixture setup;
        # all finance operations below then run under the normal RLS identity.
        access = CompanyUserAccess(
            company_id=company_id,
            user_id=user_id,
            can_edit=True,
            can_view_financials=True,
            is_active=True,
            granted_by=user_id,
        )
        await set_admin_context(session)
        session.add_all([user, company, access])
        await session.flush()
        await set_rls_context(session, str(user_id))

        service = FinanceService(session)
        invoice = await service.create_invoice(
            company_id=company_id,
            engagement_id=None,
            lines=[{
                "description": "Concurrent finance integrity test",
                "quantity": "1",
                "unit_price_bdt": Decimal("100.00"),
            }],
            tax_bdt=Decimal("0.00"),
            due_at=None,
            notes="Automated integration test",
            actor_id=user_id,
        )
        invoice = await service.issue_invoice(invoice.id)
        invoice_id = invoice.id

        submission_id = None
        if with_submission:
            submission = await service.submit_offline_payment(
                company_id=company_id,
                invoice_id=invoice_id,
                submitted_by=user_id,
                method="CASH",
                amount_bdt=Decimal("100.00"),
                payer_reference=None,
                paid_at=None,
                evidence_document_id=None,
            )
            submission_id = submission.id

        await session.commit()

    return sessions, company_id, user_id, invoice_id, submission_id


@pytest.mark.asyncio
async def test_concurrent_pending_submissions_cannot_overbook_invoice(test_engine):
    """Two independent transactions racing for 60 on a 100 invoice: exactly one wins."""
    sessions, company_id, user_id, invoice_id, _ = await _committed_finance_fixture(
        test_engine, with_submission=False
    )
    start = asyncio.Barrier(2)

    async def submit_once():
        async with sessions() as session:
            await set_rls_context(session, str(user_id))
            await start.wait()
            try:
                submission = await FinanceService(session).submit_offline_payment(
                    company_id=company_id,
                    invoice_id=invoice_id,
                    submitted_by=user_id,
                    method="CASH",
                    amount_bdt=Decimal("60.00"),
                    payer_reference=None,
                    paid_at=None,
                    evidence_document_id=None,
                )
                await session.commit()
                return ("accepted", submission.id)
            except FinanceConflictError:
                await session.rollback()
                return ("rejected", None)

    outcomes = await asyncio.gather(submit_once(), submit_once())
    assert sorted(result for result, _ in outcomes) == ["accepted", "rejected"]

    async with sessions() as verify:
        await set_rls_context(verify, str(user_id))
        accepted = await verify.execute(
            select(func.count(PaymentSubmission.id)).where(
                PaymentSubmission.invoice_id == invoice_id,
                PaymentSubmission.status == "PENDING_REVIEW",
            )
        )
        reserved = await verify.execute(
            select(func.coalesce(func.sum(PaymentSubmission.amount_bdt), 0)).where(
                PaymentSubmission.invoice_id == invoice_id,
                PaymentSubmission.status == "PENDING_REVIEW",
            )
        )
        assert accepted.scalar_one() == 1
        assert reserved.scalar_one() == Decimal("60.00")


@pytest.mark.asyncio
async def test_concurrent_approval_posts_one_payment_and_one_allocation(test_engine):
    """Two independent reviewers racing to approve one claim must return one receipt."""
    sessions, company_id, user_id, invoice_id, submission_id = (
        await _committed_finance_fixture(test_engine, with_submission=True)
    )
    assert submission_id is not None
    start = asyncio.Barrier(2)

    async def approve_once():
        async with sessions() as session:
            await set_rls_context(session, str(user_id))
            await start.wait()
            payment = await FinanceService(session).approve_offline_payment(
                submission_id=submission_id,
                reviewer_id=user_id,
                review_note="Concurrent approval regression test",
                cheque_cleared_at=None,
            )
            payment_id = payment.id
            await session.commit()
            return payment_id

    payment_ids = await asyncio.gather(approve_once(), approve_once())
    assert payment_ids[0] == payment_ids[1]

    async with sessions() as verify:
        await set_rls_context(verify, str(user_id))
        payments = await verify.execute(
            select(func.count(Payment.id)).where(
                Payment.source_submission_id == submission_id
            )
        )
        allocations = await verify.execute(
            select(func.count(PaymentAllocation.id)).where(
                PaymentAllocation.invoice_id == invoice_id
            )
        )
        verified_events = await verify.execute(
            select(func.count(PaymentLedgerEvent.id)).where(
                PaymentLedgerEvent.submission_id == submission_id,
                PaymentLedgerEvent.event_type == "PAYMENT_VERIFIED",
            )
        )
        invoice = await verify.get(Invoice, invoice_id)
        assert payments.scalar_one() == 1
        assert allocations.scalar_one() == 1
        assert verified_events.scalar_one() == 1
        assert invoice is not None
        assert invoice.paid_bdt == Decimal("100.00")
        assert invoice.balance_bdt == Decimal("0.00")
        assert invoice.status == "PAID"



async def _committed_active_subscription(
    test_engine,
    *,
    grace_days: int = 0,
    cancel_at_period_end: bool = False,
):
    """Create a real PostgreSQL subscription, issue its invoice and settle it."""
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    company_id = uuid.uuid4()
    client_user_id = uuid.uuid4()
    finance_user_id = uuid.uuid4()
    plan_code = f"PG{uuid.uuid4().hex[:10].upper()}"

    async with sessions() as session:
        company = Company(
            id=company_id,
            company_name=f"Subscription Lifecycle {company_id.hex[:8]} Ltd",
            registration_number=f"SL-{company_id.hex[:12].upper()}",
            incorporation_date=date(2023, 1, 1),
            registered_address="Test address, Dhaka, Bangladesh",
            company_type="PRIVATE_LIMITED",
            member_count=5,
            financial_year_end=date(2025, 12, 31),
            current_compliance_score=85,
            current_risk_band=RiskBand.GREEN,
            company_status=CompanyStatus.ACTIVE,
            is_active=True,
            is_dormant=False,
            is_fdi_registered=False,
        )
        client_user = User(
            id=client_user_id,
            email=f"subscription-client-{client_user_id.hex}@nlctest.com",
            full_name="Subscription Client Director Test",
            password_hash="!test-only-no-login",
            role=UserRole.CLIENT_DIRECTOR,
            is_active=True,
            totp_enabled=False,
        )
        finance_user = User(
            id=finance_user_id,
            email=f"subscription-finance-{finance_user_id.hex}@nlctest.com",
            full_name="Subscription Finance Test",
            password_hash="!test-only-no-login",
            role=UserRole.ADMIN_STAFF,
            is_active=True,
            totp_enabled=False,
        )
        access = CompanyUserAccess(
            company_id=company_id,
            user_id=client_user_id,
            can_edit=True,
            can_view_financials=True,
            is_active=True,
            granted_by=finance_user_id,
        )
        # Trusted test fixture bootstrap: tenant RLS must not be bypassed by
        # the runtime finance identity before the company and membership exist.
        await set_admin_context(session)
        session.add_all([company, client_user, finance_user, access])
        await session.flush()
        await set_rls_context(session, str(finance_user_id))
        subscriptions = SubscriptionService(session)
        await subscriptions.upsert_plan(
            plan_code=plan_code,
            plan_name="PostgreSQL lifecycle integration",
            description="Disposable integration-test plan",
            grace_days=grace_days,
            is_active=True,
            prices=[{
                "billing_interval": "MONTHLY",
                "amount_bdt": Decimal("100.00"),
                "tax_bdt": Decimal("0.00"),
                "tax_policy_reference": "CI integration fixture tax reference",
            }],
            features=[{"feature_code": "compliance_package"}],
            actor_id=finance_user_id,
        )

        await set_rls_context(session, str(client_user_id))
        visible_plan = await session.execute(
            select(SubscriptionPlan.plan_code).where(
                SubscriptionPlan.plan_code == plan_code,
                SubscriptionPlan.is_active.is_(True),
            )
        )
        visible_price = await session.execute(
            select(SubscriptionPlanPrice.plan_code).where(
                SubscriptionPlanPrice.plan_code == plan_code,
                SubscriptionPlanPrice.billing_interval == "MONTHLY",
                SubscriptionPlanPrice.is_active.is_(True),
            )
        )
        assert visible_plan.scalar_one_or_none() == plan_code
        assert visible_price.scalar_one_or_none() == plan_code
        subscription = await subscriptions.request_subscription(
            company_id=company_id,
            plan_code=plan_code,
            billing_interval="MONTHLY",
            actor_id=client_user_id,
        )

        await set_rls_context(session, str(finance_user_id))
        invoice = await subscriptions.issue_invoice(
            subscription_id=subscription.id,
            actor_id=finance_user_id,
        )

        await set_rls_context(session, str(client_user_id))
        claim = await FinanceService(session).submit_offline_payment(
            company_id=company_id,
            invoice_id=invoice.id,
            submitted_by=client_user_id,
            method="CASH",
            amount_bdt=Decimal("100.00"),
            payer_reference=None,
            paid_at=None,
            evidence_document_id=None,
        )

        await set_rls_context(session, str(finance_user_id))
        await FinanceService(session).approve_offline_payment(
            submission_id=claim.id,
            reviewer_id=finance_user_id,
            review_note="PostgreSQL subscription activation integration test",
            cheque_cleared_at=None,
        )
        # The deferred payment ledger trigger binds the reviewer to the signed
        # principal active at approval. Commit this actor's transaction before
        # switching to the client actor for a separate cancellation request.
        await session.commit()

        if cancel_at_period_end:
            await set_rls_context(session, str(client_user_id))
            subscription = await subscriptions.request_cancel_at_period_end(
                company_id=company_id,
                subscription_id=subscription.id,
                actor_id=client_user_id,
            )
        subscription_id = subscription.id
        await session.commit()

    return sessions, company_id, client_user_id, finance_user_id, subscription_id


@pytest.mark.asyncio
async def test_postgres_period_end_cancellation_is_processed_once(test_engine):
    """A paid recurring term scheduled for cancellation ends as CANCELLED in PostgreSQL."""
    sessions, company_id, client_user_id, finance_user_id, subscription_id = await _committed_active_subscription(
        test_engine, cancel_at_period_end=True
    )

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        past = datetime.now(UTC) - timedelta(days=2)
        await session.execute(
            update(ClientSubscription)
            .where(ClientSubscription.id == subscription_id)
            .values(ends_at=past, renews_at=past, grace_ends_at=past)
        )
        await session.commit()

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        counts = await SubscriptionService(session).process_due_subscriptions(actor_id=finance_user_id)
        await session.commit()
        await set_rls_context(session, str(client_user_id))
        # SET LOCAL identity is transaction-scoped; restore it before the read.
        await set_rls_context(session, str(finance_user_id))
        subscription = await session.get(ClientSubscription, subscription_id)
        assert counts == {"past_due": 0, "expired": 0, "cancelled": 1}
        assert subscription is not None
        assert subscription.company_id == company_id
        assert subscription.status == "CANCELLED"

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        counts = await SubscriptionService(session).process_due_subscriptions(actor_id=finance_user_id)
        assert counts == {"past_due": 0, "expired": 0, "cancelled": 0}


@pytest.mark.asyncio
async def test_postgres_subscription_grace_period_then_expiry(test_engine):
    """A paid term enters PAST_DUE during grace, then EXPIRED after grace ends."""
    sessions, _, client_user_id, finance_user_id, subscription_id = await _committed_active_subscription(
        test_engine, grace_days=5
    )

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        past = datetime.now(UTC) - timedelta(days=2)
        await session.execute(
            update(ClientSubscription)
            .where(ClientSubscription.id == subscription_id)
            .values(ends_at=past, renews_at=past, grace_ends_at=datetime.now(UTC) + timedelta(days=2))
        )
        await session.commit()

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        counts = await SubscriptionService(session).process_due_subscriptions(actor_id=finance_user_id)
        await session.commit()
        await set_rls_context(session, str(client_user_id))
        # SET LOCAL identity is transaction-scoped; restore it before the read.
        await set_rls_context(session, str(finance_user_id))
        subscription = await session.get(ClientSubscription, subscription_id)
        assert counts == {"past_due": 1, "expired": 0, "cancelled": 0}
        assert subscription is not None and subscription.status == "PAST_DUE"

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        await session.execute(
            update(ClientSubscription)
            .where(ClientSubscription.id == subscription_id)
            .values(grace_ends_at=datetime.now(UTC) - timedelta(days=1))
        )
        await session.commit()

    async with sessions() as session:
        await set_rls_context(session, str(finance_user_id))
        counts = await SubscriptionService(session).process_due_subscriptions(actor_id=finance_user_id)
        await session.commit()
        await set_rls_context(session, str(client_user_id))
        # SET LOCAL identity is transaction-scoped; restore it before the read.
        await set_rls_context(session, str(finance_user_id))
        subscription = await session.get(ClientSubscription, subscription_id)
        assert counts == {"past_due": 0, "expired": 1, "cancelled": 0}
        assert subscription is not None and subscription.status == "EXPIRED"
