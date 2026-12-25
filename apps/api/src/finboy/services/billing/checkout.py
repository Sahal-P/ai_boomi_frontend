"""Create, reconcile and cancel one Razorpay enrollment per household."""

import logging
from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Literal
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from finboy.core.clock import IST
from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import (
    OPEN_ENROLLMENT,
    BillingPayment,
    RazorpayEnrollment,
    RazorpayEvent,
    Subscription,
)
from finboy.db.models.core import User
from finboy.services.billing import plans, razorpay, setups, trial

logger = logging.getLogger(__name__)

WEBHOOK_EVENTS = {
    f"subscription.{event}"
    for event in (
        "authenticated",
        "activated",
        "charged",
        "pending",
        "halted",
        "cancelled",
        "completed",
        "paused",
        "resumed",
        "updated",
    )
}
RETRY = timedelta(minutes=5)
CHECKOUT_LIFETIME = timedelta(hours=2)


def open_enrollment(
    session: Session, user_id: UUID, *, fund: bool | None = None
) -> RazorpayEnrollment | None:
    """The household's open enrollment: the Home Fund's (`fund`), Premium's (`fund` False), or
    either. While someone moves from one to the other, the one that is already set up counts."""
    query = select(RazorpayEnrollment).where(
        RazorpayEnrollment.user_id == user_id, text(OPEN_ENROLLMENT)
    )
    if fund is not None:
        query = query.where((RazorpayEnrollment.product != "premium").is_(fund))
    return session.scalar(
        query.order_by(
            (RazorpayEnrollment.status != "created").desc(),
            (RazorpayEnrollment.product != "premium").desc(),
        ).limit(1)
    )


def start(
    session: Session,
    settings: Settings,
    user_id: UUID,
    *,
    via: Literal["web", "link"],
    trial_offer: str | None = None,
) -> RazorpayEnrollment:
    if not settings.billing_enabled or not settings.billing_checkout_enabled:
        raise AccessError("billing_unavailable")
    user = session.get(User, user_id, with_for_update=True)
    if user is None or user.deleted_at or user.suspended_at:
        raise AccessError("billing_unavailable")
    try:
        now = datetime.now(UTC)
        current = open_enrollment(session, user_id)
        plan = plans.plan_for(session, settings, user_id, now)
        if plan.state == "included":
            raise AccessError("already_paid")
        if plan.awaiting_trial and not trial_offer:
            raise AccessError("trial_setup_required")
        if trial_offer is not None and not plan.awaiting_trial:
            raise AccessError("trial_offer_expired")
        trial_expiry = trial.read(settings, user_id, trial_offer, now) if trial_offer else None
        if current and current.status == "created" and now < current.expires_at:
            if current.starts_trial and trial_expiry != current.expires_at:
                raise AccessError("trial_offer_expired")
            if current.starts_trial != plan.awaiting_trial:
                raise AccessError("trial_offer_expired")
            return current
        with razorpay.Client(settings) as client:
            if current:
                if current.status != "created":
                    raise AccessError("already_paid")
                # Verify an expired checkout before allowing another mandate.
                snapshot = client.subscription(current.subscription_id)
                if snapshot.status not in razorpay.TERMINAL:
                    if snapshot.status != "created":
                        raise AccessError("already_paid")
                    snapshot = client.cancel(current.subscription_id)
                if snapshot.status not in razorpay.TERMINAL:
                    raise razorpay.Unavailable
                apply_snapshot(session, current, snapshot, now)
                session.flush()
            plan_id = settings.razorpay_plan_id
            if plan_id is None or (plan.renewal == "autopay" and current is None):
                raise razorpay.Unavailable
            starts = plan.starts_next(now)
            scheduled = ceil(starts.timestamp()) if starts > now else None
            expiry = int((now + CHECKOUT_LIFETIME).timestamp())
            if scheduled is not None:
                expiry = min(expiry, scheduled)
            if trial_expiry is not None:
                expiry = int(trial_expiry.timestamp())
                scheduled = int((trial_expiry + plans.TRIAL).timestamp())
            if expiry <= now.timestamp():
                raise razorpay.Unavailable
            client.require_plan(plan_id, plans.PRICE_MINOR)
            created = client.create(plan_id, scheduled, expiry)
            if created.plan_id != plan_id or created.quantity != 1 or created.status != "created":
                raise razorpay.Unavailable
            if trial_expiry is not None and (
                created.start_at != scheduled or created.expire_by != expiry
            ):
                client.cancel(created.id)
                raise razorpay.Unavailable
            enrollment = RazorpayEnrollment(
                user_id=user_id,
                subscription_id=created.id,
                plan_id=plan_id,
                status="created",
                started_via=via,
                first_charge_at=razorpay.at(scheduled),
                expires_at=datetime.fromtimestamp(expiry, UTC),
                next_check_at=now + RETRY,
                starts_trial=trial_expiry is not None,
            )
            session.add(enrollment)
            session.commit()
            return enrollment
    except razorpay.Unavailable:
        session.rollback()
        raise AccessError("billing_unavailable") from None


