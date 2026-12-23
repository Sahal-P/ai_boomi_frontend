"""What the web app is told about a household's plan (docs/subscription-round/contract.md)."""

from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.orm import Session

from finboy.core.config import Settings
from finboy.services.billing import checkout, plans


class PlanView(BaseModel):
    state: Literal["included", "trial", "active", "grace", "free"]
    premium: bool
    trial_ends_at: datetime | None
    paid_through: datetime | None
    renewal: Literal["manual", "autopay", "off"] | None
    next_charge_on: date | None
    grace_until: datetime | None
    price_minor: int
    can_pay: bool
    autopay_status: str | None
    awaiting_trial: bool = False


def plan_view(
    session: Session, settings: Settings, user_id: UUID, now: datetime | None = None
) -> PlanView | None:
    """None while billing is off: then every household has every feature and no plan UI shows."""
    if not settings.billing_enabled:
        return None
    now = now or datetime.now(UTC)
    plan = plans.plan_for(session, settings, user_id, now)
    enrollment = checkout.open_enrollment(session, user_id) if plan.state != "included" else None
    return PlanView(
        state=plan.state,
        premium=plan.premium,
        trial_ends_at=plan.trial_ends_at,
        paid_through=plan.paid_through,
        renewal=plan.renewal,
        next_charge_on=plan.next_charge_on,
        grace_until=plan.grace_until,
        price_minor=plans.PRICE_MINOR,
        can_pay=settings.billing_checkout_enabled and plan.can_pay(now),
        autopay_status=enrollment.status if enrollment else None,
        awaiting_trial=plan.awaiting_trial,
    )
