"""What was added to a Home Fund, what was spent from it and what is left.

Spending is the home's confirmed entries that point to the fund, counted as `money/engine.py`
counts them: transfers never, refunds against what was spent. The balance is worked out from the
records every time, so Undo, a fixed amount or a removed entry is right at once. It carries over
from month to month and may go below zero.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import Date, case, cast, func, or_, select
from sqlalchemy.orm import Session

from finboy.core.clock import IST, today_ist
from finboy.db.models.funds import Fund, FundTopup
from finboy.db.models.ledger import Transaction
from finboy.services.money.engine import CategoryTotal, PeriodSpec, money_summary, period_dates

LOW_AT_MOST = 1_000_000  # ₹10,000
LOW_SHARE = 5  # a fifth of the last money added
PACE_DAYS = 14
# Fewer days or entries than this say nothing about how long the money lasts.
PACE_FROM = 3
LASTS_AT_MOST = 90


@dataclass(frozen=True)
class Balance:
    added_minor: int
    spent_minor: int
    topups: int

    @property
    def left_minor(self) -> int:
        return self.added_minor - self.spent_minor

    @property
    def known(self) -> bool:
        """Before any money was added there is nothing to be left: only what was spent."""
        return self.topups > 0


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    added_minor: int
    spent_minor: int
    categories: list[CategoryTotal]


@dataclass(frozen=True)
class Month:
    start: date
    added_minor: int
    spent_minor: int


def _spending(fund_id: UUID):
    """The entries `money_summary` counts as spending, for this fund."""
    return (
        Transaction.fund_id == fund_id,
        Transaction.dataset == "household",
        Transaction.status == "confirmed",
        Transaction.kind != "transfer",
        or_(Transaction.direction == "out", Transaction.kind.in_(("refund", "reversal"))),
    )


_SIGNED = case(
    (Transaction.direction == "out", Transaction.amount_minor), else_=-Transaction.amount_minor
)


def _spent_between(session: Session, fund_id: UUID, start: date, end: date) -> tuple[int, int]:
    """(rupees in paise, entries) spent from the fund on these days, both ends included."""
    total, count = session.execute(
        select(func.coalesce(func.sum(_SIGNED), 0), func.count()).where(
            *_spending(fund_id),
            Transaction.occurred_at >= datetime.combine(start, time.min, IST),
            Transaction.occurred_at <= datetime.combine(end, time.max, IST),
        )
    ).one()
    return int(total), count


def balance(session: Session, fund_id: UUID) -> Balance:
    added, topups = session.execute(
        select(func.coalesce(func.sum(FundTopup.amount_minor), 0), func.count()).where(
            FundTopup.fund_id == fund_id, FundTopup.status == "counted"
        )
    ).one()
    spent = session.scalar(select(func.coalesce(func.sum(_SIGNED), 0)).where(*_spending(fund_id)))
    return Balance(int(added), int(spent or 0), topups)


def added_between(session: Session, fund_id: UUID, start: date, end: date) -> int:
    return int(
        session.scalar(
            select(func.coalesce(func.sum(FundTopup.amount_minor), 0)).where(
                FundTopup.fund_id == fund_id,
                FundTopup.status == "counted",
                FundTopup.day.between(start, end),
            )
        )
        or 0
    )


def period(session: Session, fund_id: UUID, home_id: UUID | None, spec: PeriodSpec) -> Period:
    """One period: money added, and the home's spending by category from the engine itself."""
    start, end = period_dates(spec, today_ist())
    added = added_between(session, fund_id, start, end)
    if home_id is None:
        return Period(start, end, added, 0, [])
    found = money_summary(session, user_id=home_id, period=spec, fund_id=fund_id)
    return Period(start, end, added, found.confirmed_outflows_minor, found.categories)


def months(session: Session, fund_id: UUID, count: int, last: date) -> list[Month]:
    """Money added and spent in each of the `count` months ending with `last`'s, oldest first."""
    first = last.replace(day=1)
    starts = [first]
    for _ in range(count - 1):
        first = (first - timedelta(days=1)).replace(day=1)
        starts.insert(0, first)
    until = (starts[-1].replace(day=28) + timedelta(days=4)).replace(day=1)
    day = cast(func.timezone("Asia/Kolkata", Transaction.occurred_at), Date)
    year, month = func.extract("year", day), func.extract("month", day)
    spent: dict[tuple[int, int], int] = defaultdict(int)
    for in_year, in_month, total in session.execute(
        select(year, month, func.sum(_SIGNED))
        .where(
            *_spending(fund_id),
            Transaction.occurred_at >= datetime.combine(starts[0], time.min, IST),
            Transaction.occurred_at < datetime.combine(until, time.min, IST),
        )
        .group_by(year, month)
    ):
        spent[(int(in_year), int(in_month))] = int(total)
    year, month = func.extract("year", FundTopup.day), func.extract("month", FundTopup.day)
    added: dict[tuple[int, int], int] = defaultdict(int)
    for in_year, in_month, total in session.execute(
        select(year, month, func.sum(FundTopup.amount_minor))
        .where(
            FundTopup.fund_id == fund_id,
            FundTopup.status == "counted",
            FundTopup.day >= starts[0],
            FundTopup.day < until,
        )
        .group_by(year, month)
    ):
        added[(int(in_year), int(in_month))] = int(total)
    return [
        Month(start, added[(start.year, start.month)], spent[(start.year, start.month)])
        for start in starts
    ]


def days_left(session: Session, fund_id: UUID, left_minor: int, today: date) -> int | None:
    """About how long the money lasts at the pace of the last two weeks, or None when it is too
    early to say. FinBoy's own sum, never a model's."""
    if left_minor <= 0:
        return None
    first = session.scalar(select(func.min(Transaction.occurred_at)).where(*_spending(fund_id)))
    if first is None:
        return None
    since = max(first.astimezone(IST).date(), today - timedelta(days=PACE_DAYS - 1))
    span = (today - since).days + 1
    spent, entries = _spent_between(session, fund_id, since, today)
    if span < PACE_FROM or entries < PACE_FROM or spent <= 0:
        return None
    return min(left_minor * span // spent, LASTS_AT_MOST)


def automatic_low(session: Session, fund_id: UUID) -> int | None:
    """A fifth of the last money added, at most ₹10,000, in whole rupees."""
    last = session.scalar(
        select(FundTopup.amount_minor)
        .where(FundTopup.fund_id == fund_id, FundTopup.status == "counted")
        .order_by(FundTopup.day.desc(), FundTopup.created_at.desc())
        .limit(1)
    )
    if last is None:
        return None
    return max(min(last // LOW_SHARE, LOW_AT_MOST) // 100 * 100, 100)


def low_limit(session: Session, fund: Fund) -> int | None:
    return fund.low_minor or automatic_low(session, fund.id)


def entries(session: Session, fund_id: UUID) -> int:
    """How many entries the family has made in this fund, in any state: Undo can't hand a free
    one back."""
    return (
        session.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(Transaction.fund_id == fund_id, Transaction.dataset == "household")
        )
        or 0
    )
