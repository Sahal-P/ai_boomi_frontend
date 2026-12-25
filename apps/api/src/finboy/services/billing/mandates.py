"""Stop provider collection before exposing cancellation, suspension or erasure."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import RazorpayEnrollment, Subscription
from finboy.db.models.core import User
from finboy.services.billing import checkout, razorpay


def turn_off(session: Session, settings: Settings, user_id: UUID) -> None:
    revoke_before_erasure(session, settings, user_id)
    session.commit()


def revoke_before_erasure(session: Session, settings: Settings, user_id: UUID) -> None:
    """Keep the household lock through the caller's cancellation or erasure transaction. Someone
    moving from Premium to a Home Fund can have an enrollment for each; both are cancelled."""
    session.get(User, user_id, with_for_update=True)
    found = [
        enrollment
        for fund in (True, False)
        if (enrollment := checkout.open_enrollment(session, user_id, fund=fund)) is not None
    ]
    if not found:
        plan = session.get(Subscription, user_id)
        if plan and plan.renewal == "autopay":
            raise AccessError("billing_unavailable")
        return
    for enrollment in found:
        _cancel(session, settings, enrollment)


def stop_fund(session: Session, settings: Settings, user_id: UUID) -> bool:
    """End the Home Fund's AutoPay, whoever closed the fund. Returns whether one was set up;
    raises AccessError while Razorpay can't confirm it. The caller has already closed the fund."""
    session.get(User, user_id, with_for_update=True)
    enrollment = checkout.open_enrollment(session, user_id, fund=True)
    if enrollment is None:
        session.commit()
        return False
    set_up = enrollment.status != "created"
    _cancel(session, settings, enrollment)
    session.commit()
    return set_up


def _cancel(session: Session, settings: Settings, enrollment: RazorpayEnrollment) -> None:
    now = datetime.now(UTC)
    try:
        with razorpay.Client(settings) as client:
            snapshot = client.subscription(enrollment.subscription_id)
            if snapshot.status not in razorpay.TERMINAL:
                snapshot = client.cancel(enrollment.subscription_id)
            if snapshot.status not in razorpay.TERMINAL:
                raise razorpay.Unavailable
            checkout.reconcile(
                session, client, enrollment, now, cancelled=snapshot, settings=settings
            )
    except razorpay.Unavailable:
        session.rollback()
        raise AccessError("billing_unavailable") from None
