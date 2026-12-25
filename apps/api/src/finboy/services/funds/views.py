"""What each person in a Home Fund may see (docs/home-fund-round/contract.md).

The chat, the website, the Excel file, the messages FinBoy sends and Ask all read a fund from
here, so what the payer may see is decided once:

- added, spent and left: always;
- totals by category: unless the home turned them off;
- single entries: only when the home shares them. Until then the payer's totals cover whole
  months, whatever they ask for: one day's total is often one purchase;
- private entries, messages, voice notes and photos: never. A private entry doesn't point to the
  fund, so no query here can reach it.

While the payer's side is paused the payer sees only the money they added themselves. The home
sees its own fund in full and nothing about paying: its view has no plan at all.
"""

import calendar
from datetime import date, datetime, timedelta
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from finboy.core.clock import IST, today_ist
from finboy.core.config import Settings
from finboy.db.models.funds import FundMember, FundTopup
from finboy.db.models.ledger import Transaction
from finboy.services.funds import access, members, totals
from finboy.services.funds.members import Role, Seat
from finboy.services.ingestion.types import Category
from finboy.services.money import merchants
from finboy.services.money.engine import CategoryTotal, PeriodSpec, _transactions, period_dates

MONTHS = 6
TOPUPS = 50
ENTRIES = 200
WEEK = timedelta(days=6)  # with its last day, seven


class BalanceView(BaseModel):
    added_minor: int
    spent_minor: int
    left_minor: int
    # Before any money is added there is only what was spent, nothing to be left.
    known: bool


class PeriodView(BaseModel):
    start: date
    end: date
    added_minor: int
    spent_minor: int
    # None: the home keeps its category totals to itself.
    categories: list[CategoryTotal] | None


class MonthView(BaseModel):
    start: date
    added_minor: int
    spent_minor: int


class TopupView(BaseModel):
    id: UUID
    day: date
    amount_minor: int
    foreign: str | None = None  # "2,000 AED", as it was said
    mine: bool
    waiting: bool  # FinBoy asked whether it is money already added


class EntryView(BaseModel):
    day: date
    payee: str | None
    category: Category
    amount_minor: int
    money_back: bool


class LowView(BaseModel):
    limit_minor: int | None
    automatic: bool
    low: bool


class MessagesView(BaseModel):
    """The two messages the payer gets, and whether each is on."""

    low: bool
    weekly: bool


class SharesView(BaseModel):
    categories: bool
    entries: bool


class InviteView(BaseModel):
    expires_at: datetime


class PayView(BaseModel):
    """The payer's plan. A home's view never has one."""

    state: access.State
    start_due: bool  # show the card that starts the free month


class FundView(BaseModel):
    role: Role
    joined: bool  # the other person is here
    paused: bool = False
    my_name: str | None = None
    other_name: str | None = None
    started_on: date
    balance: BalanceView | None = None
    days_left: int | None = None
    low: LowView | None = None
    period: PeriodView | None = None
    months: list[MonthView] = Field(default_factory=list)
    topups: list[TopupView] = Field(default_factory=list)
    # None: the home doesn't share its entries. The home reads its own on Transactions.
    entries: list[EntryView] | None = None
    shares: SharesView
    messages: MessagesView | None = None  # the payer's own settings
    invite: InviteView | None = None
    plan: PayView | None = None


def look(
    session: Session,
    settings: Settings,
    seat: Seat,
    spec: PeriodSpec | None = None,
    *,
    today: date | None = None,
) -> FundView:
    """The fund as this person may see it."""
    spec, today = spec or PeriodSpec(), today or today_ist()
    invites = members.open_invites(session, seat.fund.id) if seat.other is None else []
    home = seat.home
    if seat.role == "payer" and not (home and home.shares_entries):
        spec = _whole_months(spec, today)
    view = FundView(
        role=seat.role,
        joined=seat.other is not None,
        my_name=members.shown_name(session, seat.me),
        other_name=members.shown_name(session, seat.other) if seat.other else None,
        started_on=seat.fund.created_at.astimezone(IST).date(),
        shares=SharesView(
            categories=home.shares_categories if home else True,
            entries=home.shares_entries if home else False,
        ),
        invite=InviteView(expires_at=invites[0].expires_at) if invites else None,
    )
    if seat.role == "payer":
        view.messages = MessagesView(low=seat.fund.low_alerts, weekly=seat.fund.weekly)
        allowed = access.for_payer(session, settings, seat)
        view.plan = PayView(state=allowed.state, start_due=allowed.card_due)
        if not allowed.open:
            view.paused = True
            view.topups = _topups(session, seat, mine_only=True)
            return view
    _figures(session, seat, view, spec, today)
    return view


def _whole_months(spec: PeriodSpec, today: date) -> PeriodSpec:
    """The months a period touches, from their first day to their last."""
    start, end = period_dates(spec, today)
    last = calendar.monthrange(end.year, end.month)[1]
    return PeriodSpec(kind="range", start_date=start.replace(day=1), end_date=end.replace(day=last))


