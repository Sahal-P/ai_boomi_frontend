"""Which plan a household is on (docs/subscription-round/contract.md), and what FinBoy sells.

Decided from the clock and two small rows, so every gate can ask cheaply. The owner and pilot
households are always included. Trials start at signup or launch for existing and web-origin
households, and after verified payment setup for eligible WhatsApp households.

The Home Fund (docs/home-fund-round/contract.md) is one subscription for two people: the payer's,
which includes Premium for the family member at home. Someone at home in a joined fund is never
asked to pay, whatever the payer's plan does.
"""

import calendar
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from finboy.core.clock import IST
from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import Subscription
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundMember


@dataclass(frozen=True)
class Product:
    """Something FinBoy sells by subscription. Every invoice is checked against its price."""

    price_minor: int
    period: Literal["monthly", "yearly"]
    cycles: int  # how many payments one AutoPay approval covers


Sold = Literal["premium", "fund_month", "fund_year"]
PRODUCTS: dict[str, Product] = {
    "premium": Product(9_900, "monthly", 60),
    "fund_month": Product(29_900, "monthly", 60),
    "fund_year": Product(299_900, "yearly", 10),
}
PRICE_MINOR = PRODUCTS["premium"].price_minor
TRIAL = timedelta(days=30)
GRACE = timedelta(days=3)

State = Literal["included", "trial", "active", "grace", "free"]
Renewal = Literal["manual", "autopay", "off"]


@dataclass(frozen=True)
class Plan:
    state: State
    trial_ends_at: datetime | None = None
    paid_through: datetime | None = None
    renewal: Renewal | None = None
    next_charge_on: date | None = None
    grace_until: datetime | None = None
    trial_requires_setup: bool = False
    # What the subscription is for, and when the Home Fund's free month ends or ended.
    product: Literal["premium", "home_fund"] = "premium"
    fund_free_until: datetime | None = None
    # In a Home Fund: the family member at home, or the person who pays for it.
    at_home: bool = False
    pays_home: bool = False

    @property
    def premium(self) -> bool:
        return self.state != "free"

    @property
    def awaiting_trial(self) -> bool:
        return (
            self.state == "free"
            and self.trial_requires_setup
            and self.trial_ends_at is None
            and not self.at_home
        )

    @property
    def covers_fund(self) -> bool:
        """Whether this payer's plan covers a Home Fund now: its free month, a paid time, the
        three days after a failed payment, or a plan that includes everything."""
        return self.state == "included" or (self.product == "home_fund" and self.premium)

    def starts_next(self, now: datetime) -> datetime:
        """When a payment made now starts: never inside trial or paid time already covered."""
        return max(t for t in (now, self.trial_ends_at, self.paid_through) if t is not None)

    def can_pay(self, now: datetime) -> bool:
        if self.state == "included" or self.at_home:
            return False
        if self.pays_home and self.product != "home_fund":
            return True  # someone on Premium can move to the Home Fund while AutoPay is on
        return self.renewal != "autopay"


INCLUDED = Plan("included")


def covered_until(plan: Plan, now: datetime) -> datetime | None:
    """The end of the free or paid time someone already has; no payment is taken before it."""
    ends = [when for when in (plan.trial_ends_at, plan.paid_through) if when and when > now]
    return max(ends, default=None)


def add_month(moment: datetime) -> datetime:
    """The same IST date and time a calendar month later; 31 January becomes 28/29 February."""
    local = moment.astimezone(IST)
    year, month = local.year + (local.month == 12), local.month % 12 + 1
    day = min(local.day, calendar.monthrange(year, month)[1])
    return local.replace(year=year, month=month, day=day).astimezone(UTC)


def trial_end(settings: Settings, joined: datetime, override: datetime | None = None) -> datetime:
    """30 days from sign-up, or from launch for households that joined before it."""
    if override is not None:
        return override
    if settings.billing_launch_date is not None:
        joined = max(joined, datetime.combine(settings.billing_launch_date, time(), IST))
    return joined + TRIAL


def effective_trial_end(
    settings: Settings,
    joined: datetime,
    override: datetime | None,
    requires_setup: bool,
    activated_until: datetime | None,
) -> datetime | None:
    if requires_setup and activated_until is None:
        return None
    return override or activated_until or trial_end(settings, joined)


def fund_on_sale(settings: Settings) -> bool:
    return bool(
        settings.home_fund_enabled
        and settings.billing_enabled
        and settings.billing_checkout_enabled
        and settings.razorpay_fund_plan_id
        and settings.razorpay_fund_year_plan_id
    )


