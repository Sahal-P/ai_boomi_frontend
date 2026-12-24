"""How far each household got with starting its free month (SCRUM-89,
docs/trial-setup-round/contract.md).

`trial_setups` holds one row per household: when Start My Free Trial was first sent, the pay page
first opened and Start first tapped, when Razorpay's window was last closed or a payment last
failed, and when Razorpay confirmed the set-up. Reasons are fixed codes, and the browser is a
coarse class read from the User-Agent, which isn't kept. Callers commit.
"""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from finboy.db.models.billing import TrialSetup

Browser = Literal["in_app", "chrome", "samsung", "safari", "other"]
# What Razorpay said about a failed attempt, in our words.
Failure = Literal["cancelled", "declined", "timed_out", "pin", "funds", "other"]
# What the person tapped after closing the window: the payment app didn't open, no to the ₹5, no
# to AutoPay, or later.
Reason = Literal["app", "amount", "autopay", "later"]

_IN_APP = re.compile(r"; wv\)|WhatsApp|Instagram|FBAN/|FBAV/|FB_IAB")
_OTHERS = re.compile(r"Edg|OPR/|Opera|Firefox/|FxiOS/|UCBrowser|MiuiBrowser|DuckDuckGo|HeyTap|Vivo")


def browser(user_agent: str) -> Browser:
    """An app's own browser often can't open a payment app, so it is told apart from a real one."""
    agent = user_agent[:512]
    ios = "iPhone" in agent or "iPad" in agent
    if _IN_APP.search(agent) or (ios and "Safari/" not in agent):
        return "in_app"
    if "SamsungBrowser/" in agent:
        return "samsung"
    if _OTHERS.search(agent):
        return "other"
    if "Chrome/" in agent or "CriOS/" in agent:
        return "chrome"
    return "safari" if "Safari/" in agent else "other"


def _row(session: Session, user_id: UUID, now: datetime) -> TrialSetup:
    session.execute(
        insert(TrialSetup)
        .values(user_id=user_id, created_at=now)
        .on_conflict_do_nothing(index_elements=[TrialSetup.user_id])
    )
    row = session.get(TrialSetup, user_id, with_for_update=True, populate_existing=True)
    assert row is not None
    return row


def card_sent(session: Session, user_id: UUID, now: datetime) -> None:
    _row(session, user_id, now)


def opened(session: Session, user_id: UUID, user_agent: str, now: datetime) -> None:
    row = _row(session, user_id, now)
    row.opened_at = row.opened_at or now
    row.browser = browser(user_agent)


def started(session: Session, user_id: UUID, now: datetime) -> None:
    row = _row(session, user_id, now)
    row.started_at = row.started_at or now


def finished(session: Session, user_id: UUID, now: datetime) -> None:
    row = _row(session, user_id, now)
    row.finished_at = row.finished_at or now


def _unfinished(session: Session, user_id: UUID) -> TrialSetup | None:
    """The page reports only about a window it opened, and nothing once the trial has started."""
    row = session.get(TrialSetup, user_id, with_for_update=True)
    return row if row and row.started_at is not None and row.finished_at is None else None


def closed(session: Session, user_id: UUID, now: datetime) -> None:
    if (row := _unfinished(session, user_id)) is not None:
        row.closed_at = now


def failed(session: Session, user_id: UUID, failure: Failure, now: datetime) -> None:
    if (row := _unfinished(session, user_id)) is not None:
        row.failed_at, row.failure = now, failure


def stopped(session: Session, user_id: UUID, reason: Reason) -> None:
    if (row := _unfinished(session, user_id)) is not None:
        row.reason = reason


@dataclass(frozen=True)
class Totals:
    sent: int
    opened: int
    started: int
    tried: int
    finished: int
    in_app: int
    reasons: dict[Reason, int]
    failures: dict[Failure, int]


def totals(session: Session, since: datetime, households) -> Totals:
    """Counts for households whose card first went out since then. `tried` is anyone Razorpay took
    a payment attempt from, whether it failed or went through."""
    rows = session.scalars(
        select(TrialSetup).where(TrialSetup.created_at >= since, TrialSetup.user_id.in_(households))
    ).all()
    return Totals(
        sent=len(rows),
        opened=sum(row.opened_at is not None for row in rows),
        started=sum(row.started_at is not None for row in rows),
        tried=sum(row.failed_at is not None or row.finished_at is not None for row in rows),
        finished=sum(row.finished_at is not None for row in rows),
        in_app=sum(row.browser == "in_app" for row in rows),
        reasons=dict(Counter(row.reason for row in rows if row.reason)),  # type: ignore[arg-type]
        failures=dict(Counter(row.failure for row in rows if row.failure)),  # type: ignore[arg-type]
    )
