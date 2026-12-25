"""Whether the payer's side of a Home Fund is open (docs/home-fund-round/contract.md).

Starting, inviting, joining and the family's own side are always free. The payer sees the fund
free until the family has made `FREE_ENTRIES` entries and the first weekly summary has gone out;
from then it waits for the payer's AutoPay, whose first 30 days are free. When a payment fails or
stops, the payer's side pauses after three days. The family is never told: its entries and the
line with what's left go on.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy.orm import Session

from finboy.core.config import Settings
from finboy.services.billing import plans
from finboy.services.funds import totals
from finboy.services.funds.members import Seat

FREE_ENTRIES = 5
CARD_AFTER = 3  # the entry after which the payer is shown the card that starts the free month
# The first weekly summary goes out on the first Sunday after both have joined. When it can't be
# sent, or the payer switched it off, the free look ends on its own.
FIRST_WEEK = timedelta(days=8)

State = Literal["included", "trial", "active", "grace", "preview", "paused"]


@dataclass(frozen=True)
class Access:
    state: State
    entries: int = 0  # made by the family so far, while it still matters
    plan: plans.Plan | None = None

    @property
    def open(self) -> bool:
        return self.state != "paused"

    @property
    def covered(self) -> bool:
        return self.state not in {"preview", "paused"}

    @property
    def card_due(self) -> bool:
        return not self.covered and self.entries >= CARD_AFTER


def for_payer(
    session: Session, settings: Settings, seat: Seat, now: datetime | None = None
) -> Access:
    now = now or datetime.now(UTC)
    if seat.fund.free or not settings.billing_enabled:
        return Access("included")
    payer = seat.payer
    plan = plans.plan_for(session, settings, payer.user_id, now) if payer is not None else None
    if plan is not None and plan.covers_fund:
        return Access("included" if plan.state == "included" else plan.state, plan=plan)  # type: ignore[arg-type]
    made = totals.entries(session, seat.fund.id)
    looking = made <= FREE_ENTRIES or not _week_over(seat, now)
    return Access("preview" if looking else "paused", made, plan)


def _week_over(seat: Seat, now: datetime) -> bool:
    if seat.fund.week_told_at is not None:
        return True
    if seat.other is None:
        return False
    joined = max(_aware(seat.me.joined_at), _aware(seat.other.joined_at))
    return now >= joined + FIRST_WEEK


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)
