"""The Home Fund in the chat (docs/home-fund-round/contract.md): starting, inviting, joining,
money sent, what's left, private entries, settings and leaving.

`route` takes what is about a Home Fund before sign-up and Premium are looked at, so an invited
person joins from their first message and nobody at home is ever stopped by a plan. The diary
(`pilot.py`) asks `take` for voice notes, `prepare` for "personal" and ATM cash, `under` for the
line below a saved entry, and `follow` for what comes after its reply.

Everything about money is read by rules (services/funds/said.py), and every figure comes from
services/funds/views.py or totals.py. Invitation codes are never stored or logged, and logs carry
stages and outcomes only.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time
from threading import Lock
from time import monotonic
from types import ModuleType
from typing import TYPE_CHECKING
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import select

from finboy.core.clock import IST, today_ist
from finboy.db.models.core import User
from finboy.db.models.funds import FundTopup
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppBinding, WhatsAppPrompt
from finboy.services.accounts import households
from finboy.services.funds import access, entries, members, said, topups, totals, views
from finboy.services.funds.members import FundError, Seat
from finboy.services.ingestion.hindi_numbers import only_amount
from finboy.services.money.personal_categories import key
from finboy.services.whatsapp import (
    clearing,
    export,
    fund_english,
    fund_hindi,
    fund_malayalam,
    fund_notices,
    fund_pay,
    listing,
    openers,
    prompts,
    replies,
)
from finboy.services.whatsapp.meta import Listing
from finboy.services.whatsapp.statement import JOINS, Statement

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
WORDS = {"en": fund_english, "hi": fund_hindi, "ml": fund_malayalam}
LANGUAGE_NAMES = (("fundlangen", "English"), ("fundlanghi", "हिंदी"), ("fundlangml", "മലയാളം"))
CARDS = frozenset(name for name in prompts.LIFETIME if name.startswith("fund_"))
JOIN_TEXT = "Join Home Fund"
# How long FinBoy says that the other person ended the fund.
# Money coming in at home is worth asking about from this much.
ASK_FROM = 100_000  # ₹1,000
Answer = Callable[["Conversation"], str | None]


def words(conversation: Conversation) -> ModuleType:
    return WORDS[conversation.language]


def active(conversation: Conversation) -> bool:
    return conversation.self_serve and conversation.settings.home_fund_enabled


def seat_of(conversation: Conversation) -> Seat | None:
    if not active(conversation):
        return None
    return members.seat(conversation.session, conversation.binding.user_id)


def other_name(conversation: Conversation, seat: Seat) -> str | None:
    return members.shown_name(conversation.session, seat.other) if seat.other else None


# Pictures, *bold* marks and links are for reading, not for the spoken reply.
_WRITTEN = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\ufe0f\u200d*]+|\\S*finboy\\.io\\S*")


def aloud(text: str) -> str:
    return " ".join(_WRITTEN.sub(" ", text).split())


def _say(conversation: Conversation, text: str, spoken: str | None = None) -> str | None:
    conversation.session.commit()
    sent = conversation.send(text)
    if sent:
        conversation.speak(aloud(spoken or text))
    return conversation.done(sent)


def _card(
    conversation: Conversation,
    text: str,
    buttons: list[tuple[str, str]],
    spoken: str | None = None,
) -> str | None:
    conversation.session.commit()
    sent = conversation.send(text, buttons)
    if sent and spoken:
        conversation.speak(aloud(spoken))
    return conversation.done(sent)


# --- Which messages are about a Home Fund --------------------------------------------------------


def route(conversation: Conversation, purpose: str | None) -> Answer | None:
    """What a typed message or a tap has to do with a Home Fund, before anything else is asked of
    the person. `purpose` is the tapped card's."""
    from finboy.services.whatsapp import pilot

    if not active(conversation):
        return None
    question = conversation.question
    if question.kind == "button":
        return pilot.tap if purpose in CARDS else None
    return take(conversation, question.text) if question.kind == "text" else None


def take(conversation: Conversation, text: str) -> Answer | None:
    """The same for a message's words, typed or heard."""
    if not active(conversation):
        return None
    session, binding = conversation.session, conversation.binding
    code = members.read_code(text)
    if code is not None and (said.NAMED.search(text) or len(text.split()) == 1):
        return lambda c: invited(c, code)
    held = _held.take(binding.id)
    joining = _answers_invitation(conversation, text)
    if joining is not None:
        return joining
    asked = said.asked(text)
    if binding.consented_at is None:
        return (lambda c: _first(c, asked, text)) if asked is not None else None
    seat = members.seat(session, binding.user_id)
    if asked is not None:
        return lambda c: _asked(c, seat, asked, _source(text))
    if seat is None:
        # "How much is left?" after the other person ended it, until they have been told.
        if said.asks_left(text) and members.untold(session, binding.user_id) is not None:
            return lambda c: _introduce(c, "chat")
        return None
    return _pending(conversation, seat, text, held) or _member(conversation, seat, text)


def _source(text: str) -> members.Source:
    """The website's button prefills "Hi FinBoy, Home Fund"."""
    return "page" if re.search(r"finboy|ഫിൻബോയ്|फिनबॉय", text, re.IGNORECASE) else "chat"


_JOIN_WORDS = frozenset(
    {"join", "joined", "joining", "cheraam", "cheram", "judna"}
    | {"ചേരാം", "ചേരൂ", "ചേരുന്നു", "ചേർന്നു", "ചേരണം", "जुड़ना", "जुड़ें", "जुड़ो", "जुड़ेंगे"}
)


def _answers_invitation(conversation: Conversation, text: str) -> Answer | None:
    """ "ok", "join" or "no" typed to the invitation's card, by someone who may be brand new."""
    card = prompts.pending(conversation.session, conversation.binding, "fund_join")
    if card is None:
        return None
    word = " ".join(text.casefold().split()).strip(" .!।")
    reply = "yes" if word in _JOIN_WORDS else replies.yes_or_no(text, today_ist())
    if reply is None:
        return None
    return lambda c: join_choice(c, card, "fundjoin" if reply == "yes" else "funddecline")


