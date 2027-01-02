"""Negative database tests for invoice/allocation financial integrity."""
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.models.company import Company
from app.models.database import _rls_signature, set_rls_context
from app.models.enums import CompanyStatus, RiskBand, UserRole
from app.models.user import User
from app.models.finance import Payment, PaymentAllocation, PaymentSubmission
from app.services.finance_service import FinanceConflictError, FinanceService


async def _issued_invoice(db, company, actor):
    service = FinanceService(db)
    invoice = await service.create_invoice(
        company_id=company.id,
        engagement_id=None,
        lines=[{
            "description": "Annual compliance retainer",
            "quantity": "1",
            "unit_price_bdt": "100.00",
        }],
        tax_bdt=Decimal("0.00"),
        due_at=None,
        notes=None,
        actor_id=actor.id,
    )
    return await service.issue_invoice(invoice.id)


@pytest.mark.asyncio
async def test_database_rejects_invoice_paid_balance_without_allocations(db, db_company, db_user):
    await set_rls_context(db, str(db_user.id))
    invoice = await _issued_invoice(db, db_company, db_user)

    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            invoice.paid_bdt = Decimal("10.00")
            invoice.balance_bdt = Decimal("90.00")
            await db.flush()


@pytest.mark.asyncio
async def test_database_rejects_allocations_above_verified_payment_amount(db, db_company, db_user):
    await set_rls_context(db, str(db_user.id))
    invoice = await _issued_invoice(db, db_company, db_user)
    now = datetime.now(UTC)
    payment = Payment(
        company_id=db_company.id,
        payment_number=f"PAY-TEST-{invoice.id.hex[:12]}",
        method="CASH",
        channel="OFFLINE",
        amount_bdt=Decimal("50.00"),
        currency="BDT",
        status="SETTLED",
        received_at=now,
        verified_by=db_user.id,
        verified_at=now,
        created_by=db_user.id,
    )
    db.add(payment)
    await db.flush()

    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            db.add(PaymentAllocation(
                company_id=db_company.id,
                payment_id=payment.id,
                invoice_id=invoice.id,
                amount_bdt=Decimal("60.00"),
                currency="BDT",
                created_by=db_user.id,
            ))
            await db.flush()


@pytest.mark.asyncio
async def test_service_rejects_pending_submissions_that_overbook_invoice(db, db_company, db_user):
    await set_rls_context(db, str(db_user.id))
    invoice = await _issued_invoice(db, db_company, db_user)
    service = FinanceService(db)

    await service.submit_offline_payment(
        company_id=db_company.id,
        invoice_id=invoice.id,
        submitted_by=db_user.id,
        method="CASH",
        amount_bdt=Decimal("60.00"),
        payer_reference=None,
        paid_at=None,
        evidence_document_id=None,
    )
    with pytest.raises(FinanceConflictError, match="already reserve"):
        await service.submit_offline_payment(
            company_id=db_company.id,
            invoice_id=invoice.id,
            submitted_by=db_user.id,
            method="CASH",
            amount_bdt=Decimal("50.00"),
            payer_reference=None,
            paid_at=None,
            evidence_document_id=None,
        )


@pytest.mark.asyncio
async def test_database_rejects_pending_submission_overbooking(db, db_company, db_user):
    await set_rls_context(db, str(db_user.id))
    invoice = await _issued_invoice(db, db_company, db_user)
    service = FinanceService(db)
    await service.submit_offline_payment(
        company_id=db_company.id,
        invoice_id=invoice.id,
        submitted_by=db_user.id,
        method="CASH",
        amount_bdt=Decimal("60.00"),
        payer_reference=None,
        paid_at=None,
        evidence_document_id=None,
    )

    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            db.add(PaymentSubmission(
                company_id=db_company.id,
                invoice_id=invoice.id,
                submitted_by=db_user.id,
                method="CASH",
                amount_bdt=Decimal("50.00"),
                currency="BDT",
                status="PENDING_REVIEW",
            ))
            await db.flush()