def apply_snapshot(
    session: Session,
    enrollment: RazorpayEnrollment,
    snapshot: razorpay.SubscriptionState,
    now: datetime,
) -> None:
    if (
        snapshot.id != enrollment.subscription_id
        or snapshot.plan_id != enrollment.plan_id
        or snapshot.quantity != 1
        or snapshot.status not in razorpay.STATES
    ):
        raise razorpay.Unavailable
    if enrollment.status in razorpay.TERMINAL and snapshot.status not in razorpay.TERMINAL:
        raise razorpay.Unavailable
    enrollment.status = snapshot.status
    charge = razorpay.at(snapshot.charge_at)
    plan = session.get(Subscription, enrollment.user_id)
    if snapshot.status in razorpay.TERMINAL:
        enrollment.next_check_at = None
        if plan and plan.razorpay_subscription_id == snapshot.id:
            plan.renewal = "off"
            plan.razorpay_subscription_id = None
            plan.next_charge_on = None
            plan.grace_until = None
        return
    enrollment.next_check_at = min(now + timedelta(days=1), max(charge or now, now + RETRY))
    if snapshot.status == "created":
        enrollment.next_check_at = now + RETRY
        return
    if enrollment.starts_trial and snapshot.status in {"authenticated", "active"}:
        user = session.get(User, enrollment.user_id)
        assert user is not None
        if user.trial_requires_setup and user.activated_trial_ends_at is None:
            if (
                enrollment.first_charge_at is None
                or razorpay.at(snapshot.start_at) != enrollment.first_charge_at
            ):
                raise razorpay.Unavailable
            user.activated_trial_ends_at = enrollment.first_charge_at
            setups.finished(session, user.id, now)
    if plan is None:
        plan = Subscription(user_id=enrollment.user_id)
        session.add(plan)
    plan.renewal = "autopay"
    plan.razorpay_subscription_id = snapshot.id
    plan.next_charge_on = charge.astimezone(IST).date() if charge else None


def apply_invoice(
    session: Session,
    client: razorpay.Client,
    enrollment: RazorpayEnrollment,
    invoice: razorpay.Invoice,
    now: datetime,
) -> bool:
    if invoice.status != "paid" or not invoice.payment_id:
        return False
    start, end = razorpay.at(invoice.billing_start), razorpay.at(invoice.billing_end)
    # Authorization-only invoices have no subscription billing period.
    if start is None and end is None:
        return False
    if (
        start is None
        or end is None
        or start >= end
        or invoice.amount != plans.PRICE_MINOR
        or invoice.amount_paid != plans.PRICE_MINOR
        or invoice.currency != "INR"
    ):
        raise razorpay.Unavailable
    if session.scalar(
        select(BillingPayment.id).where(BillingPayment.razorpay_invoice_id == invoice.id)
    ):
        return False
    payment = client.payment(invoice.payment_id)
    if (
        payment.id != invoice.payment_id
        or payment.invoice_id != invoice.id
        or payment.status != "captured"
        or payment.amount != plans.PRICE_MINOR
        or payment.currency != "INR"
    ):
        raise razorpay.Unavailable
    session.add(
        BillingPayment(
            user_id=enrollment.user_id,
            txnid=invoice.id,
            kind="checkout" if enrollment.paid_invoices == 0 else "renewal",
            started_via=enrollment.started_via if enrollment.paid_invoices == 0 else "worker",
            status="paid",
            amount_minor=payment.amount,
            mandate_registered=True,
            razorpay_invoice_id=invoice.id,
            razorpay_payment_id=payment.id,
            mode={"upi": "UPI", "card": "CC"}.get(payment.method),
            covers_from=start,
            covers_to=end,
            settled_at=now,
        )
    )
    plan = session.get(Subscription, enrollment.user_id)
    if plan is None:
        plan = Subscription(user_id=enrollment.user_id)
        session.add(plan)
    plan.paid_through = max(plan.paid_through or end, end)
    enrollment.paid_invoices += 1
    return True