def _pending(conversation: Conversation, seat: Seat, text: str, held: Held | None) -> Answer | None:
    """The answer to what FinBoy asked last: the rupees, the right amount, a limit or a name."""
    session, binding = conversation.session, conversation.binding
    if held is not None:
        found = _read_sent(conversation, seat, text, answering=True)
        if found is not None:
            foreign = found.foreign or held.foreign
            day = held.day if found.day == today_ist() else found.day
            return lambda c: _add(c, seat, replace(found, foreign=foreign, day=day))
    amount = only_amount(text)
    if amount is not None and (fix := prompts.pending(session, binding, "fund_amount")):
        return lambda c: _fix_topup(c, seat, fix, amount)
    limit = prompts.pending(session, binding, "fund_limit")
    if limit is not None and (amount is not None or text.strip().casefold() == "auto"):
        return lambda c: _set_limit(c, seat, amount, limit)
    naming = prompts.pending(session, binding, "fund_name")
    name = _only_a_name(text) if naming is not None else None
    if naming is not None and name is not None:
        return lambda c: _named(c, seat, name, naming)
    return None


def _member(conversation: Conversation, seat: Seat, text: str) -> Answer | None:
    """What only someone in a fund can mean: money sent home, what's left, cash, "personal"."""
    found = _read_sent(conversation, seat, text)
    if found is not None:
        return lambda c: _add(c, seat, found)
    if said.asks_left(text):
        return lambda c: show_left(c, seat)
    if seat.role != "home":
        return None
    if said.cash_out(text, today_ist()):
        return lambda c: _say(c, words(c).CASH, words(c).CASH_SPEECH)
    if said.only_private(text):
        return lambda c: _hide_last(c, seat)
    if key(text).strip(" .") in _CATEGORY_WORDS:
        return _category_of_last
    return None


def _read_sent(
    conversation: Conversation, seat: Seat, text: str, *, answering: bool = False
) -> said.Sent | None:
    name = other_name(conversation, seat)
    return said.sent(
        text,
        today_ist(),
        role=seat.role,
        names=(name,) if name else (),
        number=conversation.question.sender,
        answering=answering,
    )


def _only_a_name(text: str) -> str | None:
    """A message that can only be the name FinBoy asked for: not "ok", "today" or "excel"."""
    from finboy.services.whatsapp import cfo, premium

    today = today_ist()
    if (
        openers.kind(text) is not None
        or replies.read_reply(text, today, "past").kind != "other"
        or cfo.asked(text) is not None
        or premium.is_command(text)
        or export.command(text, today) is not None
        or listing.command(text, today) is not None
        or clearing.command(text)
    ):
        return None
    return members.clean_name(text)


# --- Starting ------------------------------------------------------------------------------------


def _first(conversation: Conversation, asked: said.Asked, text: str) -> str | None:
    """ "home fund" as someone's very first message: it agrees like any other first message."""
    from finboy.services.whatsapp import pilot

    keep, error = pilot.begin(conversation, welcome=False)
    if not keep:
        return error
    return _asked(conversation, None, asked, _source(text))


def _asked(
    conversation: Conversation, seat: Seat | None, asked: said.Asked, source: members.Source
) -> str | None:
    conversation.settling = True
    if seat is None:
        return _introduce(conversation, source)
    if asked.what == "leave":
        return _ask_leave(conversation, seat)
    if asked.what == "settings":
        return _settings(conversation, seat)
    if asked.what == "limit" and seat.role == "payer":
        return _set_limit(conversation, seat, asked.amount_minor, None)
    if asked.what == "invite" and seat.other is None:
        return _continue(conversation, seat)
    if asked.what == "left":
        return show_left(conversation, seat)
    return show(conversation, seat)


def _introduce(conversation: Conversation, source: str) -> str | None:
    """What a Home Fund is, and which side this person is on. When the other person ended one
    lately, that comes first."""
    session, binding, fw = conversation.session, conversation.binding, words(conversation)
    ended = members.last_closed(session, binding.user_id)
    text = fw.START
    if ended is not None and ended.closed_at is not None:
        said_so = fw.ended(ended.closed_at.astimezone(IST).date(), ended.closed_by or "admin")
        text = f"{said_so} {fw.AGAIN_BELOW}\n\n{fw.START}"
        members.told_ended(session, binding.user_id)
    # Where it began travels with the card, for the admin's Growth page.
    card = prompts.open_prompt(session, binding, "fund_start", fingerprint=source)
    return _card(
        conversation,
        text,
        [
            (prompts.button(card, "fundsend"), fw.I_SEND),
            (prompts.button(card, "fundhome"), fw.AT_HOME),
            (prompts.button(card, "fundno"), fw.NOT_NOW),
        ],
        fw.START,
    )


def start_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    session, binding, fw = conversation.session, conversation.binding, words(conversation)
    conversation.settling = True
    source = prompt.fingerprint if prompt.fingerprint in {"chat", "page", "offer"} else "chat"
    prompts.answer(prompt)
    if choice == "fundno":
        return _say(conversation, fw.LATER)
    if choice == "fundopen":
        return _introduce(conversation, source)
    seat = members.seat(session, binding.user_id)
    if seat is None:
        role = "payer" if choice == "fundsend" else "home"
        try:
            seat = members.start(session, binding.user_id, role, source)  # type: ignore[arg-type]
        except FundError:
            session.rollback()
            return _say(conversation, conversation.words.EXPIRED)
        session.commit()
        logger.info("fund.started", extra={"stage": source, "outcome": role})
    return _continue(conversation, seat)


def _continue(conversation: Conversation, seat: Seat, lead: str = "") -> str | None:
    """The next thing a new fund needs: a name, the family's language, then the invitation."""
    if seat.me.name is None:
        return _ask_name(conversation, seat, lead)
    if seat.other is not None:
        return _say(conversation, lead) if lead else show(conversation, seat)
    if seat.role == "home":
        return _invitation(conversation, seat, conversation.language)
    fw = words(conversation)
    card = prompts.open_prompt(
        conversation.session, conversation.binding, "fund_language", fund_id=seat.fund.id
    )
    text = f"{lead}\n\n{fw.LANGUAGE_ASK}" if lead else fw.LANGUAGE_ASK
    return _card(
        conversation,
        text,
        [(prompts.button(card, choice), title) for choice, title in LANGUAGE_NAMES],
        fw.LANGUAGE_ASK,
    )


def _known_name(conversation: Conversation) -> str | None:
    """The household's own name, when it is short enough to offer as a button."""
    known = conversation.session.scalar(
        select(User.display_name).where(User.id == conversation.binding.user_id)
    )
    name = members.clean_name(known) if known else None
    return name if name is not None and len(name) <= 18 else None


