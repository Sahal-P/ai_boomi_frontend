""" "clear today" on WhatsApp: take today's entries out in one tap, and put them back (SCRUM-34).

The household confirms on a card that says how many entries and how much money. Nothing is
deleted: each entry is rejected through a versioned decision, stops counting, and can be put back
for a day, one waiting for a check to that state. Only entries the household typed, said or
photographed go; one that an import also holds stays. Entries that changed after the card was
sent are left alone, and FinBoy says so (docs/day-two-round/contract.md).
"""

import logging
import re
from datetime import date
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from finboy.core.clock import today_ist
from finboy.db.models.ledger import EmailSource, ReviewDecision, SourceEvent, Transaction
from finboy.services.ux import decisions
from finboy.services.ux.imports import WHATSAPP_SOURCES
from finboy.services.ux.records import RecordFilters, conditions_for
from finboy.services.ux.state import TaskError, data_version
from finboy.services.whatsapp import prompts
from finboy.services.whatsapp.asking import clean

if TYPE_CHECKING:
    from finboy.db.models.whatsapp import WhatsAppPrompt
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
_THINGS = "bill|entr(?:y|ies)|record|expense|payment|spend|item|list|data"
_ENGLISH = (
    r"(?:please )?(?:clear|delete|remove|undo|erase|reset) (?:all |everything )?(?:of )?"
    r"(?:my |the )?"
    rf"(?:today(?: all)?(?: (?:{_THINGS})s?)?|(?:{_THINGS})s? (?:from |of |for )?today)(?: please)?"
)
_HINDI = (
    r"आज (?:(?:के|का|की) )?(?:(?:सारे|सारी|सारा|सब|सभी) )?"
    r"(?:(?:बिल|खर्च|खर्चे|रिकॉर्ड|एंट्री|एंट्रियाँ|एंट्रियां|हिसाब) )?"
    r"(?:हटाओ|हटा दो|हटा दें|हटाइए|हटा दीजिए|मिटाओ|मिटा दो|डिलीट करो|डिलीट कर दो|साफ़ करो|साफ करो)"
    r"|aaj (?:(?:ke|ka|ki) )?(?:(?:sab|sare|saare|sari|saari) )?"
    r"(?:(?:bill|kharch|kharche|record|entry|entries|hisab) )?"
    r"(?:hatao|hata do|mitao|mita do|delete karo|delete kar do|clear karo)"
)
_MALAYALAM = (
    r"ഇന്നത്തെ (?:എല്ലാ )?"
    r"(?:(?:എൻട്രികൾ|എൻട്രി|ചെലവുകൾ|ചെലവ്|ബില്ലുകൾ|ബിൽ|കണക്കുകൾ|കണക്ക്|ലിസ്റ്റ്) )?(?:എല്ലാം )?"
    r"(?:കളയൂ|നീക്കൂ|മായ്ക്കൂ|മാറ്റൂ|ഒഴിവാക്കൂ|ഡിലീറ്റ് ചെയ്യൂ|ക്ലിയർ ചെയ്യൂ)"
    r"|innathe (?:ella )?(?:(?:entries|entry|chelavu|chelav|bill|kanakku|kanakk|list) )?"
    r"(?:kalayoo|kalayu|neekkoo|neekku|maattoo|mattoo|delete cheyyoo|delete cheyyu|clear cheyyoo"
    r"|clear cheyyu)"
)
_CLEAR = re.compile("|".join((_ENGLISH, _HINDI, _MALAYALAM)))
_POSSESSIVE = re.compile(r"['’]s\b", re.IGNORECASE)


def command(text: str) -> bool:
    """Whether a whole message asks to clear today: "clear today's bills", "ഇന്നത്തെ എൻട്രികൾ
    മാറ്റൂ". Other days, and "delete everything", still reach Ask."""
    return _CLEAR.fullmatch(clean(_POSSESSIVE.sub("", text)).strip(" .!।?")) is not None


def ask(conversation: Conversation) -> str | None:
    session, binding, words = conversation.session, conversation.binding, conversation.words
    today = today_ist()
    rows = _rows(session, binding.user_id, today)
    if not rows:
        session.rollback()
        return conversation.done(conversation.send(words.TODAY_EMPTY))
    prompt = prompts.open_prompt(
        session, binding, "clear_day", fingerprint=_print(conversation, rows, today)
    )
    text = words.clear_ask(len(rows), *_flow(rows))
    session.commit()
    sent = conversation.send(
        text,
        [
            (prompts.button(prompt, "clearday"), words.CLEAR_YES),
            (prompts.button(prompt, "keepday"), words.CLEAR_NO),
        ],
    )
    if sent:
        conversation.speak(words.CLEAR_ASK_SPEECH)
    return conversation.done(sent)