def reconcile(
    session: Session,
    client: razorpay.Client,
    enrollment: RazorpayEnrollment,
    now: datetime,
    *,
    cancelled: razorpay.SubscriptionState | None = None,
    settings: Settings,
) -> None:
    event_ids = list(
        session.scalars(
            select(RazorpayEvent.id).where(
                RazorpayEvent.enrollment_id == enrollment.id, RazorpayEvent.processed_at.is_(None)
            )
        )
    )
    snapshot = cancelled or client.subscription(enrollment.subscription_id)
    apply_snapshot(session, enrollment, snapshot, now)
    if snapshot.status != "created":
        for invoice in sorted(
            client.invoices(snapshot.id), key=lambda item: item.billing_start or 0
        ):
            apply_invoice(session, client, enrollment, invoice, now)
        plan = session.get(Subscription, enrollment.user_id)
        if plan and plan.razorpay_subscription_id == snapshot.id:
            if snapshot.status in {"pending", "halted"}:
                user = session.get(User, enrollment.user_id)
                assert user is not None
                cutoff = plans.effective_trial_end(
                    settings,
                    user.consented_at or user.created_at,
                    user.trial_end_override,
                    user.trial_requires_setup,
                    user.activated_trial_ends_at,
                )
                due = plan.paid_through or (
                    enrollment.first_charge_at
                    if enrollment.first_charge_at is not None
                    and cutoff is not None
                    and enrollment.first_charge_at <= cutoff + timedelta(seconds=1)
                    else None
                )
                if due is not None and due <= now:
                    plan.grace_until = due + plans.GRACE
                enrollment.next_check_at = now + RETRY
            else:
                plan.grace_until = None
    if event_ids:
        session.execute(
            update(RazorpayEvent).where(RazorpayEvent.id.in_(event_ids)).values(processed_at=now)
        )


def queue_event(session: Session, event_id: str, subscription_id: str, plan_id: str) -> bool:
    enrollment = session.scalar(
        select(RazorpayEnrollment.id).where(
            RazorpayEnrollment.subscription_id == subscription_id,
            RazorpayEnrollment.plan_id == plan_id,
        )
    )
    if enrollment is None:
        return False
    session.execute(
        insert(RazorpayEvent)
        .values(id=event_id, enrollment_id=enrollment)
        .on_conflict_do_nothing(index_elements=[RazorpayEvent.id])
    )
    session.commit()
    return True


def confirm(
    session: Session,
    settings: Settings,
    user_id: UUID,
    checkout_id: UUID,
    subscription_id: str,
    payment_id: str,
    signature: str,
) -> RazorpayEnrollment:
    user = session.get(User, user_id, with_for_update=True)
    enrollment = session.get(RazorpayEnrollment, checkout_id)
    secret = settings.razorpay_key_secret
    if (
        user is None
        or user.deleted_at
        or user.suspended_at
        or enrollment is None
        or enrollment.user_id != user_id
        or enrollment.subscription_id != subscription_id
        or secret is None
        or not razorpay.valid_signature(
            secret.get_secret_value(),
            f"{payment_id}|{enrollment.subscription_id}".encode(),
            signature,
        )
    ):
        raise AccessError("billing_confirmation_invalid")
    now = datetime.now(UTC)
    try:
        with razorpay.Client(settings) as client:
            reconcile(session, client, enrollment, now, settings=settings)
    except razorpay.Unavailable:
        session.rollback()
        session.get(User, user_id, with_for_update=True)
        enrollment = session.get(RazorpayEnrollment, checkout_id)
        if enrollment is None:
            raise AccessError("billing_unavailable") from None
        enrollment.next_check_at = now
    session.commit()
    return enrollment
