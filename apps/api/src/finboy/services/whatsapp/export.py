""" "excel" on WhatsApp: the household's entries as a file in the chat (SCRUM-81).

Only a whole message that asks for a file counts ("excel", "send me november excel", "എക്സൽ
അയക്കൂ"), so "excel course 500" is still an entry. The file covers this month unless the message
names another time. It is made on request and never stored by FinBoy; WhatsApp needs it uploaded
to Meta, which keeps uploads for up to 30 days (docs/next-ad-round/contract.md).
"""

import logging
from datetime import date, timedelta
from typing import TYPE_CHECKING, Literal

from sqlalchemy import func, select

from finboy.core.clock import IST, today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.assistant.periods import whole_month
from finboy.services.money.engine import PeriodSpec, period_dates
from finboy.services.ux import export
from finboy.services.ux.state import TaskError
from finboy.services.whatsapp import asking
from finboy.services.whatsapp.meta import MetaUnavailable

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
FILE = asking.words(
    "excel xlsx xls csv spreadsheet export",
    "एक्सेल एक्सल सीएसवी",
    "എക്സൽ എക്സെൽ സിഎസ്‌വി",
)


def command(text: str, today: date) -> PeriodSpec | Literal["all"] | None:
    """The time to export when the whole message asks for a file, else None."""
    asked = asking.asked_for(text, today, FILE)
    return asked.period if asked is not None else None


def send(conversation: Conversation, wanted: PeriodSpec | Literal["all"]) -> str | None:
    session, words, today = conversation.session, conversation.words, today_ist()
    try:
        start, end = _first(conversation), today
        if wanted == "all":
            made = _file(conversation, export.ExportQuery(scope="all"))
        else:
            start, end = period_dates(wanted, today)
            made = _file(conversation, _between(start, end))
            if made.count == 0 and wanted.kind == "current_month":
                # In the first days of a month, last month's file is the useful one.
                last = start - timedelta(days=1)
                before = _file(conversation, _between(last.replace(day=1), last))
                if before.count:
                    start, end, made = last.replace(day=1), last, before
    except TaskError:
        session.rollback()
        return conversation.done(conversation.send(words.UNAVAILABLE), "export_unavailable")
    session.rollback()  # hold no read lock while Meta takes the file
    label = words.export_period(start, end)
    if made.count == 0:
        return conversation.done(conversation.send(words.export_empty(label)))
    try:
        media_id = conversation.client.upload_document(made.data, made.filename, made.media_type)
    except MetaUnavailable:
        return conversation.done(conversation.send(words.UNAVAILABLE), "export_unavailable")
    logger.info("records.exported", extra={"stage": "whatsapp", "count": made.count})
    ready = words.export_ready(label, made.count)
    return conversation.done(conversation.send(ready, document=(media_id, made.filename)))


def _first(conversation: Conversation) -> date:
    """The day of the household's first entry, for the words that go with "all"."""
    first = conversation.session.scalar(
        select(func.min(Transaction.occurred_at)).where(
            Transaction.user_id == conversation.binding.user_id,
            Transaction.dataset == "household",
            Transaction.status.in_(("confirmed", "needs_review")),
        )
    )
    return first.astimezone(IST).date() if first is not None else today_ist()


def _between(start: date, end: date) -> export.ExportQuery:
    if whole_month(start, end):
        return export.ExportQuery(period="month", year=start.year, month=start.month)
    return export.ExportQuery(period="range", start=start, end=end)


def _file(conversation: Conversation, query: export.ExportQuery) -> export.ExportFile:
    return export.make(conversation.session, user_id=conversation.binding.user_id, query=query)