def _ask_name(conversation: Conversation, seat: Seat, lead: str = "") -> str | None:
    fw = words(conversation)
    card = prompts.open_prompt(
        conversation.session, conversation.binding, "fund_name", fund_id=seat.fund.id
    )
    ask = fw.NAME_ASK_PAYER if seat.role == "payer" else fw.NAME_ASK_HOME
    text = f"{lead}\n\n{ask}" if lead else ask
    known = _known_name(conversation)
    if known is None:
        return _say(conversation, text, ask)
    return _card(conversation, text, [(prompts.button(card, "fundname"), f"✅ {known}")], ask)


def name_choice(conversation: Conversation, prompt: WhatsAppPrompt, _choice: str) -> str | None:
    """The button with the name FinBoy already knows."""
    seat, name = _own_seat(conversation, prompt), _known_name(conversation)
    if seat is None or name is None:
        return _gone(conversation)
    return _named(conversation, seat, name, prompt)


def _named(conversation: Conversation, seat: Seat, name: str, prompt: WhatsAppPrompt) -> str | None:
    conversation.settling = True
    prompts.answer(prompt)
    members.rename(seat, name)
    conversation.session.commit()
    return _continue(conversation, seat, words(conversation).named(name))


def language_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    seat = _own_seat(conversation, prompt)
    if seat is None:
        return _gone(conversation)
    if seat.other is not None:
        return show(conversation, seat)
    return _invitation(conversation, seat, choice.removeprefix("fundlang"))


def join_link(number: str, code: str) -> str:
    """Opens a chat with FinBoy, with the invitation's code ready to send."""
    return f"https://wa.me/{number}?text=" + quote(f"{JOIN_TEXT} {code}", safe="")


def share_link(number: str, language: str, code: str) -> str:
    """Opens WhatsApp's own contact list with the invitation ready to send."""
    text = WORDS[language].invitation(join_link(number, code))
    return "https://wa.me/?text=" + quote(text, safe="")


def _invitation(conversation: Conversation, seat: Seat, language: str) -> str | None:
    session, settings, fw = conversation.session, conversation.settings, words(conversation)
    conversation.settling = True
    if not settings.whatsapp_public_number:
        session.rollback()
        return conversation.done(conversation.send(conversation.words.UNAVAILABLE))
    try:
        found = members.invite(session, settings, seat, language)
    except FundError:
        session.rollback()
        return show(conversation, seat)
    session.commit()
    conversation.binding.last_language = conversation.language
    logger.info("fund.invited", extra={"stage": seat.role, "outcome": language})
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=fw.READY_PAYER if seat.role == "payer" else fw.READY_HOME,
        url_button=(
            fw.SEND_INVITATION,
            share_link(settings.whatsapp_public_number, language, found.code),
        ),
    )
    return conversation.done(sent)


# --- Joining -------------------------------------------------------------------------------------


def invited(conversation: Conversation, code: str) -> str | None:
    """An invitation's message: who invited them and what will be shared, with Join."""
    session, binding = conversation.session, conversation.binding
    conversation.settling = True
    found = members.find(session, conversation.settings, code, binding.user_id)
    if found.invite is not None and binding.language is None and binding.last_language is None:
        # The invitation is in the family's language, and its first words are only its code.
        conversation.heard = found.invite.language  # type: ignore[assignment]
    fw = words(conversation)
    logger.info("fund.invitation", extra={"stage": "opened", "outcome": found.state})
    if found.state != "open" or found.invite is None or found.inviter is None:
        text = {"own": fw.INVITE_OWN, "in_a_fund": fw.INVITE_IN_FUND}.get(
            found.state, fw.INVITE_GONE
        )
        session.rollback()
        return conversation.done(conversation.send(text), "invite_expired")
    name = members.shown_name(session, found.inviter)
    text = fw.join_home(name) if found.invite.role == "home" else fw.join_payer(name)
    card = prompts.open_prompt(
        session,
        binding,
        "fund_join",
        fund_id=found.invite.fund_id,
        fund_invite_id=found.invite.id,
    )
    return _card(
        conversation,
        text,
        [
            (prompts.button(card, "fundjoin"), fw.JOIN),
            (prompts.button(card, "funddecline"), fw.NO_THANKS),
        ],
        text,
    )


def join_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    """Join or No thanks. Joining is also signing up: the same terms, no form and no password.
    Saying no keeps nothing about someone new."""
    session, binding, fw = conversation.session, conversation.binding, words(conversation)
    conversation.settling = True
    invite_id = prompt.fund_invite_id
    prompts.answer(prompt)
    user = session.get(User, binding.user_id, with_for_update=True)
    if user is None or invite_id is None:
        return _gone(conversation)
    if choice != "fundjoin":
        session.commit()
        sent = conversation.send(fw.JOIN_DECLINED)
        logger.info("fund.invitation", extra={"stage": "declined"})
        households.discard_pending(session, user.id)
        session.commit()
        return conversation.done(sent)
    try:
        seat = members.join(session, invite_id, user.id)
    except FundError as problem:
        session.rollback()
        text = fw.INVITE_IN_FUND if problem.code == "in_a_fund" else fw.INVITE_GONE
        return conversation.done(conversation.send(text), "invite_expired")
    households.agree(session, conversation.settings, user, invited=True)
    if seat.role == "home":
        user.trial_requires_setup = False  # nobody at home is ever asked to set up a payment
    binding.consented_at = binding.consented_at or datetime.now(UTC)
    binding.last_language = conversation.language
    session.commit()
    conversation.keep_messages()
    session.commit()
    logger.info("fund.joined", extra={"outcome": seat.role})
    if seat.role == "home":
        error = _say(conversation, fw.JOINED_HOME)
    else:
        error = _continue(conversation, seat, fw.JOINED_PAYER)
    fund_notices.joined(conversation, seat)
    return error


# --- What's there --------------------------------------------------------------------------------


def fund_link(conversation: Conversation) -> str | None:
    base = conversation.settings.web_app_url
    return f"{str(base).rstrip('/').removeprefix('https://')}/fund" if base else None


def show(conversation: Conversation, seat: Seat) -> str | None:
    """ "home fund": added, spent and left, the same for both people."""
    session, fw = conversation.session, words(conversation)
    conversation.settling = True
    view = views.look(session, conversation.settings, seat)
    if view.paused:
        return fund_pay.start_card(conversation, seat)
    text, spoken = _status(conversation, view)
    if not view.joined:
        waiting = fw.NOT_JOINED_PAYER if seat.role == "payer" else fw.NOT_JOINED_HOME
        return _invite_again(conversation, seat, f"{waiting}\n\n{text}")
    menu = prompts.open_prompt(session, conversation.binding, "fund_menu", fund_id=seat.fund.id)
    buttons = [(prompts.button(menu, "fundset"), fw.SETTINGS)]
    if seat.role == "payer":
        buttons.insert(0, (prompts.button(menu, "fundadd"), fw.MONEY_SENT))
    return _card(conversation, text, buttons, spoken)


