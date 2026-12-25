"""What the web app is told about a household's plan (docs/subscription-round/contract.md). Someone
at home in a Home Fund is told only that Premium is included, or nothing: never a price, a trial or
a payment (docs/home-fund-round/contract.md)."""

from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.orm import Session

from finboy.core.config import Settings
from finboy.services.billing import checkout, plans, trial


class PlanView(BaseModel):
    state: Literal["included", "trial", "active", "grace", "free"]
    premium: bool
    trial_ends_at: datetime | None
    paid_through: datetime | None
    renewal: Literal["manual", "autopay", "off"] | None
    next_charge_on: date | None
    grace_until: datetime | None
    price_minor: int | None
    can_pay: bool
    autopay_status: str | None
    awaiting_trial: bool = False
    product: Literal["premium", "home_fund"] = "premium"
    period: Literal["month", "year"] = "month"
    at_home: bool = False
    pays_home: bool = False


def plan_view(
    session: Session, settings: Settings, user_id: UUID, now: datetime | None = None
) -> PlanView | None:
    """None while billing is off: then every household has every feature and no plan UI shows."""
    if not settings.billing_enabled:
        return None
    now = now or datetime.now(UTC)
    plan = plans.plan_for(session, settings, user_id, now)
    if plan.at_home:
        return PlanView(
            state="included" if plan.premium else "free",
            premium=plan.premium,
            trial_ends_at=None,
            paid_through=None,
            renewal=None,
            next_charge_on=None,
            grace_until=None,
            price_minor=None,
            can_pay=False,
            autopay_status=None,
            at_home=True,
        )
    enrollment = checkout.open_enrollment(session, user_id) if plan.state != "included" else None
    sold = enrollment.product if enrollment is not None else "premium"
    return PlanView(
        state=plan.state,
        premium=plan.premium,
        trial_ends_at=plan.trial_ends_at,
        paid_through=plan.paid_through,
        renewal=plan.renewal,
        next_charge_on=plan.next_charge_on,
        grace_until=plan.grace_until,
        price_minor=plans.PRODUCTS[sold].price_minor,
        can_pay=settings.billing_checkout_enabled and plan.can_pay(now),
        autopay_status=enrollment.status if enrollment else None,
        awaiting_trial=plan.awaiting_trial and not plan.pays_home,
        product=plan.product,
        period="year" if sold == "fund_year" else "month",
        pays_home=plan.pays_home,
    )


def fund_offer(
    session: Session, settings: Settings, user_id: UUID, now: datetime | None = None
) -> trial.FundOffer | None:
    """The Home Fund's price and first payment date for the person who pays for it, unless it is
    already paid for by AutoPay, included, or not on sale."""
    if not plans.fund_on_sale(settings):
        return None
    now = now or datetime.now(UTC)
    seat = plans.fund_seats(session, [user_id]).get(user_id)
    if seat is None or seat.role != "payer" or seat.free:
        return None
    plan = plans.plan_for(session, settings, user_id, now)
    enrollment = checkout.open_enrollment(session, user_id, fund=True)
    if plan.state == "included" or (enrollment and enrollment.status != "created"):
        return None
    return trial.issue_fund(settings, user_id, plan, now, enrollment)
