""" "excel" on WhatsApp: the household's entries as a file in the chat (SCRUM-81).

Only a whole message that asks for a file counts ("excel", "send me november excel", "എക്സൽ
അയക്കൂ"), so "excel course 500" is still an entry. The file covers this month unless the message
names another time. It is made on request and never stored by FinBoy; WhatsApp needs it uploaded
to Meta, which keeps uploads for up to 30 days (docs/next-ad-round/contract.md).
"""

import logging
import re
from datetime import date, timedelta
from typing import TYPE_CHECKING, Literal

from sqlalchemy import func, select

from finboy.core.clock import IST, today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.assistant.periods import normalized, read_period, whole_month
from finboy.services.money.engine import PeriodSpec, period_dates
from finboy.services.money.personal_categories import key
from finboy.services.ux import export
from finboy.services.ux.state import TaskError
from finboy.services.whatsapp.meta import MetaUnavailable

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
_WORD = re.compile(r"[^\s.,!।?;:()\"'“”‘’]+")


def _clean(text: str) -> str:
    """One spelling per word: Malayalam's legacy letters are read as the modern ones."""
    return normalized(key(text))


def _set(*lines: str) -> frozenset[str]:
    return frozenset(word for line in lines for word in _clean(line).split())


FILE = _set(
    "excel xlsx xls csv spreadsheet export",
    "एक्सेल एक्सल सीएसवी",
    "എക്സൽ എക്സെൽ സിഎസ്‌വി",
)
ASKING = _set(
    "can could you please pls send share give get make download want need me my the a an as in of",
    "for to file sheet statement report entries records list data money finboy",
    "भेजो भेजिए भेजें भेज दो दें दीजिए दे चाहिए मुझे मेरी मेरा मेरे की का के में शीट फ़ाइल फाइल",
    "bhejo bhej do dena chahiye mujhe meri mera ka ki ke mein me",
    "അയക്കൂ അയയ്ക്കൂ അയക്കാമോ അയയ്ക്കാമോ തരൂ തരാമോ വേണം എനിക്ക് എന്റെ ഒരു ഷീറ്റ് ഫയൽ ആയി",
    "ayakku ayakkoo tharu tharoo tharamo venam enikku ente oru aayi",
)
EVERYTHING = _set("all everything full complete सब सारी सारा पूरी पूरा മുഴുവൻ എല്ലാം muzhuvan ellam")
# Words that only name a time; `read_period` says which one.
TIMES = _set(
    "this last previous past month months week weeks year years days day today yesterday",
    "इस पिछले महीने महीना हफ़्ते हफ्ते साल दिन आज का is pichle mahine hafte saal din aaj",
    "ഈ കഴിഞ്ഞ മാസം മാസത്തെ മാസങ്ങളിലെ ആഴ്ച ആഴ്ചത്തെ വർഷം വർഷത്തെ ദിവസം ദിവസത്തെ ഇന്ന് ഇന്നത്തെ",
    "ee kazhinja masam masathe aazhcha varsham divasam innu innathe",
)


def command(text: str, today: date) -> PeriodSpec | Literal["all"] | None:
    """The time to export when the whole message asks for a file, else None."""
    words = [word for word in _WORD.findall(_clean(text)) if word not in ASKING]
    if not any(word in FILE for word in words):
        return None
    rest = [word for word in words if word not in FILE]
    if not rest:
        return PeriodSpec()
    if all(word in EVERYTHING for word in rest):
        return "all"
    said = " ".join(rest)
    if re.fullmatch(r"20\d{2}", said):
        said = f"in {said}"
    if any(word not in TIMES and not _dated(word, today) for word in rest):
        return None
    return read_period(said, today).period


def _dated(word: str, today: date) -> bool:
    """A month's name, a year or the small number in "last 3 months"."""
    if re.fullmatch(r"20\d{2}|\d{1,2}", word):
        return True
    return read_period(word, today).period is not None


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
