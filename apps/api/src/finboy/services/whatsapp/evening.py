"""The evening check-in (docs/evening-round/contract.md): an opt-in nudge at about 8 pm IST.

After the reply to a household's next saved entry, FinBoy offers it once, as its own card:
"Shall I remind you at 8 pm?" with Yes and No. "evening on" and "evening off" (Hindi and
Malayalam too) switch it whenever the household likes; STOP still ends everything.

`finboy.services.pilot.cli evening` runs `send_evenings` from a systemd timer at 20:00 and 20:30
IST; it sends only 19:00–21:00 IST. An opted-in, consented, enabled household that hasn't written
today and heard nothing else from FinBoy today (a nudge, a check-in or a reminder) gets one check-in
with Add now, Nothing today and Stop: inside WhatsApp's 24-hour window as a message, outside it as
the approved template. On Sunday the week's summary takes its place. After seven check-ins without
a message back they pause until the household writes again. The (number, day) row is written before
the send, so nothing goes out twice. Logs carry kinds and outcomes only.

A household that just joined by itself gets one message on its first evening, once ever, without
having asked (docs/day-two-round/contract.md, `EVENING_FIRST_ENABLED`): "Today so far: ₹50 on 2
things. Anything else today?" with Add now, Ask me daily and No, thanks. It takes the place of the
offer's card on those first days, and always goes inside the 24-hour window. The timer's 19:00 run
is only for households that joined too late the evening before.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from types import ModuleType
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from finboy.core.config import Settings
from finboy.db.models.advisor import AdvisorNudge
from finboy.db.models.core import User
from finboy.db.models.funds import FundMember
from finboy.db.models.whatsapp import (
    WhatsAppBinding,
    WhatsAppCheckin,
    WhatsAppEveningSend,
    WhatsAppReminder,
)
from finboy.services.assistant.language import money
from finboy.services.conversations import store
from finboy.services.money.engine import PeriodSpec, money_summary
from finboy.services.whatsapp import (
    checkin,
    english,
    hindi,
    malayalam,
    premium,
    prompts,
    reminders,
)
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.meta import MetaClient, MetaUnavailable, SendUnknown

if TYPE_CHECKING:
    from finboy.db.models.whatsapp import WhatsAppPrompt
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
WORDS = {"en": english, "hi": hindi, "ml": malayalam}
HOURS = (time(19), time(21))
# Check-ins come at about 8 pm; earlier than this, only late first evenings go out.
USUAL_FROM = time(19, 30)
# WhatsApp's 24-hour window, with room for a slow send: later than this, only the template.
WINDOW = timedelta(hours=23, minutes=30)
# Check-ins in a row without a message back before they pause.
PAUSE_AFTER = 7
# The first evening: within two days of joining, once the household has been quiet for an hour.
FIRST_DAYS = timedelta(days=2)
QUIET = timedelta(hours=1)
END = r"\s*[.!।]*\s*"
ON = re.compile(
    r"\s*(?:evening\s+on|turn\s+on\s+(?:the\s+)?evening\s+(?:check-?in|reminder)s?"
    r"|शाम\s+(?:का\s+)?रिमाइंडर\s+चालू(?:\s+करो)?|sham\s+reminder\s+(?:on|chalu)"
    r"|ഓർമ്മപ്പെടുത്തൽ\s+ഓൺ(?:\s+ചെയ്യൂ)?|ormappeduthal\s+on)" + END,
    re.IGNORECASE,
)
OFF = re.compile(
    r"\s*(?:evening\s+off|stop\s+(?:the\s+)?evening\s+(?:check-?in|reminder)s?"
    r"|शाम\s+(?:का\s+)?रिमाइंडर\s+बंद(?:\s+करो)?|sham\s+reminder\s+(?:off|band)"
    r"|ഓർമ്മപ്പെടുത്തൽ\s+ഓഫ്(?:\s+ചെയ്യൂ)?|ormappeduthal\s+off)" + END,
    re.IGNORECASE,
)


def offer(conversation: Conversation, *, after_invitation: bool = False) -> None:
    """Once ever, after the reply to a message that saved an entry: the check-in, with Yes and
    No, as its own card after the saved entry's. A send that fails is offered again next time.

    A household waiting to start its trial gets it too, after Start My Free Trial (which took
    the reply's offer slot, so this takes the follow-up one), while it still has free entries.
    One whose entries now wait for the trial isn't offered a check-in it couldn't answer.

    It never follows a household's first entry, whose reply only asks for one more, and it holds
    back while the first evening's message, which offers the same, is still to come.
    """
    binding, settings = conversation.binding, conversation.settings
    if (
        not settings.evening_checkin_enabled
        or not conversation.saved
        or conversation.first_saved
        or binding.evening_offered_at is not None
        or binding.evening_opt_in_at is not None
    ):
        return
    session, words = conversation.session, conversation.words
    session.rollback()
    if conversation.self_serve and (
        _first_evening_ahead(session, settings, binding, datetime.now(UTC))
        or premium.diary_paused(session, settings, binding.user_id)
    ):
        session.rollback()
        return
    prompt = prompts.open_prompt(session, binding, "evening_opt_in")
    buttons = [
        (prompts.button(prompt, "evening"), words.EVENING_YES),
        (prompts.button(prompt, "noevening"), words.EVENING_NO),
    ]
    session.commit()
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=words.EVENING_ASK,
        buttons=buttons,
        # Start My Free Trial took the offer slot: the follow-up slot carries this instead.
        reminder=after_invitation,
        offer=not after_invitation,
    )
    if sent:
        binding.evening_offered_at = datetime.now(UTC)
        session.commit()


def _switch(conversation: Conversation, value: bool) -> str | None:
    binding, now = conversation.binding, datetime.now(UTC)
    binding.evening_opt_in_at = now if value else None
    binding.evening_offered_at = binding.evening_offered_at or now  # asked and answered
    conversation.session.commit()
    words = conversation.words
    return conversation.done(conversation.send(words.EVENING_ON if value else words.EVENING_OFF))


def command(text: str) -> Callable[[Conversation], str | None] | None:
    """ "evening on" / "evening off" (Hindi and Malayalam too), when a whole message says it."""
    if ON.fullmatch(text):
        return lambda conversation: _switch(conversation, True)
    if OFF.fullmatch(text):
        return lambda conversation: _switch(conversation, False)
    return None


def choice(conversation: Conversation, prompt: WhatsAppPrompt, picked: str) -> str | None:
    """Yes or No on the offer. No only declines: "evening on" works any time later."""
    prompts.answer(prompt)
    if picked == "evening":
        return _switch(conversation, True)
    conversation.binding.evening_offered_at = conversation.binding.evening_offered_at or (
        datetime.now(UTC)
    )
    conversation.session.commit()
    return conversation.done(conversation.send(conversation.words.EVENING_DECLINED))


def answer(conversation: Conversation, prompt: WhatsAppPrompt, picked: str) -> str | None:
    """Add now, Nothing today or Stop under a check-in. Only Stop closes the card, so its Stop
    still works after Add now or Nothing today."""
    words = conversation.words
    if picked == "stopevening":
        prompts.answer(prompt)
        return _switch(conversation, False)
    conversation.session.commit()
    text = words.EVENING_ADD_REPLY if picked == "addnow" else words.EVENING_NOTHING_REPLY
    return conversation.done(conversation.send(text))


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _first_evening_ahead(
    session: Session, settings: Settings, binding: WhatsAppBinding, now: datetime
) -> bool:
    user = session.get(User, binding.user_id)
    return (
        settings.evening_first_enabled
        and user is not None
        and user.consented_at is not None
        and now - _aware(user.consented_at) < FIRST_DAYS
    )


def _midnight(today: date) -> datetime:
    return datetime.combine(today, time.min, reminders.IST).astimezone(UTC)


def _nothing_unasked(today: date) -> tuple[ColumnElement[bool], ...]:
    """FinBoy sent this number nothing by itself today: no evening message, coach nudge, monthly
    check-in or due reminder. One a day is the most a household ever gets."""
    since = _midnight(today)
    return (
        ~exists().where(
            WhatsAppEveningSend.binding_id == WhatsAppBinding.id,
            WhatsAppEveningSend.day == today,
        ),
        ~exists().where(AdvisorNudge.binding_id == WhatsAppBinding.id, AdvisorNudge.day == today),
        ~exists().where(
            WhatsAppCheckin.binding_id == WhatsAppBinding.id, WhatsAppCheckin.created_at >= since
        ),
        ~exists().where(
            WhatsAppReminder.binding_id == WhatsAppBinding.id,
            WhatsAppReminder.created_at >= since,
        ),
    )


def nothing_unasked(session: Session, binding_id: UUID, day: date) -> bool:
    """The same rule for one number, on its own day (fund_notices.py)."""
    return (
        session.scalar(
            select(WhatsAppBinding.id).where(
                WhatsAppBinding.id == binding_id, *_nothing_unasked(day)
            )
        )
        is not None
    )


def first_due(session: Session, now: datetime, *, late: bool = False) -> list[WhatsAppBinding]:
    """Households on their first evening: joined by themselves in the last two days, quiet for an
    hour, still inside the 24-hour window, and never offered the check-in, by a card or this
    message. `late` takes only those that joined before today."""
    now = now.astimezone(UTC)
    today = now.astimezone(reminders.IST).date()
    return list(
        session.scalars(
            select(WhatsAppBinding)
            .join(User, User.id == WhatsAppBinding.user_id)
            .where(
                User.deleted_at.is_(None),
                User.suspended_at.is_(None),
                User.joined_via.is_not(None),
                User.consented_at > now - FIRST_DAYS,
                *([User.consented_at < _midnight(today)] if late else []),
                WhatsAppBinding.enabled.is_(True),
                WhatsAppBinding.consented_at.is_not(None),
                WhatsAppBinding.evening_offered_at.is_(None),
                WhatsAppBinding.evening_opt_in_at.is_(None),
                WhatsAppBinding.last_inbound_at <= now - QUIET,
                WhatsAppBinding.last_inbound_at > now - WINDOW,
                # Someone who came to send money home isn't asked what they spent today.
                ~exists().where(
                    FundMember.user_id == WhatsAppBinding.user_id,
                    FundMember.role == "payer",
                    FundMember.left_at.is_(None),
                ),
                *_nothing_unasked(today),
            )
            .order_by(WhatsAppBinding.id)
        )
    )


def due(session: Session, today: date) -> list[tuple[WhatsAppBinding, bool]]:
    """Opted-in, consented, enabled diary households that haven't written today, heard nothing
    from FinBoy yet today and aren't paused, each with whether it joined by itself."""
    unanswered = (
        select(func.count())
        .select_from(WhatsAppEveningSend)
        .where(
            WhatsAppEveningSend.binding_id == WhatsAppBinding.id,
            WhatsAppEveningSend.created_at > WhatsAppBinding.last_inbound_at,
        )
        .correlate(WhatsAppBinding)
        .scalar_subquery()
    )
    rows = session.execute(
        select(WhatsAppBinding, User.joined_via.is_not(None))
        .join(User, User.id == WhatsAppBinding.user_id)
        .where(
            User.deleted_at.is_(None),
            User.suspended_at.is_(None),
            or_(User.pilot.is_(True), User.joined_via.is_not(None)),
            WhatsAppBinding.enabled.is_(True),
            WhatsAppBinding.consented_at.is_not(None),
            WhatsAppBinding.evening_opt_in_at.is_not(None),
            WhatsAppBinding.last_inbound_at < _midnight(today),
            unanswered < PAUSE_AFTER,
            *_nothing_unasked(today),
        )
        .order_by(WhatsAppBinding.id)
    ).all()
    return [(binding, bool(self_serve)) for binding, self_serve in rows]


@dataclass(frozen=True)
class Week:
    spent_minor: int
    top: tuple[str, int] | None
    last_minor: int


def week(session: Session, user_id: UUID, today: date) -> Week | None:
    """Monday to today against all of last week, or None when nothing went out this week."""
    monday = today - timedelta(days=today.weekday())
    this = money_summary(
        session,
        user_id=user_id,
        period=PeriodSpec(kind="range", start_date=monday, end_date=today),
    )
    if not this.confirmed_outflows_minor:
        return None
    last = money_summary(
        session,
        user_id=user_id,
        period=PeriodSpec(
            kind="range", start_date=monday - timedelta(days=7), end_date=monday - timedelta(days=1)
        ),
    )
    top = next(
        (
            (item.category, item.amount_minor)
            for item in this.categories
            if item.amount_minor > 0 and item.category != "investments"
        ),
        None,
    )
    return Week(this.confirmed_outflows_minor, top, last.confirmed_outflows_minor)


def _change(words: ModuleType, found: Week) -> str:
    gap = found.spent_minor - found.last_minor
    if gap == 0:
        return words.WEEK_SAME
    phrase = words.WEEK_MORE if gap > 0 else words.WEEK_LESS
    return phrase.format(amount=money(abs(gap)))


def claim(
    session: Session, binding: WhatsAppBinding, today: date, kind: str, via: str
) -> WhatsAppEveningSend | None:
    """The unique (number, day) row is written before any send, so a crash never repeats it."""
    row = WhatsAppEveningSend(
        id=uuid4(), binding_id=binding.id, day=today, kind=kind, via=via, state="sending"
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError:
        return None
    return row


def _inside(binding: WhatsAppBinding, now: datetime) -> bool:
    return now - _aware(binding.last_inbound_at) < WINDOW


def _still_allowed(session: Session, binding_id: UUID, *, opted_in: bool) -> bool:
    """Lock consent through the send, like replies: a STOP that commits first blocks it."""
    binding = session.scalar(
        select(WhatsAppBinding)
        .where(WhatsAppBinding.id == binding_id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    return bool(
        binding
        and binding.enabled
        and binding.consented_at is not None
        and (binding.evening_opt_in_at is not None) == opted_in
    )


@dataclass(frozen=True)
class Message:
    """One message this job sends: its kind in `whatsapp_evening_sends`, its words, and the card
    its buttons belong to. Outside the 24-hour window the approved template goes instead."""

    kind: str
    text: str
    card: str
    buttons: tuple[tuple[str, str], ...]  # (choice, title)
    template: str | None = None
    values: tuple[str, ...] = ()


def _language(binding: WhatsAppBinding) -> str:
    return next((item for item in (binding.language, binding.last_language) if item in WORDS), "en")


def _send(
    session: Session,
    config: ChannelConfig,
    client: MetaClient,
    binding: WhatsAppBinding,
    to: str,
    today: date,
    message: Message,
    *,
    inside: bool,
) -> str:
    """Claim the day, open the card, send it and record how that went; "skipped" when another
    run already claimed the day."""
    first = message.kind == "first"
    language = _language(binding)
    session.rollback()  # release the engine's read lock before any network call
    row = claim(session, binding, today, message.kind, "message" if inside else "template")
    if row is None:
        session.rollback()
        return "skipped"
    card = prompts.open_prompt(session, binding, message.card)
    buttons = [(prompts.button(card, choice), title) for choice, title in message.buttons]
    session.commit()
    if not _still_allowed(session, binding.id, opted_in=not first):
        row.state = "failed"
    else:
        client.allow(to)  # this binding's own number, checked against its hash
        try:
            if inside:
                row.outbound_message_id = client.send_buttons(
                    to, text=message.text, buttons=buttons
                )
            else:
                row.outbound_message_id = client.send_template(
                    to,
                    name=message.template or "",
                    language=language,
                    parameters=list(message.values),
                    quick_replies=[key for key, _ in buttons],
                )
            row.state = "sent"
        except SendUnknown:
            row.state = "unknown"
        except MetaUnavailable:
            row.state = "failed"
    row.updated_at = datetime.now(UTC)
    if first and row.state != "failed":
        binding.evening_offered_at = row.updated_at  # it was the offer: no card for it later
    store.add_sent(
        session,
        config.messages,
        user_id=binding.user_id,
        kind="buttons" if inside else "template",
        text=message.text,
        choices=[title for _, title in buttons],
        outcome=row.state,
        language=language,
    )
    session.commit()
    logger.info("whatsapp.evening", extra={"stage": row.kind, "outcome": row.state})
    return row.state


def _check_in(
    session: Session, settings: Settings, binding: WhatsAppBinding, today: date, inside: bool
) -> Message:
    """The usual ask, or on Sunday the week's summary when this week has any spending."""
    words = WORDS[_language(binding)]
    buttons = (
        ("addnow", words.EVENING_ADD),
        ("nothing", words.EVENING_NOTHING),
        ("stopevening", words.EVENING_STOP),
    )
    found = week(session, binding.user_id, today) if today.weekday() == 6 else None
    if found is not None and (inside or settings.whatsapp_weekly_template):
        top = found.top
        values = (
            money(found.spent_minor),
            words.label(top[0]) if top else "—",
            money(top[1]) if top else "—",
            _change(words, found),
        )
        template = settings.whatsapp_weekly_template
        return Message("weekly", words.weekly(*values), "evening", buttons, template, values)
    spent = money_summary(session, user_id=binding.user_id, period=PeriodSpec())
    values = (money(spent.confirmed_outflows_minor),)
    template = settings.whatsapp_evening_template
    return Message("evening", words.evening(*values), "evening", buttons, template, values)


def _first_message(session: Session, binding: WhatsAppBinding, today: date) -> Message:
    words = WORDS[_language(binding)]
    spent = money_summary(
        session,
        user_id=binding.user_id,
        period=PeriodSpec(kind="range", start_date=today, end_date=today),
    )
    total, count = spent.confirmed_outflows_minor, spent.outflow_transaction_count
    return Message(
        "first",
        words.first_evening(total, count) if total else words.FIRST_EVENING_ASK,
        "first_evening",
        (
            ("addnow", words.EVENING_ADD),
            ("evening", words.EVENING_DAILY),
            ("noevening", words.EVENING_NO),
        ),
    )


def send_evenings(
    factory: sessionmaker[Session],
    settings: Settings,
    config: ChannelConfig,
    client: MetaClient,
    now: datetime,
) -> dict[str, int]:
    """Tonight's check-ins and first evenings, 19:00–21:00 IST, at most one per number a day.
    Counts only."""
    counts = {"sent": 0, "failed": 0, "unknown": 0, "skipped": 0}
    local = now.astimezone(reminders.IST)
    if not settings.evening_checkin_enabled or not HOURS[0] <= local.time() < HOURS[1]:
        return counts
    today, usual = local.date(), local.time() >= USUAL_FROM
    with factory() as session:

        def reachable(binding: WhatsAppBinding, self_serve: bool) -> str | None:
            """Its number, unless its entries wait for the trial: it couldn't answer then."""
            if self_serve and premium.diary_paused(session, settings, binding.user_id):
                return None
            return checkin.number(settings, config, binding, self_serve)

        for binding, self_serve in due(session, today) if usual else []:
            to, inside = reachable(binding, self_serve), _inside(binding, now)
            message = _check_in(session, settings, binding, today, inside) if to else None
            if to is None or message is None or not (inside or message.template):
                counts["skipped"] += 1
                session.rollback()
                continue
            state = _send(session, config, client, binding, to, today, message, inside=inside)
            counts[state] += 1
        if not settings.evening_first_enabled:
            return counts
        for binding in first_due(session, now, late=not usual):
            to = reachable(binding, True)
            if to is None:
                counts["skipped"] += 1
                session.rollback()
                continue
            message = _first_message(session, binding, today)
            state = _send(session, config, client, binding, to, today, message, inside=True)
            counts[state] += 1
    return counts