def _status(conversation: Conversation, view: views.FundView) -> tuple[str, str]:
    fw = words(conversation)
    assert view.balance is not None and view.period is not None
    shown = view.period.categories or []
    return fw.status(
        added=view.period.added_minor,
        spent=view.period.spent_minor,
        left=view.balance.left_minor,
        known=view.balance.known,
        days=view.days_left,
        low=bool(view.low and view.low.low),
        top=[(item.category, item.amount_minor) for item in shown if item.amount_minor > 0][:3],
        link=fund_link(conversation) if view.role == "payer" else None,
    )


def _invite_again(conversation: Conversation, seat: Seat, lead: str) -> str | None:
    """Nobody has joined yet: a new link, since an old one can't be read back."""
    session, settings = conversation.session, conversation.settings
    language = members.invited_language(session, seat.fund.id)
    if seat.me.name is None or language is None or not settings.whatsapp_public_number:
        return _continue(conversation, seat)
    found = members.invite(session, settings, seat, language)
    session.commit()
    conversation.binding.last_language = conversation.language
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=lead,
        url_button=(
            words(conversation).SEND_INVITATION,
            share_link(settings.whatsapp_public_number, language, found.code),
        ),
    )
    return conversation.done(sent)


def show_left(conversation: Conversation, seat: Seat) -> str | None:
    """ "How much is left?" from someone in a fund."""
    conversation.settling = True
    line = line_for(conversation, seat)
    if line is None:
        return fund_pay.start_card(conversation, seat)
    return _say(conversation, *line)


def line_for(conversation: Conversation, seat: Seat) -> tuple[str, str] | None:
    """What's left in one line, and how it is said; None while the payer's side is paused."""
    session = conversation.session
    if seat.role == "payer" and not access.for_payer(session, conversation.settings, seat).open:
        return None
    found = totals.balance(session, seat.fund.id)
    return words(conversation).left_line(found.left_minor, found.spent_minor, found.known)


def note(conversation: Conversation) -> None:
    """What's left goes under the next reply: after "today" or "this month", and after an entry
    is taken out or put back."""
    seat = seat_of(conversation)
    line = line_for(conversation, seat) if seat is not None else None
    if line is not None and conversation.note is None:
        conversation.note = line[0]


def instead(conversation: Conversation) -> Answer | None:
    """ "This month" from a payer who keeps no diary of their own: the fund's month, not an empty
    one. Someone who logs their own spending gets that, with what's left under it."""
    seat = seat_of(conversation)
    if seat is None or seat.role != "payer" or line_for(conversation, seat) is None:
        return None
    month = datetime.combine(today_ist().replace(day=1), time(), IST)
    own = conversation.session.scalar(
        select(Transaction.id)
        .where(
            Transaction.user_id == conversation.binding.user_id,
            Transaction.dataset == "household",
            Transaction.status.in_(("confirmed", "needs_review")),
            Transaction.occurred_at >= month,
        )
        .limit(1)
    )
    return None if own is not None else (lambda c: show(c, seat))


# --- Money sent home -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Held:
    """What FinBoy already knows while it waits for the rupees. In memory only, like a diary
    entry that lacks its amount (missing_amount.py)."""

    day: date
    foreign: topups.Foreign | None


class _Waiting:
    LIFETIME = 600.0

    def __init__(self) -> None:
        self.rows: dict[UUID, tuple[float, Held]] = {}
        self.lock = Lock()

    def hold(self, binding_id: UUID, held: Held) -> None:
        now = monotonic()
        with self.lock:
            self.rows = {key: row for key, row in self.rows.items() if row[0] > now}
            self.rows[binding_id] = (now + self.LIFETIME, held)

    def take(self, binding_id: UUID) -> Held | None:
        with self.lock:
            ends, held = self.rows.pop(binding_id, (0.0, None))
        return held if monotonic() < ends else None


_held = _Waiting()


def _add(conversation: Conversation, seat: Seat, found: said.Sent) -> str | None:
    session, fw = conversation.session, words(conversation)
    conversation.settling = True
    if found.amount_minor is None:
        _held.hold(conversation.binding.id, Held(found.day, found.foreign))
        if found.foreign is not None:
            return _say(conversation, fw.RUPEES_ASK, fw.RUPEES_ASK_SPEECH)
        return _say(conversation, fw.ADD_ASK, fw.RUPEES_ASK_SPEECH)
    added = topups.add(session, seat, found.amount_minor, found.day, foreign=found.foreign)
    logger.info(
        "fund.money_added",
        extra={"stage": seat.role, "outcome": "asked" if added.twin else "counted"},
    )
    if added.twin is not None:
        return _ask_same(conversation, seat, added.topup, added.twin)
    return _added(conversation, seat, added.topup)


def _left(conversation: Conversation, seat: Seat) -> int | None:
    """What's left, or None while the payer's side is paused."""
    session = conversation.session
    if seat.role == "payer" and not access.for_payer(session, conversation.settings, seat).open:
        return None
    return totals.balance(session, seat.fund.id).left_minor


def _added(conversation: Conversation, seat: Seat, topup: FundTopup) -> str | None:
    fw = words(conversation)
    text, spoken = fw.added(
        topup.amount_minor, _left(conversation, seat), views.foreign_text(topup), topup.day
    )
    card = _topup_card(conversation, seat, topup)
    return _card(
        conversation,
        text,
        [
            (prompts.button(card, "undo"), conversation.words.UNDO),
            (prompts.button(card, "amount"), conversation.words.AMOUNT),
        ],
        spoken,
    )


def _topup_card(conversation: Conversation, seat: Seat, topup: FundTopup) -> WhatsAppPrompt:
    return prompts.open_prompt(
        conversation.session,
        conversation.binding,
        "fund_topup",
        fund_id=seat.fund.id,
        fund_topup_id=topup.id,
    )


def _ask_same(
    conversation: Conversation,
    seat: Seat,
    topup: FundTopup,
    twin: FundTopup,
) -> str | None:
    fw = words(conversation)
    text = fw.same_money(other_name(conversation, seat), twin.amount_minor, twin.day)
    card = prompts.open_prompt(
        conversation.session,
        conversation.binding,
        "fund_same",
        fund_id=seat.fund.id,
        fund_topup_id=topup.id,
    )
    return _card(conversation, text, _same_buttons(card, fw), text)


