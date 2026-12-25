"""Reconcile recurring invoices; Razorpay schedules all charges and retries. Also ends the AutoPay
of a Home Fund that has closed, when that couldn't be done at once."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, exists, func, or_, select, text
from sqlalchemy.orm import Session

from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import (
    OPEN_ENROLLMENT,
    RazorpayEnrollment,
    RazorpayEvent,
    Subscription,
)
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundMember
from finboy.services.billing import checkout, razorpay

logger = logging.getLogger(__name__)


def run(session: Session, settings: Settings, client: razorpay.Client) -> dict[str, int]:
    now = datetime.now(UTC)
    candidates = list(
        session.execute(
            select(RazorpayEnrollment.id, RazorpayEnrollment.user_id)
            .where(
                or_(
                    RazorpayEnrollment.next_check_at <= now,
                    exists().where(
                        RazorpayEvent.enrollment_id == RazorpayEnrollment.id,
                        RazorpayEvent.processed_at.is_(None),
                    ),
                )
            )
            .order_by(RazorpayEnrollment.next_check_at.nulls_first())
            .limit(25)
        )
    )
    settled = failed = 0
    for enroll_id, user_id in candidates:
        session.get(User, user_id, with_for_update=True)
        enrollment = session.get(RazorpayEnrollment, enroll_id, populate_existing=True)
        if enrollment is None:
            session.rollback()
            continue
        try:
            checkout.reconcile(session, client, enrollment, now, settings=settings)
            session.commit()
            settled += 1
        except razorpay.Unavailable:
            session.rollback()
            failed += 1
    failed += _end_closed_funds(session, settings, client, now)
    session.execute(
        delete(RazorpayEvent).where(RazorpayEvent.processed_at < now - timedelta(days=30))
    )
    session.commit()
    if failed:
        logger.warning(
            "billing.reconcile", extra={"outcome": "provider_unavailable", "provider": "razorpay"}
        )
    return {"reconciled": settled, "failed": failed}


def _end_closed_funds(
    session: Session, settings: Settings, client: razorpay.Client, now: datetime
) -> int:
    """Whoever closed it, and even when the family's account was deleted, a closed Home Fund is
    never charged for. An enrollment made before the payer's present fund belongs to an older one.
    Returns how many Razorpay couldn't confirm; the next run, a minute later, tries again."""
    paying = (
        exists()
        .where(
            FundMember.user_id == RazorpayEnrollment.user_id,
            FundMember.role == "payer",
            FundMember.left_at.is_(None),
            FundMember.joined_at < RazorpayEnrollment.expires_at,
            Fund.id == FundMember.fund_id,
            Fund.closed_at.is_(None),
        )
        .correlate(RazorpayEnrollment)
    )
    rows = session.execute(
        select(RazorpayEnrollment.id, RazorpayEnrollment.user_id)
        .where(text(OPEN_ENROLLMENT), RazorpayEnrollment.product != "premium", ~paying)
        .limit(25)
    ).all()
    failed = 0
    for enroll_id, user_id in rows:
        session.get(User, user_id, with_for_update=True)
        enrollment = session.get(RazorpayEnrollment, enroll_id, populate_existing=True)
        if enrollment is None:
            session.rollback()
            continue
        try:
            checkout.cancel(session, client, enrollment, now, settings=settings)
            session.commit()
        except razorpay.Unavailable:
            session.rollback()
            failed += 1
    return failed


def grant(session: Session, user_id: UUID, days: int, now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    session.get(User, user_id, with_for_update=True)
    plan = session.get(Subscription, user_id)
    if checkout.open_enrollment(session, user_id) or (plan and plan.renewal == "autopay"):
        raise AccessError("autopay_cancel_first")
    if plan is None:
        plan = Subscription(user_id=user_id, renewal="manual")
        session.add(plan)
    plan.paid_through = max(now, plan.paid_through or now) + timedelta(days=days)
    session.commit()
    return plan.paid_through


def open_payments(session: Session) -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(RazorpayEnrollment)
            .where(RazorpayEnrollment.status.in_(("created", "pending")))
        )
        or 0
    )