def included(settings: Settings, user_id: UUID, pilot: bool) -> bool:
    if not settings.billing_enabled or pilot:
        return True
    return user_id == LOCAL_USER_ID and settings.billing_owner_included


def plan_for(
    session: Session, settings: Settings, user_id: UUID, now: datetime | None = None
) -> Plan:
    if not settings.billing_enabled:
        return INCLUDED
    row = session.execute(
        select(
            User.pilot,
            User.created_at,
            User.consented_at,
            User.trial_end_override,
            User.trial_requires_setup,
            User.activated_trial_ends_at,
        ).where(User.id == user_id)
    ).one_or_none()
    if row is None:
        return Plan("free")
    if included(settings, user_id, row.pilot):
        return INCLUDED
    now = now or datetime.now(UTC)
    own = plan_from(
        settings,
        user_id,
        pilot=row.pilot,
        joined=row.consented_at or row.created_at,
        override=row.trial_end_override,
        requires_setup=row.trial_requires_setup,
        activated_until=row.activated_trial_ends_at,
        subscription=session.get(Subscription, user_id),
        now=now,
    )
    if not settings.home_fund_enabled:
        return own
    seats = fund_seats(session, [user_id])
    return with_fund(session, settings, user_id, own, seats, now)


@dataclass(frozen=True)
class FundSeat:
    """Someone's place in an open Home Fund, as billing needs it."""

    role: str
    free: bool  # an admin included this fund
    payer_id: UUID | None


def fund_seats(session: Session, user_ids: Iterable[UUID]) -> dict[UUID, FundSeat]:
    """Each of these households' place in an open fund, with one query however many they are."""
    payer = aliased(FundMember)
    rows = session.execute(
        select(FundMember.user_id, FundMember.role, Fund.free, payer.user_id)
        .join(Fund, Fund.id == FundMember.fund_id)
        .outerjoin(
            payer,
            (payer.fund_id == Fund.id) & (payer.role == "payer") & payer.left_at.is_(None),
        )
        .where(
            FundMember.user_id.in_(list(user_ids)),
            FundMember.left_at.is_(None),
            Fund.closed_at.is_(None),
        )
    ).all()
    return {user: FundSeat(role, free, payer_id) for user, role, free, payer_id in rows}


def with_fund(
    session: Session,
    settings: Settings,
    user_id: UUID,
    own: Plan,
    seats: dict[UUID, FundSeat],
    now: datetime,
) -> Plan:
    """The household's own plan, and what its Home Fund adds. A fund nobody has joined yet adds
    nothing for the person at home, so starting one alone is no way around the trial."""
    seat = seats.get(user_id)
    if seat is None or own.state == "included":
        return own
    if seat.role == "payer":
        return replace(own, pays_home=True)
    if seat.payer_id is None or own.renewal == "autopay":
        return own  # not joined yet, or paying for their own Premium, which they can stop
    if seat.free or plan_for(session, settings, seat.payer_id, now).covers_fund:
        return Plan("included", at_home=True)
    return replace(own, at_home=True)


def plan_from(
    settings: Settings,
    user_id: UUID,
    *,
    pilot: bool,
    joined: datetime,
    subscription: Subscription | None,
    now: datetime,
    override: datetime | None = None,
    requires_setup: bool = False,
    activated_until: datetime | None = None,
) -> Plan:
    """The plan from rows already loaded, so a list of households needs no query per row."""
    if included(settings, user_id, pilot):
        return INCLUDED
    trial = effective_trial_end(settings, joined, override, requires_setup, activated_until)
    fund_free = subscription.fund_free_until if subscription else None
    if fund_free is not None:
        trial = max(trial, fund_free) if trial is not None else fund_free
    paid = subscription.paid_through if subscription else None
    grace = subscription.grace_until if subscription else None
    if trial is not None and now < trial:
        state: State = "trial"
    elif paid is not None and now < paid:
        state = "active"
    elif grace is not None and now < grace:
        state = "grace"
    else:
        state = "free"
    return Plan(
        state=state,
        trial_ends_at=trial,
        paid_through=paid,
        renewal=subscription.renewal if subscription else None,  # type: ignore[arg-type]
        next_charge_on=subscription.next_charge_on if subscription else None,
        grace_until=grace,
        trial_requires_setup=requires_setup,
        product=(subscription.product or "premium") if subscription else "premium",  # type: ignore[arg-type]
        fund_free_until=fund_free,
    )


def require_premium(session: Session, settings: Settings, user_id: UUID) -> None:
    """Refuse a Premium feature on the Free plan with the fixed `premium_required` code."""
    if not plan_for(session, settings, user_id).premium:
        raise AccessError("premium_required")