def _same_buttons(card: WhatsAppPrompt, fw: ModuleType) -> list[tuple[str, str]]:
    return [
        (prompts.button(card, "fundsame"), fw.SAME),
        (prompts.button(card, "fundboth"), fw.BOTH),
    ]


def same_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    """Same money, or other money of the same amount: for what was just typed (the top-up waits),
    or for an entry that looks like money already added (the prompt names both)."""
    session = conversation.session
    seat = _own_seat(conversation, prompt)
    topup = topups.get(session, seat.fund.id, prompt.fund_topup_id) if seat else None
    if seat is None or topup is None:
        return _gone(conversation)
    entry = _entry(conversation, prompt.transaction_id)
    if prompt.transaction_id is not None:
        if entry is None or entry.kind == "transfer" or topup.status != "counted":
            return _changed(conversation, prompt)
        prompts.answer(prompt)
        if choice == "fundsame":
            topups.link(session, seat, topup, entry)
        else:
            return _from_entry(conversation, seat, entry)
    else:
        if topup.status != "asked":
            return _changed(conversation, prompt)
        prompts.answer(prompt)
        if choice == "fundboth":
            topups.keep_both(session, seat, topup)
            return _added(conversation, seat, topup)
        topups.same_money(session, seat, topup)
    session.commit()
    return _say(conversation, words(conversation).counted_once(_left(conversation, seat)))


def topup_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    """Undo, Amount and Put it back on money that was added."""
    session, fw = conversation.session, words(conversation)
    seat = _own_seat(conversation, prompt)
    topup = topups.get(session, seat.fund.id, prompt.fund_topup_id) if seat else None
    if seat is None or topup is None:
        return _gone(conversation)
    if (topup.status == "removed") != (choice == "putback"):
        return _changed(conversation, prompt)
    if choice == "amount":
        prompts.open_prompt(
            session,
            conversation.binding,
            "fund_amount",
            fund_id=seat.fund.id,
            fund_topup_id=topup.id,
        )
        return _say(conversation, fw.TOPUP_AMOUNT_ASK)
    prompts.answer(prompt)
    if choice == "putback":
        topups.restore(session, seat, topup)
        return _added(conversation, seat, topup)
    topups.undo(session, seat, topup)
    session.commit()
    back = _topup_card(conversation, seat, topup)
    return _card(
        conversation,
        fw.topup_removed(topup.amount_minor, _left(conversation, seat)),
        [(prompts.button(back, "putback"), conversation.words.PUT_BACK)],
        conversation.words.REMOVED_SPEECH,
    )


def _fix_topup(
    conversation: Conversation, seat: Seat, prompt: WhatsAppPrompt, amount: int
) -> str | None:
    session = conversation.session
    conversation.settling = True
    topup = topups.get(session, seat.fund.id, prompt.fund_topup_id)
    if topup is None or topup.status == "removed" or amount > topups.MAX_MINOR:
        return _changed(conversation, prompt)
    prompts.answer(prompt)
    topups.amend(session, topup, amount)
    session.commit()
    card = _topup_card(conversation, seat, topup)
    return _card(
        conversation,
        words(conversation).topup_fixed(amount, _left(conversation, seat)),
        [
            (prompts.button(card, "undo"), conversation.words.UNDO),
            (prompts.button(card, "amount"), conversation.words.AMOUNT),
        ],
    )


# --- An entry that may be money for the fund -----------------------------------------------------


def _entry(conversation: Conversation, entry_id: UUID | None) -> Transaction | None:
    if entry_id is None:
        return None
    return conversation.session.scalar(
        select(Transaction)
        .where(
            Transaction.id == entry_id,
            Transaction.user_id == conversation.binding.user_id,
            Transaction.status == "confirmed",
        )
        .with_for_update()
    )


def _day(row: Transaction) -> date:
    return row.occurred_at.astimezone(IST).date()


def entry_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    """ "Did this go to the Home Fund?": Yes makes it money added, and it stops counting as the
    payer's spending or the home's income."""
    seat, entry = (
        _own_seat(conversation, prompt),
        _entry(conversation, prompt.transaction_id),
    )
    if seat is None or entry is None or entry.kind == "transfer":
        return _changed(conversation, prompt)
    prompts.answer(prompt)
    if choice != "yes":
        return _say(conversation, words(conversation).ENTRY_KEPT)
    return _from_entry(conversation, seat, entry)


def _from_entry(conversation: Conversation, seat: Seat, entry: Transaction) -> str | None:
    session = conversation.session
    added = topups.add(session, seat, entry.amount_minor, _day(entry), entry_id=entry.id)
    if added.topup.status == "asked":
        topups.keep_both(session, seat, added.topup)  # they just said it is other money
    topups.mark_transfer(session, seat, entry.id)
    logger.info("fund.money_added", extra={"stage": seat.role, "outcome": "entry"})
    return _added(conversation, seat, added.topup)


def follow(conversation: Conversation) -> bool:
    """After the reply to a message that saved one entry: whether it is money for the fund, or,
    once ever, that a Home Fund exists. Returns whether it took the reply's offer slot, so
    nothing else is offered under the same message."""
    if not active(conversation) or conversation.settling:
        return False
    session = conversation.session
    session.rollback()
    seat = seat_of(conversation)
    entry = (
        _entry(conversation, conversation.saved_ids[0])
        if conversation.entered and len(conversation.saved_ids) == 1
        else None
    )
    if seat is None:
        done = _tell_ended(conversation) or (entry is not None and _mention(conversation, entry))
    elif entry is not None and _ask_entry(conversation, seat, entry):
        done = True
    else:
        done = fund_pay.offer_start(conversation, seat)
    session.rollback()
    return done


def after(conversation: Conversation, binding_id: UUID) -> None:
    """After a reply about the fund itself: the payer's start card, when it is due. Someone who
    said no to an invitation is already forgotten."""
    session = conversation.session
    session.rollback()
    if session.get(WhatsAppBinding, binding_id, populate_existing=True) is None:
        return
    seat = seat_of(conversation)
    if seat is not None:
        fund_pay.offer_start(conversation, seat)
        session.rollback()


def _tell_ended(conversation: Conversation) -> bool:
    """Once, under the next reply, to whoever didn't end the fund. A payer also hears that its
    AutoPay has stopped."""
    session, user_id = conversation.session, conversation.binding.user_id
    found = members.untold(session, user_id)
    if found is None or found[0].closed_at is None:
        return False
    fund, me = found
    fw = words(conversation)
    text = (
        f"{fw.ended(fund.closed_at.astimezone(IST).date(), fund.closed_by or 'admin')} {fw.AGAIN}"
    )
    if me.role == "payer":
        text += fund_pay.autopay_after(conversation, fw)
    if not _offer(conversation, text, []):
        return False
    members.told_ended(session, user_id)
    session.commit()
    logger.info("fund.ended_told", extra={"outcome": me.role})
    return True


