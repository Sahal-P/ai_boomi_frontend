"""Which plan a household is on (docs/subscription-round/contract.md).

Decided from the clock and two small rows, so every gate can ask cheaply. The owner and pilot
households are always included. Trials start at signup or launch for existing and web-origin
households, and after verified payment setup for eligible WhatsApp households.
"""

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from finboy.core.clock import IST
from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import Subscription
from finboy.db.models.core import User

PRICE_MINOR = 9900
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

    @property
    def premium(self) -> bool:
        return self.state != "free"

    @property
    def awaiting_trial(self) -> bool:
        return self.state == "free" and self.trial_requires_setup and self.trial_ends_at is None

    def starts_next(self, now: datetime) -> datetime:
        """When a payment made now starts: never inside trial or paid time already covered."""
        return max(t for t in (now, self.trial_ends_at, self.paid_through) if t is not None)

    def can_pay(self, now: datetime) -> bool:
        return self.state != "included" and self.renewal != "autopay"


INCLUDED = Plan("included")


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
    return plan_from(
        settings,
        user_id,
        pilot=row.pilot,
        joined=row.consented_at or row.created_at,
        override=row.trial_end_override,
        requires_setup=row.trial_requires_setup,
        activated_until=row.activated_trial_ends_at,
        subscription=session.get(Subscription, user_id),
        now=now or datetime.now(UTC),
    )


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
    )


def require_premium(session: Session, settings: Settings, user_id: UUID) -> None:
    """Refuse a Premium feature on the Free plan with the fixed `premium_required` code."""
    if not plan_for(session, settings, user_id).premium:
        raise AccessError("premium_required")
