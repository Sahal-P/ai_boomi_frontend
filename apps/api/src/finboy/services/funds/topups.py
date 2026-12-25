"""Money sent home (docs/home-fund-round/contract.md).

It is its own kind of record, never an entry, so it can't be counted as anyone's spending. When
both people log the same rupees within three days, the second waits (`asked`) until they say
whether it is the same money. A person's own entry for the same money, from a screenshot or a
statement, is marked as a transfer: it counts neither as the payer's spending nor as the home's
income. Callers commit.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from finboy.core.clock import IST
from finboy.db.models.funds import FundTopup
from finboy.db.models.ledger import Transaction
from finboy.services.funds.members import OTHER, Role, Seat, seat
from finboy.services.ledger.reconcile import correct_transaction

MAX_MINOR = 1_000_000_000  # ₹1 crore
SAME_DAYS = 3
# What a transfer between two people may have been filed under. A payment FinBoy put under
# groceries or rent went to a shop or a landlord, so it is never taken for money sent home.
UNSORTED = ("remittance", "transfer", "other", "other_income")


@dataclass(frozen=True)
class Foreign:
    """What was sent, as said: "2000 AED". Kept as a note; only rupees are counted."""

    amount: Decimal
    currency: str


@dataclass(frozen=True)
class Added:
    topup: FundTopup
    twin: FundTopup | None  # what the other person already logged, when FinBoy has to ask


def _near(day: date):
    window = timedelta(days=SAME_DAYS)
    return FundTopup.day.between(day - window, day + window)


def twin_of(
    session: Session, fund_id: UUID, role: Role, amount_minor: int, day: date
) -> FundTopup | None:
    """The same rupees logged by the other person around then."""
    return session.scalar(
        select(FundTopup)
        .where(
            FundTopup.fund_id == fund_id,
            FundTopup.status == "counted",
            FundTopup.added_by == OTHER[role],
            FundTopup.amount_minor == amount_minor,
            _near(day),
        )
        .order_by(FundTopup.day.desc(), FundTopup.created_at.desc())
        .limit(1)
    )


def _counted(seat: Seat, topup: FundTopup) -> None:
    topup.status, topup.updated_at = "counted", datetime.now(UTC)
    seat.fund.low_told_at = None  # money came in, so the next low balance is worth a message


def add(
    session: Session,
    seat: Seat,
    amount_minor: int,
    day: date,
    *,
    foreign: Foreign | None = None,
    entry_id: UUID | None = None,
) -> Added:
    if not 0 < amount_minor <= MAX_MINOR:
        raise ValueError("invalid_amount")
    twin = twin_of(session, seat.fund.id, seat.role, amount_minor, day)
    now = datetime.now(UTC)
    topup = FundTopup(
        id=uuid4(),
        fund_id=seat.fund.id,
        added_by=seat.role,
        user_id=seat.me.user_id,
        amount_minor=amount_minor,
        day=day,
        foreign_amount=foreign.amount if foreign else None,
        foreign_currency=foreign.currency if foreign else None,
        status="asked" if twin is not None else "counted",
        created_at=now,
        updated_at=now,
    )
    if entry_id is not None:
        _link(topup, seat.role, entry_id)
    session.add(topup)
    if twin is None:
        _counted(seat, topup)
    session.flush()
    return Added(topup, twin)


def get(session: Session, fund_id: UUID, topup_id: UUID | None) -> FundTopup | None:
    """One top-up of this fund, locked; None for another fund's."""
    if topup_id is None:
        return None
    return session.scalar(
        select(FundTopup)
        .where(FundTopup.id == topup_id, FundTopup.fund_id == fund_id)
        .with_for_update()
    )


def keep_both(session: Session, seat: Seat, topup: FundTopup) -> None:
    """ "No, add it too": it was other money."""
    _counted(seat, topup)
    session.flush()


def same_money(session: Session, seat: Seat, topup: FundTopup) -> None:
    """Counted once: this person's own entry for it, if any, moves to the one already there."""
    twin = twin_of(session, seat.fund.id, seat.role, topup.amount_minor, topup.day)
    entry = topup.sent_entry_id if seat.role == "payer" else topup.received_entry_id
    remove(session, topup)
    if twin is not None and entry is not None:
        _link(topup, seat.role, None)
        _link(twin, seat.role, entry)
    session.flush()


def remove(session: Session, topup: FundTopup) -> None:
    topup.status, topup.updated_at = "removed", datetime.now(UTC)
    session.flush()