def _offer(conversation: Conversation, text: str, buttons: list[tuple[str, str]]) -> bool:
    conversation.session.commit()
    return conversation.reply(
        conversation.session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=text,
        buttons=buttons,
        offer=True,
    )


def _ask_entry(conversation: Conversation, seat: Seat, entry: Transaction) -> bool:
    session, fw = conversation.session, words(conversation)
    if entry.kind == "transfer":
        return False
    names_them = _names_them(conversation, seat, entry)
    if entry.direction != topups.way(seat.role) and not (names_them and seat.role == "home"):
        return False
    twin = topups.match(session, seat, entry, names_them=names_them)
    if twin is not None:
        mine = twin.added_by == seat.role
        text = (
            fw.same_as_mine(twin.amount_minor, twin.day)
            if mine
            else fw.same_money(other_name(conversation, seat), twin.amount_minor, twin.day)
        )
        card = prompts.open_prompt(
            session,
            conversation.binding,
            "fund_same",
            transaction_id=entry.id,
            fund_id=seat.fund.id,
            fund_topup_id=twin.id,
        )
        _offer(conversation, text, _same_buttons(card, fw))
        return True
    if not names_them and not _looks_like_it(conversation, seat, entry):
        return False
    card = prompts.open_prompt(
        session,
        conversation.binding,
        "fund_entry",
        transaction_id=entry.id,
        fund_id=seat.fund.id,
    )
    ask = (
        fw.ENTRY_ASK_PAYER
        if seat.role == "payer"
        else fw.entry_ask_home(other_name(conversation, seat))
    )
    _offer(
        conversation,
        ask,
        [(prompts.button(card, "yes"), fw.YES), (prompts.button(card, "no"), fw.NO)],
    )
    return True


def _names_them(conversation: Conversation, seat: Seat, entry: Transaction) -> bool:
    """A larger entry for just the other person, like "Arjun 50000", or "Amma 50000" from the
    payer. It says neither sent nor paid, and is most likely the money sent home."""
    if entry.amount_minor < ASK_FROM or not (payee := (entry.merchant or "").split()):
        return False
    name = other_name(conversation, seat)
    return all(said.them(word, name, seat.role) for word in payee)


def _looks_like_it(conversation: Conversation, seat: Seat, entry: Transaction) -> bool:
    """Family money that went out; or, at home, money in that isn't pay, a refund or small."""
    if entry.category == "remittance":
        return True
    photo = conversation.question.kind == "image"
    if entry.amount_minor < ASK_FROM or entry.category not in topups.UNSORTED:
        return False
    return photo if seat.role == "payer" else entry.kind == "income_other"


def _mention(conversation: Conversation, entry: Transaction) -> bool:
    """Once ever, to someone who just logged money sent to family, or got from them."""
    binding, fw = conversation.binding, words(conversation)
    if (
        not conversation.settings.home_fund_mentioned
        or binding.fund_offered_at is not None
        or entry.category != "remittance"
        or conversation.first_saved
    ):
        return False
    card = prompts.open_prompt(conversation.session, binding, "fund_start", fingerprint="offer")
    sent = _offer(
        conversation,
        fw.MENTION_PAYER if entry.direction == "out" else fw.MENTION_HOME,
        [
            (prompts.button(card, "fundopen"), fw.TELL_ME),
            (prompts.button(card, "fundno"), fw.NO_MENTION),
        ],
    )
    if sent:
        binding.fund_offered_at = datetime.now(UTC)
        conversation.session.commit()
        logger.info(
            "fund.mentioned", extra={"outcome": "payer" if entry.direction == "out" else "home"}
        )
    return True


# --- Entries at home -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Under:
    """What goes under a saved entry at home: the line with what's left, how it is said, and the
    button that makes the entry private or brings it back."""

    line: str
    speech: str
    button: tuple[str, str]


def under(conversation: Conversation, rows: list[Transaction]) -> Under | None:
    """One line for a message's entries, or None for anyone not at home in a fund."""
    seat = seat_of(conversation)
    if seat is None or seat.role != "home" or not any(entries.counts(row) for row in rows):
        return None
    fw = words(conversation)
    if all(row.fund_id is None for row in rows):
        return Under(fw.PRIVATE_LINE, fw.PRIVATE_SPEECH, ("usefund", fw.USE_FUND))
    line = line_for(conversation, seat)
    assert line is not None
    return Under(*line, ("private", fw.PRIVATE))


def private_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    """🔒 Private on a saved entry, and back. The card keeps working."""
    session = conversation.session
    seat = seat_of(conversation)
    row = entries.mine(session, seat, prompt.transaction_id) if seat else None
    if seat is None or row is None or row.status != "confirmed":
        return _changed(conversation, prompt)
    entries.set_private(session, seat, row, choice == "private")
    session.commit()
    return _moved(conversation, seat, [prompt], choice == "private")


def _moved(
    conversation: Conversation, seat: Seat, cards: list[WhatsAppPrompt], private: bool
) -> str | None:
    fw = words(conversation)
    line = line_for(conversation, seat)
    text = fw.kept_private(other_name(conversation, seat)) if private else fw.BACK_IN_FUND
    text = f"{text}\n{line[0]}" if line else text
    if len(cards) != 1:
        return _say(conversation, text, fw.PRIVATE_SPEECH if private else text)
    back = ("usefund", fw.USE_FUND) if private else ("private", fw.PRIVATE)
    return _card(
        conversation,
        text,
        [(prompts.button(cards[0], back[0]), back[1])],
        fw.PRIVATE_SPEECH if private else fw.BACK_IN_FUND,
    )


def _last_cards(conversation: Conversation) -> list[WhatsAppPrompt]:
    """The cards of the entries saved last: one, or every item of a message that had several."""
    session, binding = conversation.session, conversation.binding
    newest = prompts.pending(session, binding, "saved")
    if newest is None or newest.group_id is None:
        return [newest] if newest is not None else []
    return [
        card for card in prompts.group(session, binding, newest.group_id) if card.purpose == "saved"
    ]