def choice(conversation: Conversation, prompt: WhatsAppPrompt, picked: str) -> str | None:
    session, binding, words = conversation.session, conversation.binding, conversation.words
    today, seen = today_ist(), prompt.fingerprint
    prompts.answer(prompt)
    if picked == "keepday":
        session.commit()
        return conversation.done(conversation.send(words.CHANGES_DECLINED))
    rows = _rows(session, binding.user_id, today)
    if not rows or _print(conversation, rows, today) != seen:
        session.commit()
        return conversation.done(conversation.send(words.CLEAR_CHANGED), "record_changed")
    ids = [row.id for row in rows]
    session.commit()
    group = prompts.open_prompt(session, binding, "clear_day")
    taken = []
    for transaction_id in ids:
        decision_id = _decide(session, binding.user_id, transaction_id, "reject")
        row = session.get(Transaction, transaction_id)
        if decision_id is None or row is None:
            continue
        taken.append(row)
        prompts.open_prompt(
            session,
            binding,
            "saved",
            transaction_id=transaction_id,
            decision_id=decision_id,
            fingerprint=prompts.record_fingerprint(conversation.config, row),
            group_id=group.id,
        )
    logger.info("records.cleared", extra={"stage": "removed", "count": len(taken)})
    if not taken:
        session.commit()
        return conversation.done(conversation.send(words.CLEAR_CHANGED), "record_changed")
    text = words.removed_many(len(taken), *_flow(taken))
    button = (prompts.button(group, "putback"), words.PUT_ALL_BACK)
    _whats_left(conversation, taken)
    session.commit()
    sent = conversation.send(text, [button])
    if sent:
        conversation.speak(words.REMOVED_SPEECH)
    return conversation.done(sent)


def put_back(conversation: Conversation, prompt: WhatsAppPrompt, _picked: str) -> str | None:
    """Every entry the tap took out and nothing has changed since, as it was before."""
    session, binding, words = conversation.session, conversation.binding, conversation.words
    items = [
        (item.id, item.transaction_id, item.decision_id, item.fingerprint)
        for item in prompts.group(session, binding, prompt.id)
    ]
    prompts.answer(prompt)
    session.commit()
    back = []
    for prompt_id, transaction_id, decision_id, seen in items:
        row = session.get(Transaction, transaction_id) if transaction_id else None
        if (
            row is None
            or row.user_id != binding.user_id
            or row.status != "rejected"
            or prompts.record_fingerprint(conversation.config, row) != seen
        ):
            continue
        waited = _waited(session, decision_id, row.id)
        for action in ("reopen",) if waited else ("reopen", "confirm"):
            if _decide(session, binding.user_id, row.id, action) is None:
                break
        else:
            back.append(row)
            item = prompts.find(session, binding, prompt_id)
            if item is not None:
                prompts.answer(item)
    logger.info("records.cleared", extra={"stage": "put_back", "count": len(back)})
    text = words.put_back_many(len(back), *_flow(back)) if back else words.NOTHING_TO_FIX
    _whats_left(conversation, back)
    session.commit()
    sent = conversation.send(text)
    if sent and back:
        conversation.speak(words.PUT_BACK_DONE.removeprefix("↩️ "))
    return conversation.done(sent, None if back else "record_changed")


def _whats_left(conversation: Conversation, rows: list[Transaction]) -> None:
    """At home in a Home Fund, what's left has just changed."""
    from finboy.services.whatsapp import fund

    if any(row.fund_id is not None for row in rows):
        fund.note(conversation)


def _rows(session: Session, user_id: UUID, today: date) -> list[Transaction]:
    def held(*sources: str, diary: bool):
        named = EmailSource.source.in_(sources)
        return (
            select(SourceEvent.transaction_id)
            .join(EmailSource, EmailSource.id == SourceEvent.email_source_id)
            .where(
                EmailSource.user_id == user_id,
                SourceEvent.transaction_id.is_not(None),
                named if diary else ~named,
            )
        )

    return list(
        session.scalars(
            select(Transaction)
            .where(
                *conditions_for(user_id, RecordFilters(period="range", start=today, end=today)),
                Transaction.status.in_(("confirmed", "needs_review")),
                Transaction.id.in_(held(*WHATSAPP_SOURCES, diary=True)),
                Transaction.id.not_in(held(*WHATSAPP_SOURCES, diary=False)),
            )
            .order_by(Transaction.occurred_at, Transaction.id)
        )
    )


def _print(conversation: Conversation, rows: list[Transaction], today: date) -> str:
    """What the card showed: the day, and each entry exactly as it was."""
    prints = [prompts.record_fingerprint(conversation.config, row) for row in rows]
    return conversation.config.digest("clear_day", "|".join([today.isoformat(), *prints]))


def _flow(rows: list[Transaction]) -> tuple[int, int]:
    """Money out and money in, of entries of any kind."""
    out = sum(row.amount_minor for row in rows if row.direction == "out")
    return out, sum(row.amount_minor for row in rows if row.direction == "in")


def _decide(session: Session, user_id: UUID, transaction_id: UUID, action: str) -> UUID | None:
    try:
        return decisions.decide(
            session,
            user_id=user_id,
            transaction_id=transaction_id,
            request=decisions.DecisionRequest(
                action=action,  # type: ignore[arg-type]
                expected_version=data_version(session, user_id),
            ),
        ).decision_id
    except TaskError:
        return None


def _waited(session: Session, decision_id: UUID | None, transaction_id: UUID) -> bool:
    """Whether the entry was still waiting for a check when it was taken out."""
    decision = session.get(ReviewDecision, decision_id) if decision_id else None
    before = (decision.before_state if decision else {}).get(Transaction.__tablename__, {})
    return before.get(str(transaction_id), {}).get("status") == "needs_review"