def undo(session: Session, seat: Seat, topup: FundTopup) -> None:
    """It wasn't money for the fund after all, so this person's own entry for it counts again:
    family money that went out, or other money that came in."""
    entry = topup.sent_entry_id if seat.role == "payer" else topup.received_entry_id
    remove(session, topup)
    row = session.get(Transaction, entry) if entry is not None else None
    if row is not None and row.user_id == seat.me.user_id and row.kind == "transfer":
        out = row.direction == "out"
        correct_transaction(
            session,
            user_id=seat.me.user_id,
            transaction_id=row.id,
            kind="purchase" if out else "income_other",
            category="remittance" if out else "other_income",
            reason="home_fund",
        )


def restore(session: Session, seat: Seat, topup: FundTopup) -> None:
    entry = topup.sent_entry_id if seat.role == "payer" else topup.received_entry_id
    if entry is not None:
        mark_transfer(session, seat, entry)
    _counted(seat, topup)
    session.flush()


def amend(session: Session, topup: FundTopup, amount_minor: int) -> None:
    """The right rupees. The amount sent abroad stays as it was said."""
    if not 0 < amount_minor <= MAX_MINOR:
        raise ValueError("invalid_amount")
    topup.amount_minor, topup.updated_at = amount_minor, datetime.now(UTC)
    session.flush()


# --- The same money as an entry ----------------------------------------------------------------


def _link(topup: FundTopup, role: Role, entry_id: UUID | None) -> None:
    if role == "payer":
        topup.sent_entry_id = entry_id
    else:
        topup.received_entry_id = entry_id


def _linked(role: Role):
    return FundTopup.sent_entry_id if role == "payer" else FundTopup.received_entry_id


def way(role: Role) -> Literal["out", "in"]:
    """How money for the fund looks in this person's own diary."""
    return "out" if role == "payer" else "in"


def mark_transfer(session: Session, seat: Seat, entry_id: UUID) -> None:
    """The entry is money moving within the family: neither spending nor income. "Arjun 50000",
    read as paid to Arjun, turns into money that came in."""
    row = session.get(Transaction, entry_id)
    wrong = row is not None and row.direction != way(seat.role)
    correct_transaction(
        session,
        user_id=seat.me.user_id,
        transaction_id=entry_id,
        direction=way(seat.role) if wrong else None,
        kind="transfer",
        category="transfer",
        reason="home_fund",
    )


def match(
    session: Session, seat: Seat, row: Transaction, *, names_them: bool = False
) -> FundTopup | None:
    """The money already added that this person's own entry is about: the payer's payment out, or
    the home's money in, of the same rupees around the same day. An entry that names the other
    person can be read either way."""
    if row.kind == "transfer" or row.occurred_at is None:
        return None
    if not names_them and (row.direction != way(seat.role) or row.category not in UNSORTED):
        return None
    return session.scalar(
        select(FundTopup)
        .where(
            FundTopup.fund_id == seat.fund.id,
            FundTopup.status == "counted",
            FundTopup.amount_minor == row.amount_minor,
            _linked(seat.role).is_(None),
            _near(row.occurred_at.astimezone(IST).date()),
        )
        .order_by(FundTopup.day.desc(), FundTopup.created_at.desc())
        .limit(1)
        .with_for_update()
    )


def link(session: Session, seat: Seat, topup: FundTopup, row: Transaction) -> None:
    """This entry is that money: it stops counting on its own."""
    mark_transfer(session, seat, row.id)
    _link(topup, seat.role, row.id)
    topup.updated_at = datetime.now(UTC)
    session.flush()


def settle(session: Session, user_id: UUID) -> int:
    """After an import: entries that are money already added to this person's Home Fund become
    transfers, so a statement can't count it a second time. Nothing for anyone without a fund."""
    mine = seat(session, user_id)
    if mine is None:
        return 0
    amounts = select(FundTopup.amount_minor).where(
        FundTopup.fund_id == mine.fund.id,
        FundTopup.status == "counted",
        _linked(mine.role).is_(None),
    )
    since = datetime.combine(
        mine.fund.created_at.astimezone(IST).date() - timedelta(days=SAME_DAYS),
        datetime.min.time(),
        IST,
    )
    rows = session.scalars(
        select(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.dataset == "household",
            Transaction.status.in_(("confirmed", "needs_review")),
            Transaction.direction == ("out" if mine.role == "payer" else "in"),
            Transaction.kind != "transfer",
            Transaction.category.in_(UNSORTED),
            Transaction.amount_minor.in_(amounts),
            Transaction.occurred_at >= since,
        )
        .order_by(Transaction.occurred_at)
    ).all()
    done = 0
    for row in rows:
        topup = match(session, mine, row)
        if topup is not None:
            link(session, mine, topup, row)
            done += 1
    return done