def _hide_last(conversation: Conversation, seat: Seat) -> str | None:
    """ "personal" on its own: about what was just saved."""
    session = conversation.session
    conversation.settling = True
    cards = _last_cards(conversation)
    rows = [entries.mine(session, seat, card.transaction_id) for card in cards]
    kept = [
        (card, row)
        for card, row in zip(cards, rows, strict=True)
        if row is not None and row.status == "confirmed" and entries.counts(row)
    ]
    if not kept:
        return _say(conversation, words(conversation).NOTHING_TO_HIDE)
    for _, row in kept:
        entries.set_private(session, seat, row, True)
    session.commit()
    return _moved(conversation, seat, [card for card, _ in kept], True)


_CATEGORY_WORDS = frozenset(
    key(word) for word in ("category", "change category", "categories", "श्रेणी", "വിഭാഗം", "vibhagam")
)


def _category_of_last(conversation: Conversation) -> str | None:
    """At home the saved card's third button is Private, so typing "category" opens the list."""
    from finboy.services.whatsapp import pilot

    conversation.settling = True
    cards = _last_cards(conversation)
    if len(cards) != 1:
        return _say(conversation, conversation.words.NOTHING_TO_FIX)
    return pilot.HANDLERS[("saved", "category")](conversation, cards[0], "category")


@dataclass(frozen=True)
class Prepared:
    """A home's message, ready for the reader: without "personal" and ATM cash. `private` has one
    answer per part of the message."""

    text: str
    private: tuple[bool, ...]
    cash: bool = False


def prepare(conversation: Conversation, text: str) -> Prepared | None:
    """Only for someone at home in a fund; everyone else's words are read as they are."""
    seat = seat_of(conversation)
    if seat is None or seat.role != "home":
        return None
    parts = [part.strip() for part in JOINS.split(text) if part.strip()]
    if len(parts) < 2:
        rest = said.private(text)
        return Prepared(rest or text, (rest is not None,))
    spent = [part for part in parts if not said.cash_out(part, today_ist())]
    rests = [said.private(part) for part in spent]
    if len(spent) == len(parts) and not any(rest is not None for rest in rests):
        return Prepared(text, (False,) * len(parts))
    kept = [rest if rest is not None else part for part, rest in zip(spent, rests, strict=True)]
    return Prepared(
        ", ".join(kept), tuple(rest is not None for rest in rests), len(spent) < len(parts)
    )


def mark(readings: list[Statement], prepared: Prepared | None) -> list[Statement]:
    """Each reading, private or not. When the reader found other parts than the message has, one
    "personal" keeps them all private: the reply says so, and a tap brings one back."""
    if prepared is None or not any(prepared.private):
        return readings
    if len(readings) == len(prepared.private):
        return [
            replace(reading, private=private)
            for reading, private in zip(readings, prepared.private, strict=True)
        ]
    return [replace(reading, private=True) for reading in readings]


def fill_name(conversation: Conversation, readings: list[Statement], text: str) -> list[Statement]:
    """A larger amount beside the other person's name. With nothing else said, like "Arjun 50000",
    it is most likely the money sent home, so it is read that way whatever the AI made of it. With
    other words the AI's reading stays, and keeps the name if the AI left it out. Either way
    FinBoy then asks (`_ask_entry`)."""
    reading = readings[0]
    if (
        len(readings) != 1
        or reading.kind not in {"spent", "received"}
        or reading.private
        or (reading.amount_minor or 0) < ASK_FROM
        or (seat := seat_of(conversation)) is None
    ):
        return readings
    name = other_name(conversation, seat)
    who = said.them(text, name, seat.role)
    if who is None:
        return readings
    if said.just_them(text, today_ist(), name, seat.role):
        kind = "spent" if seat.role == "payer" else "received"
        return [replace(reading, kind=kind, counterparty=who, category="remittance")]
    if reading.kind == "spent" and not reading.counterparty and reading.category in topups.UNSORTED:
        return [replace(reading, counterparty=who)]
    return readings


# --- Settings ------------------------------------------------------------------------------------


def menu_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    """Money sent and Settings under the fund's figures, and what the settings list offers. The
    card keeps working."""
    session, fw = conversation.session, words(conversation)
    conversation.settling = True
    seat = _own_seat(conversation, prompt)
    if seat is None:
        return _gone(conversation)
    if choice == "fundadd":
        _held.hold(conversation.binding.id, Held(today_ist(), None))
        return _say(conversation, fw.ADD_ASK, fw.RUPEES_ASK_SPEECH)
    if choice == "fundlater":  # no second message until money is added
        return _say(conversation, fw.LOW_LATER)
    if choice == "fundset":
        return _settings(conversation, seat)
    if choice == "fundinvite":
        return _continue(conversation, seat)
    if choice == "fundrename":
        return _ask_name(conversation, seat)
    if choice == "fundleave":
        return _ask_leave(conversation, seat)
    if choice in {"fundtotals", "fundentries"}:
        return _ask_sharing(conversation, seat, choice)
    if seat.role != "payer":
        return _changed(conversation, prompt)
    if choice == "fundlow":
        seat.fund.low_alerts = not seat.fund.low_alerts
        return _say(conversation, fw.LOW_ON if seat.fund.low_alerts else fw.LOW_OFF)
    if choice == "fundweek":
        seat.fund.weekly = not seat.fund.weekly
        return _say(conversation, fw.WEEK_ON if seat.fund.weekly else fw.WEEK_OFF)
    prompts.open_prompt(session, conversation.binding, "fund_limit", fund_id=seat.fund.id)
    limit = totals.low_limit(session, seat.fund)
    return _say(conversation, fw.limit_ask(limit, seat.fund.low_minor is None))


def _settings(conversation: Conversation, seat: Seat) -> str | None:
    session, fw = conversation.session, words(conversation)
    menu = prompts.open_prompt(session, conversation.binding, "fund_menu", fund_id=seat.fund.id)
    if seat.role == "payer":
        rows = [
            ("fundlow", fw.ROW_LOW_OFF if seat.fund.low_alerts else fw.ROW_LOW_ON),
            ("fundweek", fw.ROW_WEEK_OFF if seat.fund.weekly else fw.ROW_WEEK_ON),
            ("fundlimit", fw.ROW_LIMIT),
        ]
    else:
        rows = [
            (
                "fundtotals",
                fw.ROW_HIDE_TOTALS if seat.me.shares_categories else fw.ROW_SHARE_TOTALS,
            ),
            (
                "fundentries",
                fw.ROW_HIDE_ENTRIES if seat.me.shares_entries else fw.ROW_SHARE_ENTRIES,
            ),
        ]
    rows.append(("fundrename", fw.ROW_NAME))
    if seat.other is None:
        rows.append(("fundinvite", fw.ROW_INVITE))
    rows.append(("fundleave", fw.ROW_CLOSE if seat.role == "payer" else fw.ROW_LEAVE))
    session.commit()
    sent = conversation.send(
        fw.SETTINGS_ASK,
        listing=Listing(
            fw.SETTINGS_OPEN,
            fw.SETTINGS_SECTION,
            [(prompts.button(menu, choice), title) for choice, title in rows],
        ),
    )
    return conversation.done(sent)