@pytest.mark.asyncio
async def test_rejected_manual_payment_reference_cannot_be_reused(db, db_company, db_user):
    """A rejected claim does not make a real manual payment reference reusable."""
    from decimal import Decimal

    from app.services.finance_service import FinanceConflictError, FinanceService

    await set_rls_context(db, str(db_user.id))
    service = FinanceService(db)
    invoice = await _issued_invoice(db, db_company, db_user)
    reference = f"TXN-{invoice.id.hex[:16].upper()}"

    submission = await service.submit_offline_payment(
        company_id=db_company.id,
        invoice_id=invoice.id,
        submitted_by=db_user.id,
        method="BANK_TRANSFER",
        amount_bdt=Decimal("25.00"),
        payer_reference=reference,
        paid_at=None,
        evidence_document_id=None,
    )
    await service.reject_offline_payment(
        submission_id=submission.id,
        reviewer_id=db_user.id,
        reason="Reference evidence did not match the claimed amount",
    )

    with pytest.raises(FinanceConflictError, match="already been submitted"):
        await service.submit_offline_payment(
            company_id=db_company.id,
            invoice_id=invoice.id,
            submitted_by=db_user.id,
            method="BANK_TRANSFER",
            amount_bdt=Decimal("25.00"),
            payer_reference=reference,
            paid_at=None,
            evidence_document_id=None,
        )

@pytest.mark.asyncio
async def test_database_rejects_allocation_without_invoice_balance_reconciliation(
    db, db_company, db_user
):
    """An allocation cannot commit unless invoice paid/balance totals also change."""
    await set_rls_context(db, str(db_user.id))
    invoice = await _issued_invoice(db, db_company, db_user)
    now = datetime.now(UTC)
    payment = Payment(
        company_id=db_company.id,
        payment_number=f"PAY-TEST-{invoice.id.hex[:12]}",
        method="CASH",
        channel="OFFLINE",
        amount_bdt=Decimal("25.00"),
        currency="BDT",
        status="SETTLED",
        received_at=now,
        verified_by=db_user.id,
        verified_at=now,
        created_by=db_user.id,
    )
    db.add(payment)
    await db.flush()

    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            db.add(PaymentAllocation(
                company_id=db_company.id,
                payment_id=payment.id,
                invoice_id=invoice.id,
                amount_bdt=Decimal("25.00"),
                currency="BDT",
                created_by=db_user.id,
            ))
            await db.flush()
            await db.execute(
                text(
                    "SET CONSTRAINTS payment_allocations_invoice_reconciliation IMMEDIATE"
                )
            )

@pytest.mark.parametrize("mutation", ["UPDATE", "DELETE"])
@pytest.mark.asyncio
async def test_allocation_append_only_trigger_rejects_owner_mutation(migration_db, mutation):
    """Exercise migration 0073's trigger as the actual table owner."""
    company_id, actor_id = uuid.uuid4(), uuid.uuid4()
    company = Company(
        id=company_id, company_name=f"Finance Owner {company_id.hex[:8]} Ltd",
        registration_number=f"FOWN-{company_id.hex[:12].upper()}",
        incorporation_date=date(2023, 1, 1),
        registered_address="Test address, Dhaka, Bangladesh",
        company_type="PRIVATE_LIMITED", member_count=5,
        financial_year_end=date(2025, 12, 31), current_compliance_score=85,
        current_risk_band=RiskBand.GREEN, company_status=CompanyStatus.ACTIVE,
        is_active=True, is_dormant=False, is_fdi_registered=False,
    )
    actor = User(
        id=actor_id, email=f"finance-owner-{actor_id.hex}@nlctest.com",
        full_name="Finance Owner Trigger Test", password_hash="!test-no-login",
        role=UserRole.ADMIN_STAFF, is_active=True, totp_enabled=False,
    )
    migration_db.add_all([company, actor])
    await migration_db.flush()
    # Set the signed actor GUCs without switching away from nlc_migration_owner.
    await migration_db.execute(text(
        "SELECT set_config('app.current_user_id', :uid, true), "
        "set_config('app.current_user_signature', :signature, true)"
    ), {"uid": str(actor_id), "signature": _rls_signature(str(actor_id))})
    invoice = await _issued_invoice(migration_db, company, actor)
    db.add(allocation)
    # Persist the allocation before changing invoice totals: the immediate
    # invoice guard validates against the currently posted allocation rows.
    await db.flush()
    invoice.paid_bdt = Decimal("25.00")
    invoice.balance_bdt = Decimal("75.00")
    invoice.status = "PARTIALLY_PAID"
    await db.flush()
    await db.execute(text(
        "SET CONSTRAINTS payment_allocations_invoice_reconciliation IMMEDIATE"
    ))
    await db.execute(text(
        "SET CONSTRAINTS payment_allocations_invoice_reconciliation DEFERRED"
    ))

    with pytest.raises(DBAPIError) as exc_info:
        async with db.begin_nested():
            if mutation == "UPDATE":
                await db.execute(
                    text("""
                        UPDATE public.payment_allocations
                           SET amount_bdt = 20.00
                         WHERE payment_id = :payment_id
                           AND invoice_id = :invoice_id
                    """),
                    {"payment_id": payment.id, "invoice_id": invoice.id},
                )
            else:
                await db.execute(
                    text("""
                        DELETE FROM public.payment_allocations
                         WHERE payment_id = :payment_id
                           AND invoice_id = :invoice_id
                    """),
                    {"payment_id": payment.id, "invoice_id": invoice.id},
                )
            await db.execute(text(
                "SET CONSTRAINTS payment_allocations_invoice_reconciliation IMMEDIATE"
            ))
    # The runtime role has no UPDATE/DELETE privilege, so PostgreSQL rejects
    # the statement at the ACL boundary (42501) before any row trigger runs.
    # Migration 0073 separately protects owner-level SQL with its BEFORE trigger.
    assert getattr(exc_info.value.orig, "sqlstate", None) == "42501"

