"""Who is in a Home Fund: starting, inviting, joining and leaving.

One payer and one home per fund, and one open fund per person: the database holds both rules, so
two people can't take the same place at the same moment. An invitation is a one-time code that the
inviter forwards themselves; only its keyed digest is kept. Closing a fund ends both memberships at
once, so nobody sees anything of the other's from that moment. Callers commit.
"""

import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finboy.core.access import keyed_digest
from finboy.core.config import Settings
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundInvite, FundMember, FundTopup
from finboy.services.accounts.login import ALPHABET

Role = Literal["payer", "home"]
Source = Literal["chat", "page", "offer"]
ClosedBy = Literal["payer", "home", "admin"]
OTHER: dict[str, Role] = {"payer": "home", "home": "payer"}
INVITE_LASTS = timedelta(days=7)
# Several may be out at once, so an older message a family member finds still works. The oldest
# stops working when there are more.
OPEN_INVITES = 5
NAME_LIMIT = 24
CODE = re.compile(
    r"(?:^|\s)([2-9a-hj-np-z]{5})[-–]([2-9a-hj-np-z]{5})\s*[.!।]?\s*$",
    re.IGNORECASE,
)


class FundError(Exception):
    """A fixed reason: `in_a_fund`, `no_place`, `gone`."""

    def __init__(self, code: Literal["in_a_fund", "no_place", "gone"]) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Seat:
    """One person's place in an open fund, and the other person's when there is one."""

    fund: Fund
    me: FundMember
    other: FundMember | None

    @property
    def role(self) -> Role:
        return "payer" if self.me.role == "payer" else "home"

    @property
    def payer(self) -> FundMember | None:
        return self.me if self.role == "payer" else self.other

    @property
    def home(self) -> FundMember | None:
        return self.me if self.role == "home" else self.other


def seat(session: Session, user_id: UUID) -> Seat | None:
    """This person's open fund, if any."""
    me = session.scalar(
        select(FundMember).where(FundMember.user_id == user_id, FundMember.left_at.is_(None))
    )
    if me is None:
        return None
    fund = session.get(Fund, me.fund_id)
    if fund is None or fund.closed_at is not None:
        return None
    other = session.scalar(
        select(FundMember).where(
            FundMember.fund_id == fund.id, FundMember.id != me.id, FundMember.left_at.is_(None)
        )
    )
    return Seat(fund, me, other)


def seat_for(session: Session, settings: Settings, user_id: UUID) -> Seat | None:
    """As `seat`, while the Home Fund is switched on."""
    return seat(session, user_id) if settings.home_fund_enabled else None


def start(session: Session, user_id: UUID, role: Role, source: Source) -> Seat:
    fund = Fund(id=uuid4(), source=source, low_alerts=True, weekly=True, free=False)
    me = FundMember(
        id=uuid4(),
        fund_id=fund.id,
        user_id=user_id,
        role=role,
        shares_categories=True,
        shares_entries=False,
        joined_at=datetime.now(UTC),
    )
    try:
        with session.begin_nested():
            session.add(fund)
            session.flush()
            session.add(me)
            session.flush()
    except IntegrityError:
        raise FundError("in_a_fund") from None
    return Seat(fund, me, None)


def clean_name(text: str) -> str | None:
    """A name someone typed for the other person to see: up to three words of letters, in any
    script. None for anything that reads like something else, such as "chai 20" or a question."""
    name = " ".join(text.replace("*", " ").split()).strip(" .,!।")
    if not 1 <= len(name) <= NAME_LIMIT or len(name.split()) > 3:
        return None
    if any(character.isdigit() or character in "?？@/:;₹" for character in name):
        return None
    return name if any(character.isalpha() for character in name) else None


def rename(seat: Seat, name: str) -> None:
    seat.me.name = name


def shown_name(session: Session, member: FundMember) -> str | None:
    """What the other person calls them: the name typed for the fund, else the household's own
    name from the website when it is short enough."""
    if member.name:
        return member.name
    known = session.scalar(select(User.display_name).where(User.id == member.user_id))
    return clean_name(known) if known else None