def _ask_sharing(conversation: Conversation, seat: Seat, choice: str) -> str | None:
    """What changes, before the home decides: totals by category, or each entry."""
    fw, name = words(conversation), other_name(conversation, seat)
    if seat.role != "home":
        return _gone(conversation)
    if choice == "fundtotals":
        shared = seat.me.shares_categories
        text = fw.hide_totals_ask(name) if shared else fw.share_totals_ask(name)
    else:
        shared = seat.me.shares_entries
        text = fw.hide_entries_ask(name) if shared else fw.share_entries_ask(name)
    card = prompts.open_prompt(
        conversation.session,
        conversation.binding,
        "fund_entries",
        fund_id=seat.fund.id,
        fingerprint="totals" if choice == "fundtotals" else "entries",
    )
    act = ("fundhide", fw.HIDE) if shared else ("fundshare", fw.SHARE)
    return _card(
        conversation,
        text,
        [(prompts.button(card, act[0]), act[1]), (prompts.button(card, "fundkeep"), fw.KEEP)],
        text,
    )


def sharing_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    fw = words(conversation)
    conversation.settling = True
    seat = _own_seat(conversation, prompt)
    if seat is None or seat.role != "home":
        return _gone(conversation)
    prompts.answer(prompt)
    if choice == "fundkeep":
        return _say(conversation, fw.UNCHANGED)
    share = choice == "fundshare"
    if prompt.fingerprint == "totals":
        seat.me.shares_categories = share
    else:
        seat.me.shares_entries = share
    return _say(conversation, fw.SHARED if share else fw.HIDDEN)


def _set_limit(
    conversation: Conversation, seat: Seat, amount: int | None, prompt: WhatsAppPrompt | None
) -> str | None:
    conversation.settling = True
    fw = words(conversation)
    if prompt is not None:
        prompts.answer(prompt)
    if amount is not None and amount > topups.MAX_MINOR:
        return _say(conversation, conversation.words.AMOUNT_UNCLEAR)
    seat.fund.low_minor = amount
    seat.fund.low_told_at = None
    return _say(conversation, fw.LIMIT_AUTO if amount is None else fw.limit_set(amount))


# --- Leaving -------------------------------------------------------------------------------------


def _ask_leave(conversation: Conversation, seat: Seat) -> str | None:
    conversation.settling = True
    fw, name = words(conversation), other_name(conversation, seat)
    card = prompts.open_prompt(
        conversation.session, conversation.binding, "fund_leave", fund_id=seat.fund.id
    )
    if seat.role == "payer":
        text = fw.close_ask(name) + fund_pay.autopay_stops(conversation, fw)
        yes = fw.CLOSE
    else:
        text, yes = fw.leave_ask(name), fw.LEAVE
    return _card(
        conversation,
        text,
        [(prompts.button(card, "fundclose"), yes), (prompts.button(card, "fundstay"), fw.STAY)],
        text,
    )


def leave_choice(conversation: Conversation, prompt: WhatsAppPrompt, choice: str) -> str | None:
    session, fw = conversation.session, words(conversation)
    conversation.settling = True
    seat = _own_seat(conversation, prompt)
    if seat is None:
        return _gone(conversation)
    prompts.answer(prompt)
    if choice == "fundstay":
        return _say(conversation, fw.UNCHANGED)
    name = other_name(conversation, seat)
    members.close(session, seat.fund.id, seat.role)
    session.commit()
    logger.info("fund.closed", extra={"outcome": seat.role})
    stopped = fund_pay.stop_paying(conversation, seat, fw)
    if seat.role == "payer":
        return _say(conversation, fw.CLOSED + stopped, fw.CLOSED)
    return _say(conversation, fw.left_fund(name))


# --- Shared --------------------------------------------------------------------------------------


def _own_seat(conversation: Conversation, prompt: WhatsAppPrompt) -> Seat | None:
    """This person's seat, when the card is about the fund they are still in."""
    seat = seat_of(conversation)
    return seat if seat is not None and seat.fund.id == prompt.fund_id else None


def _gone(conversation: Conversation) -> str | None:
    """The fund this card was about has ended, or this person has left it."""
    conversation.session.rollback()
    sent = conversation.send(conversation.words.EXPIRED)
    return conversation.done(sent, "prompt_expired")


def _changed(conversation: Conversation, prompt: WhatsAppPrompt) -> str | None:
    """What the card was about has moved on since."""
    prompt_id = prompt.id
    session = conversation.session
    session.rollback()
    stale = session.get(WhatsAppPrompt, prompt_id, with_for_update=True)
    if stale is not None and stale.state == "open" and stale.purpose in CARDS:
        stale.state = "expired"
    session.commit()
    sent = conversation.send(conversation.words.CHANGED)
    return conversation.done(sent, "record_changed")


HANDLERS = {
    **{("fund_start", choice): start_choice for choice in ("fundsend", "fundhome", "fundno")},
    ("fund_start", "fundopen"): start_choice,
    ("fund_name", "fundname"): name_choice,
    **{("fund_language", choice): language_choice for choice, _ in LANGUAGE_NAMES},
    ("fund_join", "fundjoin"): join_choice,
    ("fund_join", "funddecline"): join_choice,
    **{("fund_topup", choice): topup_choice for choice in ("undo", "amount", "putback")},
    ("fund_same", "fundsame"): same_choice,
    ("fund_same", "fundboth"): same_choice,
    ("fund_entry", "yes"): entry_choice,
    ("fund_entry", "no"): entry_choice,
    **{
        ("fund_menu", choice): menu_choice
        for choice in (
            "fundadd",
            "fundlater",
            "fundset",
            "fundlow",
            "fundweek",
            "fundlimit",
            "fundinvite",
            "fundrename",
            "fundtotals",
            "fundentries",
            "fundleave",
        )
    },
    **{
        ("fund_entries", choice): sharing_choice for choice in ("fundshare", "fundhide", "fundkeep")
    },
    ("fund_leave", "fundclose"): leave_choice,
    ("fund_leave", "fundstay"): leave_choice,
    ("saved", "private"): private_choice,
    ("saved", "usefund"): private_choice,
}