@pytest.mark.parametrize("mutation", ["UPDATE", "DELETE"])
@pytest.mark.asyncio
async def test_allocation_append_only_trigger_rejects_owner_mutation(
    migration_owner_db, migration_owner_company, migration_owner_user, mutation
):
    """Exercise migration 0073's trigger as the actual non-login table owner."""
    db = migration_owner_db
    db_company = migration_owner_company
    db_user = migration_owner_user
    invoice = await _issued_invoice(db, db_company, db_user)
    now = datetime.now(UTC)
    payment = Payment(
        company_id=company_id, payment_number=f"PAY-OWNER-TEST-{invoice.id.hex[:12]}",
        method="CASH", channel="OFFLINE", amount_bdt=Decimal("25.00"),
        currency="BDT", status="SETTLED", received_at=now,
        verified_by=actor_id, verified_at=now, created_by=actor_id,
    )
    migration_db.add(payment)
    await migration_db.flush()
    allocation = PaymentAllocation(
        company_id=company_id, payment_id=payment.id, invoice_id=invoice.id,
        amount_bdt=Decimal("25.00"), currency="BDT", created_by=actor_id,
    )
    migration_db.add(allocation)
    await migration_db.flush()
    invoice.paid_bdt = Decimal("25.00")
    invoice.balance_bdt = Decimal("75.00")
    invoice.status = "PARTIALLY_PAID"
    await migration_db.flush()

    ownership = (await migration_db.execute(text("""
    # migration_owner_db starts with SET LOCAL ROLE nlc_migration_owner.
    # Do not attempt to elevate from nlc_app_role: that is intentionally denied.
    ownership = (await db.execute(text("""
        SELECT current_user = pg_get_userbyid(c.relowner)
          FROM pg_class c WHERE c.oid = 'public.payment_allocations'::regclass
    """))).scalar_one()
    assert ownership, "test connection must be the payment_allocations migration owner"

    with pytest.raises(DBAPIError) as exc_info:
        async with migration_db.begin_nested():
            if mutation == "UPDATE":
                await migration_db.execute(text("""
                    UPDATE public.payment_allocations SET amount_bdt=20.00 WHERE id=:id
                """), {"id": allocation.id})
            else:
                await migration_db.execute(text("""
                    DELETE FROM public.payment_allocations WHERE id=:id
                """), {"id": allocation.id})
    assert getattr(exc_info.value.orig, "sqlstate", None) == "55000"
    assert "append-only" in str(exc_info.value.orig).lower()