def _figures(session: Session, seat: Seat, view: FundView, spec: PeriodSpec, today: date) -> None:
    fund, home = seat.fund, seat.home
    found = totals.balance(session, fund.id)
    view.balance = BalanceView(
        added_minor=found.added_minor,
        spent_minor=found.spent_minor,
        left_minor=found.left_minor,
        known=found.known,
    )
    view.days_left = totals.days_left(session, fund.id, found.left_minor, today)
    limit = totals.low_limit(session, fund)
    view.low = LowView(
        limit_minor=limit,
        automatic=fund.low_minor is None,
        low=limit is not None and found.known and found.left_minor <= limit,
    )
    during = totals.period(session, fund.id, home.user_id if home else None, spec)
    see_categories = seat.role == "home" or view.shares.categories
    view.period = PeriodView(
        start=during.start,
        end=during.end,
        added_minor=during.added_minor,
        spent_minor=during.spent_minor,
        categories=during.categories if see_categories else None,
    )
    view.months = [
        MonthView(start=month.start, added_minor=month.added_minor, spent_minor=month.spent_minor)
        for month in totals.months(session, fund.id, MONTHS, max(during.end, today))
    ]
    view.topups = _topups(session, seat)
    if seat.role == "payer" and home is not None and view.shares.entries:
        view.entries = shared_entries(session, seat, spec)


def _topups(session: Session, seat: Seat, *, mine_only: bool = False) -> list[TopupView]:
    query = select(FundTopup).where(
        FundTopup.fund_id == seat.fund.id, FundTopup.status.in_(("counted", "asked"))
    )
    if mine_only:
        query = query.where(FundTopup.added_by == seat.role)
    rows = session.scalars(
        query.order_by(FundTopup.day.desc(), FundTopup.created_at.desc()).limit(TOPUPS)
    )
    return [
        TopupView(
            id=row.id,
            day=row.day,
            amount_minor=row.amount_minor,
            foreign=foreign_text(row),
            mine=row.added_by == seat.role,
            waiting=row.status == "asked",
        )
        for row in rows
    ]


def foreign_text(topup: FundTopup) -> str | None:
    """ "2,000 AED": the amount sent abroad, as a note beside the rupees."""
    if topup.foreign_amount is None or topup.foreign_currency is None:
        return None
    amount = f"{topup.foreign_amount:,.2f}".removesuffix(".00")
    return f"{amount} {topup.foreign_currency}"


def exported(session: Session, user_id: UUID) -> list[dict[str, object]]:
    """Every Home Fund this person is or was in, for their own copy of their data: their side of it
    and the money they added. Nothing of the other person's, whether or not the fund is open."""
    rows = session.scalars(
        select(FundMember).where(FundMember.user_id == user_id).order_by(FundMember.joined_at)
    ).all()
    found = []
    for me in rows:
        added = session.scalars(
            select(FundTopup)
            .where(FundTopup.fund_id == me.fund_id, FundTopup.added_by == me.role)
            .order_by(FundTopup.day, FundTopup.created_at)
        )
        item: dict[str, object] = {
            "role": me.role,
            "name": me.name,
            "joined_at": me.joined_at.isoformat(),
            "left_at": me.left_at.isoformat() if me.left_at else None,
            "money_added": [
                {
                    "day": row.day.isoformat(),
                    "amount_minor": row.amount_minor,
                    "foreign": foreign_text(row),
                    "status": row.status,
                }
                for row in added
            ],
        }
        if me.role == "home":
            item["shares"] = {"categories": me.shares_categories, "entries": me.shares_entries}
        found.append(item)
    return found


def shared_entries(session: Session, seat: Seat, spec: PeriodSpec) -> list[EntryView]:
    """The home's entries paid from the fund, newest first, for a payer it shares them with."""
    home = seat.home
    if home is None or not home.shares_entries:
        return []
    start, end = period_dates(spec, today_ist())
    rows = session.scalars(
        _transactions(home.user_id, start, end)
        .where(
            Transaction.fund_id == seat.fund.id,
            Transaction.status == "confirmed",
            Transaction.kind != "transfer",
            or_(Transaction.direction == "out", Transaction.kind.in_(("refund", "reversal"))),
        )
        .order_by(None)
        .order_by(Transaction.occurred_at.desc(), Transaction.id)
        .limit(ENTRIES)
    )
    return [
        EntryView(
            day=row.occurred_at.astimezone(IST).date(),
            payee=merchants.shown(row.merchant),
            category=row.category,  # type: ignore[arg-type]
            amount_minor=row.amount_minor,
            money_back=row.direction == "in",
        )
        for row in rows
    ]


class WeekView(BaseModel):
    """What the payer's weekly summary says."""

    added_minor: int
    spent_minor: int
    left_minor: int
    biggest: Category | None  # None as well when the home doesn't share its categories


def week(session: Session, seat: Seat, end: date) -> WeekView:
    """The seven days ending on `end`, from the same view the payer's page has."""
    home = seat.home
    spec = PeriodSpec(kind="range", start_date=end - WEEK, end_date=end)
    during = totals.period(session, seat.fund.id, home.user_id if home else None, spec)
    shown = during.categories if home is not None and home.shares_categories else []
    return WeekView(
        added_minor=during.added_minor,
        spent_minor=during.spent_minor,
        left_minor=totals.balance(session, seat.fund.id).left_minor,
        biggest=next((item.category for item in shown if item.amount_minor > 0), None),
    )
