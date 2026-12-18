"""
NEUM LEX COUNSEL — People Service
app/services/people_service.py

Directors, Shareholders, and Share Transfers.
All scoring-input changes invalidate the cached score and publish a domain event.
AI Constitution Article 2: NID/passport data encrypted at application layer.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy import select, update

from app.models.company import Company
from app.models.enums import DirectorStatus, TransferStatus
from app.models.people import Director, Shareholder, ShareTransfer
from app.services.base import BaseService
from app.services.domain_events import DomainEventType, publish_domain_event
from app.services.score_invalidation import invalidate_company_score

if TYPE_CHECKING:
    import uuid

async def _invalidate_private_company_classification(db, company_id) -> None:
    """A shareholder or transfer change invalidates the reviewed member-count basis."""
    await db.execute(
        update(Company)
        .where(Company.id == company_id)
        .values(
            private_company_share_transfer_restriction_verified=False,
            private_company_share_transfer_restriction_evidence_ref=None,
            private_company_public_invitation_prohibition_verified=False,
            private_company_public_invitation_prohibition_evidence_ref=None,
            private_company_member_limit_verified=False,
            private_company_member_count=None,
            private_company_member_limit_evidence_ref=None,
            private_company_employee_exclusion_verified=False,
            private_company_joint_holders_counted_once_verified=False,
            private_company_opc_exclusion_verified=False,
            private_company_opc_exclusion_evidence_ref=None,
            private_company_formation_minimum_verified=False,
            private_company_classification_verified_at=None,
            private_company_classification_verified_by=None,
        )
    )


# ═══════════════════════════════════════════════════════════════════════
# DIRECTOR SERVICE
# ═══════════════════════════════════════════════════════════════════════

class DirectorService(BaseService[Director]):
    model = Director

    async def appoint_director(
        self,
        company_id: uuid.UUID,
        *,
        full_name: str,
        appointment_date: date,
        father_name: str | None = None,
        nid_number: str | None = None,
        passport_number: str | None = None,
        nationality: str = "Bangladeshi",
        address: str | None = None,
        is_managing_director: bool = False,
        is_chairman: bool = False,
        shares_held: int = 0,
        appointment_filed_date: date | None = None,
        appointment_date_verified: bool = False,
        appointment_date_evidence_ref: str | None = None,
        appointment_date_verified_by: uuid.UUID | None = None,
        form_xii_filed: bool | None = None,
        form_xii_filed_date: date | None = None,
        form_xii_evidence_ref: str | None = None,
        form_xii_verified_by: uuid.UUID | None = None,
        consent_filed: bool | None = None,
        consent_filed_date: date | None = None,
        consent_evidence_ref: str | None = None,
        consent_verified_by: uuid.UUID | None = None,
    ) -> Director:
        """Record appointment facts; statutory timing is evaluated only by the deadline registry."""
        if appointment_date_verified and (
            not appointment_date_evidence_ref or appointment_date_verified_by is None
        ):
            raise ValueError(
                "verified appointment dates require a fact-evidence reference and reviewer identity"
            )
        form_xii_verified = form_xii_filed is not None
        if form_xii_verified and (
            not form_xii_evidence_ref or form_xii_verified_by is None
            or (form_xii_filed and form_xii_filed_date is None)
            or (not form_xii_filed and form_xii_filed_date is not None)
        ):
            raise ValueError(
                "verified Form XII status requires filing evidence and reviewer identity"
            )
        consent_status_verified = consent_filed is not None
        if consent_status_verified and (
            not consent_evidence_ref or consent_verified_by is None
        ):
            raise ValueError(
                "verified director consent status requires evidence and reviewer identity"
            )

        now = datetime.now(timezone.utc)
        director = await self.create(
            company_id=company_id,
            full_name=full_name,
            father_name=father_name,
            nid_number=nid_number,
            passport_number=passport_number,
            nationality=nationality,
            address=address,
            appointment_date=appointment_date,
            appointment_date_verified=appointment_date_verified,
            appointment_date_evidence_ref=(
                appointment_date_evidence_ref if appointment_date_verified else None
            ),
            appointment_date_verified_at=now if appointment_date_verified else None,
            appointment_date_verified_by=(
                appointment_date_verified_by if appointment_date_verified else None
            ),
            appointment_filed_date=appointment_filed_date,
            # Legacy delay fields are deliberately neutral. The source-linked
            # deadline registry, not a service-level 14-day constant, evaluates lateness.
            appointment_filing_delayed=False,
            appointment_delay_days=0,
            form_xii_filed=form_xii_filed if form_xii_verified else None,
            form_xii_filed_date=form_xii_filed_date if form_xii_verified else None,
            form_xii_status_verified=form_xii_verified,
            form_xii_evidence_ref=form_xii_evidence_ref if form_xii_verified else None,
            form_xii_verified_at=now if form_xii_verified else None,
            form_xii_verified_by=form_xii_verified_by if form_xii_verified else None,
            consent_filed=consent_filed if consent_status_verified else None,
            consent_filed_date=consent_filed_date if consent_status_verified else None,
            consent_verified=consent_status_verified,
            consent_evidence_ref=consent_evidence_ref if consent_status_verified else None,
            consent_verified_at=now if consent_status_verified else None,
            consent_verified_by=consent_verified_by if consent_status_verified else None,
            director_status=DirectorStatus.ACTIVE,
            shares_held=shares_held,
            is_managing_director=is_managing_director,
            is_chairman=is_chairman,
        )
        await self.db.flush()
        await invalidate_company_score(self.db, company_id)
        await publish_domain_event(
            self.db, company_id=company_id,
            event_type=DomainEventType.DIRECTOR_CHANGED,
            aggregate_type="director", aggregate_id=director.id,
            payload={
                "change": "appointed",
                "director_status": "ACTIVE",
                "appointment_date": appointment_date.isoformat(),
                "appointment_date_verified": appointment_date_verified,
                "appointment_date_evidence_ref": (
                    appointment_date_evidence_ref if appointment_date_verified else None
                ),
                "form_xii_status_verified": form_xii_verified,
                "consent_status_verified": consent_status_verified,
            },
        )
        return director

    async def record_departure(
        self,
        director_id: uuid.UUID,
        *,
        departure_type: DirectorStatus,
        departure_date: date,
        departure_filed_date: date | None = None,
        departure_date_verified: bool = False,
        departure_date_evidence_ref: str | None = None,
        departure_date_verified_by: uuid.UUID | None = None,
        form_xii_filed: bool | None = None,
        form_xii_filed_date: date | None = None,
        form_xii_evidence_ref: str | None = None,
        form_xii_verified_by: uuid.UUID | None = None,
        consent_filed: bool | None = None,
        consent_filed_date: date | None = None,
        consent_evidence_ref: str | None = None,
        consent_verified_by: uuid.UUID | None = None,
    ) -> Director | None:
        """Record departure facts without inferring statutory delay or continuing liability."""
        director = await self.get_by_id(director_id)
        if not director:
            return None
        if departure_date_verified and (
            not departure_date_evidence_ref or departure_date_verified_by is None
        ):
            raise ValueError(
                "verified departure dates require a fact-evidence reference and reviewer identity"
            )
        form_xii_verified = form_xii_filed is not None
        if form_xii_verified and (
            not form_xii_evidence_ref or form_xii_verified_by is None
            or (form_xii_filed and form_xii_filed_date is None)
            or (not form_xii_filed and form_xii_filed_date is not None)
        ):
            raise ValueError(
                "verified Form XII status requires filing evidence and reviewer identity"
            )
        consent_status_verified = consent_filed is not None
        if consent_status_verified and (
            not consent_evidence_ref or consent_verified_by is None
        ):
            raise ValueError(
                "verified director consent status requires evidence and reviewer identity"
            )

        now = datetime.now(timezone.utc)
        updated = await self.update_instance(
            director,
            director_status=departure_type,
            departure_date=departure_date,
            departure_date_verified=departure_date_verified,
            departure_date_evidence_ref=(
                departure_date_evidence_ref if departure_date_verified else None
            ),
            departure_date_verified_at=now if departure_date_verified else None,
            departure_date_verified_by=(
                departure_date_verified_by if departure_date_verified else None
            ),
            departure_filed_date=departure_filed_date,
            departure_filing_delayed=False,
            departure_delay_days=0,
            form_xii_filed=form_xii_filed if form_xii_verified else None,
            form_xii_filed_date=form_xii_filed_date if form_xii_verified else None,
            form_xii_status_verified=form_xii_verified,
            form_xii_evidence_ref=form_xii_evidence_ref if form_xii_verified else None,
            form_xii_verified_at=now if form_xii_verified else None,
            form_xii_verified_by=form_xii_verified_by if form_xii_verified else None,
            consent_filed=consent_filed if consent_status_verified else None,
            consent_filed_date=consent_filed_date if consent_status_verified else None,
            consent_verified=consent_status_verified,
            consent_evidence_ref=consent_evidence_ref if consent_status_verified else None,
            consent_verified_at=now if consent_status_verified else None,
            consent_verified_by=consent_verified_by if consent_status_verified else None,
        )
        await self.db.flush()
        await invalidate_company_score(self.db, updated.company_id)
        await publish_domain_event(
            self.db, company_id=updated.company_id,
            event_type=DomainEventType.DIRECTOR_CHANGED,
            aggregate_type="director", aggregate_id=updated.id,
            payload={
                "change": "departed",
                "director_status": departure_type.value,
                "departure_date": departure_date.isoformat(),
                "departure_date_verified": departure_date_verified,
                "departure_date_evidence_ref": (
                    departure_date_evidence_ref if departure_date_verified else None
                ),
                "form_xii_status_verified": form_xii_verified,
                "consent_status_verified": consent_status_verified,
            },
        )
        return updated

    async def get_active_directors(self, company_id: uuid.UUID) -> list[Director]:
        """Get all active directors for a company."""
        result = await self.db.execute(
            select(Director).where(
                Director.company_id == company_id,
                Director.director_status == DirectorStatus.ACTIVE,
            )
        )
        return list(result.scalars().all())

    async def get_all_for_company(self, company_id: uuid.UUID) -> list[Director]:
        """Get all directors (active and departed) for a company."""
        result = await self.db.execute(
            select(Director)
            .where(Director.company_id == company_id)
            .order_by(Director.appointment_date.desc())
        )
        return list(result.scalars().all())

    async def get_departed_still_liable(self, company_id: uuid.UUID) -> list[Director]:
        """
        Get directors who departed but are still shown as active with RJSC.
        DIR-004: Personal liability risk for these directors.
        """
        result = await self.db.execute(
            select(Director).where(
                Director.company_id == company_id,
                Director.departed_still_liable,
            )
        )
        return list(result.scalars().all())


# ═══════════════════════════════════════════════════════════════════════
# SHAREHOLDER SERVICE
# ═══════════════════════════════════════════════════════════════════════

class ShareholderService(BaseService[Shareholder]):
    model = Shareholder

    async def add_shareholder(
        self,
        company_id: uuid.UUID,
        *,
        shareholder_name: str,
        shares_held: int,
        share_class: str = "ORDINARY",
        shareholder_type: str = "INDIVIDUAL",
        nid_or_reg_number: str | None = None,
        nationality: str = "Bangladeshi",
        address: str | None = None,
        effective_date: date | None = None,
        percentage_holding: float | None = None,
        share_certificate_issued: bool = False,
        certificate_issue_date: date | None = None,
        change_filed_with_rjsc: bool = False,
        rjsc_filing_date: date | None = None,
    ) -> Shareholder:
        """
        Add a new shareholder record.
        REG-002: Certificate delay calculated automatically.
        """
        cert_delay = 0
        if effective_date and not share_certificate_issued:
            deadline = effective_date + timedelta(days=60)  # 2 months
            if date.today() > deadline:
                cert_delay = (date.today() - deadline).days

        shareholder = await self.create(
            company_id=company_id,
            shareholder_name=shareholder_name,
            shares_held=shares_held,
            share_class=share_class,
            shareholder_type=shareholder_type,
            nid_or_reg_number=nid_or_reg_number,
            nationality=nationality,
            address=address,
            effective_date=effective_date,
            percentage_holding=percentage_holding,
            share_certificate_issued=share_certificate_issued,
            certificate_issue_date=certificate_issue_date,
            certificate_delay_days=cert_delay,
            change_filed_with_rjsc=change_filed_with_rjsc,
            rjsc_filing_date=rjsc_filing_date,
        )
        await self.db.flush()
        await _invalidate_private_company_classification(self.db, company_id)
        await invalidate_company_score(self.db, company_id)
        await publish_domain_event(
            self.db, company_id=company_id,
            event_type=DomainEventType.SHAREHOLDER_CHANGED,
            aggregate_type="shareholder", aggregate_id=shareholder.id,
            payload={
                "change": "added",
                "shares_held": shares_held,
                "share_class": share_class,
                "effective_date": effective_date.isoformat() if effective_date else None,
            },
        )
        return shareholder

    async def get_for_company(self, company_id: uuid.UUID) -> list[Shareholder]:
        """Get all shareholders for a company."""
        result = await self.db.execute(
            select(Shareholder)
            .where(Shareholder.company_id == company_id)
            .order_by(Shareholder.shares_held.desc())
        )
        return list(result.scalars().all())

    async def update_holding(
        self,
        shareholder_id: uuid.UUID,
        new_shares: int,
        percentage: float | None = None,
    ) -> Shareholder | None:
        """Update a shareholder's shares held after a transfer."""
        sh = await self.get_by_id(shareholder_id)
        if not sh:
            return None
        updated = await self.update_instance(
            sh,
            shares_held=new_shares,
            percentage_holding=percentage,
        )
        await self.db.flush()
        await _invalidate_private_company_classification(self.db, updated.company_id)
        await invalidate_company_score(self.db, updated.company_id)
        await publish_domain_event(
            self.db, company_id=updated.company_id,
            event_type=DomainEventType.SHAREHOLDER_CHANGED,
            aggregate_type="shareholder", aggregate_id=updated.id,
            payload={"change": "holding_updated", "shares_held": new_shares},
        )
        return updated


