""" "list" on WhatsApp: the household's entries by date, in the chat (SCRUM-33).

"list", "list yesterday", "ഇന്നത്തെ ലിസ്റ്റ്": only a whole message that asks for one counts
(`asking.py`). Newest day first, each with its total by the money engine's own rule, and at most
20 entries; "excel" has the rest. It shows what the Transactions page shows, and like "excel" it
is free for every household (docs/day-two-round/contract.md).
"""

import logging
import re
from datetime import date, datetime, time, timedelta
from itertools import groupby
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from finboy.core.clock import IST, today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.money import merchants
from finboy.services.money.engine import (
    PeriodSpec,
    TransactionView,
    calculate_summary,
    period_dates,
    transaction_views,
)
from finboy.services.ux.records import RecordFilters, conditions_for
from finboy.services.whatsapp import asking

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
MAX_ENTRIES = 20
OPEN = ("confirmed", "needs_review")
LIST = asking.words(
    "list lists listing entries records",
    "लिस्ट सूची एंट्री एंट्रियाँ एंट्रियां",
    "ലിസ്റ്റ് എൻട്രി എൻട്രികൾ",
)
SHOWING = asking.words(
    "show see view",
    "दिखाओ दिखाइए दिखा दिखाएँ",
    "dikhao dikhaiye dikha",
    "കാണിക്കൂ കാണിക്കാമോ കാണിക്ക് കാണണം",
    "kaanikku kaanikkoo kanikku kanikkoo kaanikkamo",
)
# The list is always by date, so asking for that adds nothing: "date wise list".
_BY_DATE = re.compile(
    "|".join(
        re.escape(asking.clean(phrase))
        for phrase in (
            *("date wise", "date-wise", "datewise", "day wise", "day-wise", "daywise"),
            *("by date", "by day", "तारीख के हिसाब से", "दिन के हिसाब से"),
            *("തീയതി അനുസരിച്ചുള്ള", "തീയതി അനുസരിച്ച്", "തിയതി അനുസരിച്ച്"),
        )
    )
)


def command(text: str, today: date) -> asking.Asked | None:
    """The time to list when the whole message asks for a list, else None."""
    plain = _BY_DATE.sub(" ", asking.clean(text))
    return asking.asked_for(plain, today, LIST, SHOWING)


def send(conversation: Conversation, asked: asking.Asked) -> str | None:
    session, words, today = conversation.session, conversation.words, today_ist()
    user_id, start, end = conversation.binding.user_id, None, today
    if asked.period != "all":
        start, end = period_dates(asked.period, today)
    conditions, count = _found(session, user_id, start, end)
    if not count and start is not None and not asked.said:
        # In the first days of a month, last month's list is the useful one, as with "excel".
        last = start - timedelta(days=1)
        conditions, count = _found(session, user_id, last.replace(day=1), last)
    logger.info("records.listed", extra={"stage": "whatsapp", "count": count})
    if not count:
        session.rollback()
        text = words.TODAY_EMPTY if start == today else words.LIST_EMPTY
        return conversation.done(conversation.send(text))
    newest = session.scalars(
        select(Transaction)
        .where(*conditions)
        .order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
        .limit(MAX_ENTRIES)
    ).all()
    shown = {row.id for row in newest}
    # The oldest day shown may hold more than fits; its total still counts them all.
    oldest = _day(newest[-1].occurred_at)
    whole_days = session.scalars(
        select(Transaction)
        .where(*conditions, Transaction.occurred_at >= datetime.combine(oldest, time.min, IST))
        .order_by(Transaction.occurred_at, Transaction.id)
    ).all()
    views = transaction_views(session, whole_days, user_id=user_id)
    session.rollback()  # hold no read lock while the reply goes out
    days = [(day, list(rows)) for day, rows in groupby(views, lambda view: _day(view.occurred_at))]
    parts = [
        "\n".join(
            [_heading(conversation, day, rows, today)]
            + [_line(conversation, view) for view in rows if view.id in shown]
        )
        for day, rows in reversed(days)
    ]
    if any(view.status == "needs_review" and view.id in shown for view in views):
        parts.append(words.LIST_WAITING)
    if count > len(shown):
        excel = f"excel {asked.said}".strip()
        parts.append(words.LIST_MORE.format(count=count - len(shown), excel=excel))
    sent = conversation.send("📒 " + "\n\n".join(parts))
    if sent:
        conversation.speak(words.LIST_SPEECH)
    return conversation.done(sent)


def _found(
    session: Session, user_id: UUID, start: date | None, end: date
) -> tuple[list[ColumnElement[bool]], int]:
    """What the Transactions page would show for those days (or for all time), and how many."""
    query = (
        RecordFilters(scope="all")
        if start is None
        else RecordFilters(period="range", start=start, end=end)
    )
    found = [*conditions_for(user_id, query), Transaction.status.in_(OPEN)]
    count = session.scalar(select(func.count()).select_from(Transaction).where(*found))
    return found, count or 0


def _day(moment: datetime) -> date:
    return moment.astimezone(IST).date()


def _heading(
    conversation: Conversation, day: date, rows: list[TransactionView], today: date
) -> str:
    """ "*Yesterday* · ₹120 spent", by the rule every other total follows."""
    words = conversation.words
    label = words.day_label(day, today) if (today - day).days < 2 else words.date_label(day)
    total = calculate_summary(
        rows, [], period=PeriodSpec(kind="range", start_date=day, end_date=day), today=today
    )
    out, received = total.confirmed_outflows_minor, total.tracked_income_minor
    return f"*{label}*" + (f" · {words.flow(out, received)}" if out or received else "")


def _line(conversation: Conversation, view: TransactionView) -> str:
    own = view.personal_category.name if view.personal_category is not None else None
    item = (
        view.amount_minor,
        view.direction == "out",
        merchants.shown(view.merchant),
        view.category,
    )
    waiting = " ⚠️" if view.status == "needs_review" else ""
    return conversation.words.entry_line(item, own) + waiting
