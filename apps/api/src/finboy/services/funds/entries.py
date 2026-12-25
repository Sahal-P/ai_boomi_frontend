"""Which of the home's own entries are paid from the Home Fund.

New spending, and refunds of it, go in unless the home says "personal". Private means it wasn't
paid from the fund: the balance stays the same and the payer never sees it. Imported statements and
email stay out, because nobody chose to share them. Entries are always the home's own records.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from finboy.core.clock import now_ist
from finboy.core.config import Settings
from finboy.db.models.ledger import Transaction
from finboy.services.funds.members import Seat, seat_for
from finboy.services.ledger.reconcile import _lock_fields, revision


def counts(row: Transaction) -> bool:
    """Spending, or money back from it: never income or a transfer."""
    return row.kind in {"refund", "reversal"} or (row.direction == "out" and row.kind != "transfer")


def place(session: Session, settings: Settings, user_id: UUID, entry_id: UUID) -> None:
    """A new entry of the person at home is paid from their open fund. The caller commits."""
    seat = seat_for(session, settings, user_id)
    if seat is None or seat.role != "home":
        return
    row = session.get(Transaction, entry_id)
    if row is not None and row.user_id == user_id and row.fund_id is None and counts(row):
        row.fund_id = seat.fund.id
        session.flush()


def mine(session: Session, seat: Seat, entry_id: UUID | None) -> Transaction | None:
    """One of the home's own entries, locked; None for the payer or for another household's."""
    if seat.role != "home" or entry_id is None:
        return None
    return session.scalar(
        select(Transaction)
        .where(
            Transaction.id == entry_id,
            Transaction.user_id == seat.me.user_id,
            Transaction.dataset == "household",
        )
        .with_for_update()
    )


def set_private(session: Session, seat: Seat, row: Transaction, private: bool) -> None:
    """The home's own choice, kept in the entry's history. The caller commits."""
    new = None if private else seat.fund.id
    if row.fund_id == new:
        return
    revision(
        session,
        row,
        "fund_id",
        str(row.fund_id) if row.fund_id else None,
        str(new) if new else None,
        reason="user_correction",
        changed_by="user",
    )
    row.fund_id = new
    _lock_fields(session, row, {"fund_id"}, "user_correction")
    row.updated_at = now_ist()
    session.flush()