# ═══════════════════════════════════════════════════════════════════════
# SHARE TRANSFER SERVICE
# ═══════════════════════════════════════════════════════════════════════

class ShareTransferService(BaseService[ShareTransfer]):
    model = ShareTransfer

    async def record_transfer(
        self,
        company_id: uuid.UUID,
        *,
        transferor_name: str,
        transferee_name: str,
        shares_transferred: int,
        transfer_date: date,
        consideration_bdt: float | None = None,
        has_transfer_instrument: bool | None = None,
        stamp_duty_paid: bool | None = None,
        stamp_duty_amount_bdt: float | None = None,
        board_approval_obtained: bool | None = None,
        board_approval_date: date | None = None,
        register_updated: bool | None = None,
        register_update_date: date | None = None,
        aoa_restriction_violated: bool = False,
        transferor_shareholder_id: uuid.UUID | None = None,
        transferee_shareholder_id: uuid.UUID | None = None,
    ) -> ShareTransfer:
        """
        Record a share transfer. Auto-detects irregularities.
        TR-001 through TR-006 irregularities flagged here for rule engine.
        """
        irregularities = []
        if has_transfer_instrument is False:
            irregularities.append("TR-001: No transfer instrument")
        if stamp_duty_paid is False:
            irregularities.append("TR-002: Stamp duty not paid")
        if board_approval_obtained is False:
            irregularities.append("TR-003: No board approval")
        if register_updated is False:
            irregularities.append("TR-004: Register not updated")
        if aoa_restriction_violated:
            irregularities.append("TR-005: AoA restriction violated — BLACK override")

        is_irregular = len(irregularities) > 0
        transfer_status = (
            TransferStatus.IRREGULAR if is_irregular else TransferStatus.COMPLETE
        )
        if any(
            value is None
            for value in (
                has_transfer_instrument,
                stamp_duty_paid,
                board_approval_obtained,
                register_updated,
            )
        ) and not is_irregular:
            transfer_status = TransferStatus.PENDING_REVIEW
        if aoa_restriction_violated:
            transfer_status = TransferStatus.VOID

        transfer = await self.create(
            company_id=company_id,
            transferor_name=transferor_name,
            transferee_name=transferee_name,
            transferor_shareholder_id=transferor_shareholder_id,
            transferee_shareholder_id=transferee_shareholder_id,
            shares_transferred=shares_transferred,
            transfer_date=transfer_date,
            consideration_bdt=consideration_bdt,
            transfer_status=transfer_status,
            has_transfer_instrument=has_transfer_instrument,
            stamp_duty_paid=stamp_duty_paid,
            stamp_duty_amount_bdt=stamp_duty_amount_bdt,
            board_approval_obtained=board_approval_obtained,
            board_approval_date=board_approval_date,
            register_updated=register_updated,
            register_update_date=register_update_date,
            aoa_restriction_violated=aoa_restriction_violated,
            is_irregular=is_irregular,
            irregularity_notes="\n".join(irregularities) if irregularities else None,
        )
        await self.db.flush()
        await _invalidate_private_company_classification(self.db, company_id)
        await invalidate_company_score(self.db, company_id)
        await publish_domain_event(
            self.db, company_id=company_id,
            event_type=DomainEventType.SHARE_TRANSFER_CHANGED,
            aggregate_type="share_transfer", aggregate_id=transfer.id,
            payload={"change": "recorded", "shares_transferred": shares_transferred,
                     "transfer_date": transfer_date.isoformat(),
                     "transfer_status": transfer_status.value},
        )
        return transfer

    async def get_for_company(self, company_id: uuid.UUID) -> list[ShareTransfer]:
        """Get all share transfers for a company."""
        result = await self.db.execute(
            select(ShareTransfer)
            .where(ShareTransfer.company_id == company_id)
            .order_by(ShareTransfer.transfer_date.desc())
        )
        return list(result.scalars().all())

    async def get_irregular(self, company_id: uuid.UUID) -> list[ShareTransfer]:
        """Get all irregular transfers (TR-001 through TR-006 triggers)."""
        result = await self.db.execute(
            select(ShareTransfer).where(
                ShareTransfer.company_id == company_id,
                ShareTransfer.is_irregular,
            )
        )
        return list(result.scalars().all())