# --- Invitations -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Invitation:
    id: UUID
    code: str
    expires_at: datetime


def new_code() -> str:
    raw = "".join(secrets.choice(ALPHABET) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


def read_code(text: str | None) -> str | None:
    """The invitation code at the end of a message ("Join Home Fund K7Q2M-XP4RT"), else None."""
    if not text or len(text) > 160:
        return None
    found = CODE.search(text)
    return f"{found[1]}-{found[2]}".upper() if found else None


def digest(settings: Settings, code: str) -> str:
    return keyed_digest(settings, "fund-invite", code)


def _live(now: datetime):
    return (
        FundInvite.used_at.is_(None),
        FundInvite.cancelled_at.is_(None),
        FundInvite.expires_at > now,
    )


def invite(session: Session, settings: Settings, seat: Seat, language: str) -> Invitation:
    """A new one-time invitation for the empty place."""
    if seat.other is not None:
        raise FundError("no_place")
    now = datetime.now(UTC)
    older = session.scalars(
        select(FundInvite)
        .where(FundInvite.fund_id == seat.fund.id, *_live(now))
        .order_by(FundInvite.created_at.desc())
    ).all()
    for extra in older[OPEN_INVITES - 1 :]:
        extra.cancelled_at = now
    code = new_code()
    row = FundInvite(
        id=uuid4(),
        fund_id=seat.fund.id,
        role=OTHER[seat.role],
        language=language,
        code_digest=digest(settings, code),
        created_at=now,
        expires_at=now + INVITE_LASTS,
    )
    session.add(row)
    session.flush()
    return Invitation(row.id, code, row.expires_at)


def open_invites(session: Session, fund_id: UUID) -> list[FundInvite]:
    return list(
        session.scalars(
            select(FundInvite)
            .where(FundInvite.fund_id == fund_id, *_live(datetime.now(UTC)))
            .order_by(FundInvite.created_at.desc())
        )
    )


def invited_language(session: Session, fund_id: UUID) -> str | None:
    """The language the last invitation was written in, whatever became of it."""
    return session.scalar(
        select(FundInvite.language)
        .where(FundInvite.fund_id == fund_id)
        .order_by(FundInvite.created_at.desc())
        .limit(1)
    )


def cancel_invites(session: Session, fund_id: UUID) -> int:
    now = datetime.now(UTC)
    done = session.execute(
        update(FundInvite)
        .where(FundInvite.fund_id == fund_id, *_live(now))
        .values(cancelled_at=now)
    )
    return done.rowcount or 0


@dataclass(frozen=True)
class Found:
    """An invitation someone sent, and whether this person can take it."""

    state: Literal["open", "gone", "own", "in_a_fund"]
    invite: FundInvite | None = None
    inviter: FundMember | None = None


def _check(session: Session, invite: FundInvite | None, user_id: UUID) -> Found:
    now = datetime.now(UTC)
    if invite is None:
        return Found("gone")
    inviter = session.scalar(
        select(FundMember).where(
            FundMember.fund_id == invite.fund_id,
            FundMember.role == OTHER[invite.role],
            FundMember.left_at.is_(None),
        )
    )
    if inviter is not None and inviter.user_id == user_id:
        return Found("own", invite, inviter)
    expires = (
        invite.expires_at if invite.expires_at.tzinfo else invite.expires_at.replace(tzinfo=UTC)
    )
    taken = session.scalar(
        select(FundMember.id).where(
            FundMember.fund_id == invite.fund_id,
            FundMember.role == invite.role,
            FundMember.left_at.is_(None),
        )
    )
    if (
        invite.used_at is not None
        or invite.cancelled_at is not None
        or expires <= now
        or inviter is None
        or taken is not None
    ):
        return Found("gone", invite)
    if seat(session, user_id) is not None:
        return Found("in_a_fund", invite, inviter)
    return Found("open", invite, inviter)


def find(session: Session, settings: Settings, code: str, user_id: UUID) -> Found:
    row = session.scalar(select(FundInvite).where(FundInvite.code_digest == digest(settings, code)))
    return _check(session, row, user_id)


def join(session: Session, invite_id: UUID, user_id: UUID) -> Seat:
    """Take the place. The invitation is locked, so of two people only the first gets it."""
    row = session.scalar(select(FundInvite).where(FundInvite.id == invite_id).with_for_update())
    found = _check(session, row, user_id)
    if found.state == "in_a_fund":
        raise FundError("in_a_fund")
    if found.state != "open" or row is None:
        raise FundError("gone")
    now = datetime.now(UTC)
    try:
        with session.begin_nested():
            session.add(
                FundMember(
                    id=uuid4(),
                    fund_id=row.fund_id,
                    user_id=user_id,
                    role=row.role,
                    shares_categories=True,
                    shares_entries=False,
                    joined_at=now,
                )
            )
            session.flush()
    except IntegrityError:
        raise FundError("gone") from None
    row.used_at, row.used_by = now, user_id
    session.flush()
    cancel_invites(session, row.fund_id)
    joined = seat(session, user_id)
    if joined is None:
        raise FundError("gone")
    return joined


# --- Leaving -----------------------------------------------------------------------------------


def close(session: Session, fund_id: UUID, by: ClosedBy) -> bool:
    """End a fund for both people. The home keeps its diary; nothing is deleted."""
    now = datetime.now(UTC)
    fund = session.get(Fund, fund_id, with_for_update=True)
    if fund is None or fund.closed_at is not None:
        return False
    fund.closed_at, fund.closed_by = now, by
    session.execute(
        update(FundMember)
        .where(FundMember.fund_id == fund_id, FundMember.left_at.is_(None))
        .values(left_at=now)
    )
    cancel_invites(session, fund_id)
    session.flush()
    return True


def erase(session: Session, user_id: UUID) -> int:
    """Someone's account is going, which ends their fund like leaving does. The home holds the
    fund, so the money added goes with the home's account. The other person keeps only a closed
    fund without a name, a figure or an entry in it."""
    rows = session.scalars(select(FundMember).where(FundMember.user_id == user_id)).all()
    for row in rows:
        if row.left_at is None:
            close(session, row.fund_id, "payer" if row.role == "payer" else "home")
        if row.role == "home":
            session.execute(delete(FundTopup).where(FundTopup.fund_id == row.fund_id))
        session.delete(row)
    session.flush()
    return len(rows)


ENDED_FOR = timedelta(days=30)


def _last_closed(session: Session, user_id: UUID) -> tuple[Fund, FundMember] | None:
    row = session.execute(
        select(Fund, FundMember)
        .join(FundMember, FundMember.fund_id == Fund.id)
        .where(
            FundMember.user_id == user_id,
            Fund.closed_at.is_not(None),
            Fund.closed_at > datetime.now(UTC) - ENDED_FOR,
        )
        .order_by(Fund.closed_at.desc())
        .limit(1)
    ).first()
    return (row[0], row[1]) if row is not None and row[0].closed_by != row[1].role else None


def last_closed(session: Session, user_id: UUID) -> Fund | None:
    """The fund someone else ended in the last 30 days, so FinBoy can say what happened."""
    found = _last_closed(session, user_id)
    return found[0] if found is not None else None


def untold(session: Session, user_id: UUID) -> tuple[Fund, FundMember] | None:
    """The same, while this person hasn't been told in the chat."""
    found = _last_closed(session, user_id)
    return found if found is not None and found[1].ended_told_at is None else None


def told_ended(session: Session, user_id: UUID) -> None:
    """They have been told now; once is enough. The caller commits."""
    found = untold(session, user_id)
    if found is not None:
        found[1].ended_told_at = datetime.now(UTC)
