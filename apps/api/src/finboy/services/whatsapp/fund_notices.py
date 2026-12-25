"""What FinBoy tells the other person in a Home Fund by itself (docs/home-fund-round/contract.md).

The person who sent an invitation hears once that the other one joined. The payer also gets one
message when the fund runs low, and a summary once a week (`send_due`, from a timer). Everything
goes to that person's own number, checked against its hash: inside WhatsApp's 24-hour window as a
message, outside it as an approved template, or not at all. The (number, day) row in
`whatsapp_evening_sends` is written first, so nobody gets two unasked messages a day. Logs carry
kinds and outcomes only.

`finboy.services.pilot.cli fund` runs `send_due` from an hourly timer. It sends only in the
payer's own evening, from the country code of their number: a low balance on any day, once until
money is added, and the week's summary on Sunday, or on Monday when Sunday's message was used.
Nothing goes out while their side is paused, after either person leaves, or once they switch it
off or send STOP.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from types import ModuleType
from typing import TYPE_CHECKING
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import exists, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, aliased, sessionmaker

from finboy.core.clock import IST
from finboy.core.config import Settings
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundMember, FundTopup
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppBinding
from finboy.services.assistant.language import money
from finboy.services.conversations import store
from finboy.services.funds import access, members, totals, views
from finboy.services.funds.members import Seat
from finboy.services.whatsapp import (
    checkin,
    evening,
    fund_english,
    fund_hindi,
    fund_malayalam,
    prompts,
)
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.meta import MetaClient, MetaUnavailable, SendUnknown

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)
WORDS = {"en": fund_english, "hi": fund_hindi, "ml": fund_malayalam}

EVENING = (time(18), time(21))
SUNDAY, MONDAY = 6, 0
# A summary this recent was this week's.
WEEKLY = timedelta(days=5)
# After two weeks in which nothing was added or spent, the summary waits for the family.
QUIET = timedelta(days=14)
# Where a country code's evening is. A country with several time zones goes by its largest; any
# other code goes by India's evening, which is night only in the Pacific.
ZONES = {
    "1": "America/New_York",
    "20": "Africa/Cairo",
    "27": "Africa/Johannesburg",
    "31": "Europe/Amsterdam",
    "33": "Europe/Paris",
    "34": "Europe/Madrid",
    "39": "Europe/Rome",
    "41": "Europe/Zurich",
    "43": "Europe/Vienna",
    "44": "Europe/London",
    "45": "Europe/Copenhagen",
    "46": "Europe/Stockholm",
    "47": "Europe/Oslo",
    "48": "Europe/Warsaw",
    "49": "Europe/Berlin",
    "60": "Asia/Kuala_Lumpur",
    "61": "Australia/Sydney",
    "64": "Pacific/Auckland",
    "65": "Asia/Singapore",
    "81": "Asia/Tokyo",
    "91": "Asia/Kolkata",
    "353": "Europe/Dublin",
    "356": "Europe/Malta",
    "852": "Asia/Hong_Kong",
    "960": "Indian/Maldives",
    "965": "Asia/Kuwait",
    "966": "Asia/Riyadh",
    "968": "Asia/Muscat",
    "971": "Asia/Dubai",
    "972": "Asia/Jerusalem",
    "973": "Asia/Bahrain",
    "974": "Asia/Qatar",
}


def zone(number: str) -> ZoneInfo:
    """The time zone of a WhatsApp number, from its country code."""
    codes = (number[:length] for length in (3, 2, 1))
    return ZoneInfo(next((ZONES[code] for code in codes if code in ZONES), "Asia/Kolkata"))


@dataclass(frozen=True)
class Notice:
    """One message: its kind, its words, and the card its buttons belong to. Outside the 24-hour
    window the approved template goes instead, with the same values and buttons."""

    kind: str
    text: str
    template: str | None = None
    values: tuple[str, ...] = ()
    buttons: tuple[tuple[str, str], ...] = ()  # (choice, title), on a "fund_menu" card


def binding_of(session: Session, user_id: UUID) -> WhatsAppBinding | None:
    """The WhatsApp chat this person last wrote from, while replies are on."""
    return session.scalar(
        select(WhatsAppBinding)
        .where(
            WhatsAppBinding.user_id == user_id,
            WhatsAppBinding.enabled.is_(True),
            WhatsAppBinding.consented_at.is_not(None),
        )
        .order_by(WhatsAppBinding.last_inbound_at.desc())
        .limit(1)
    )


def words_for(binding: WhatsAppBinding) -> ModuleType:
    return WORDS[evening._language(binding)]


def deliver(
    session: Session,
    settings: Settings,
    config: ChannelConfig,
    client: MetaClient,
    binding: WhatsAppBinding,
    fund_id: UUID,
    notice: Notice,
    now: datetime,
    day: date,
    *,
    must_claim: bool = True,
) -> str:
    """Claim the day, send and record how that went. "skipped" when nothing may go out: the day
    is taken (unless `must_claim` is off), the number is unknown, or only a template that isn't
    set up could reach this person."""
    inside = evening._inside(binding, now)
    to = checkin.number(settings, config, binding, True)
    if to is None or not (inside or notice.template):
        return "skipped"
    language = evening._language(binding)
    row = evening.claim(session, binding, day, notice.kind, "message" if inside else "template")
    if row is None and must_claim:
        session.rollback()
        return "skipped"
    keys: Sequence[tuple[str, str]] = ()
    if notice.buttons:
        card = prompts.open_prompt(session, binding, "fund_menu", fund_id=fund_id)
        keys = [(prompts.button(card, choice), title) for choice, title in notice.buttons]
    session.commit()
    outbound: str | None = None
    if not _allowed(session, binding.id):
        state = "failed"
    else:
        client.allow(to)  # this binding's own number, checked against its hash
        try:
            if not inside:
                outbound = client.send_template(
                    to,
                    name=notice.template or "",
                    language=language,
                    parameters=list(notice.values),
                    quick_replies=[key for key, _ in keys],
                )
            elif keys:
                outbound = client.send_buttons(to, text=notice.text, buttons=list(keys))
            else:
                outbound = client.send(to, text=notice.text)
            state = "sent"
        except SendUnknown:
            state = "unknown"
        except MetaUnavailable:
            state = "failed"
    if row is not None:
        row.state, row.outbound_message_id = state, outbound
        row.updated_at = datetime.now(UTC)
    store.add_sent(
        session,
        config.messages,
        user_id=binding.user_id,
        kind="template" if not inside else "buttons" if keys else "text",
        text=notice.text,
        choices=[title for _, title in keys],
        outcome=state,
        language=language,
    )
    session.commit()
    logger.info("whatsapp.fund", extra={"stage": notice.kind, "outcome": state})
    return state


def _allowed(session: Session, binding_id: UUID) -> bool:
    """Lock consent through the send, like replies: a STOP that commits first blocks it."""
    binding = session.scalar(
        select(WhatsAppBinding)
        .where(WhatsAppBinding.id == binding_id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    return bool(binding and binding.enabled and binding.consented_at is not None)


def send_due(
    factory: sessionmaker[Session],
    settings: Settings,
    config: ChannelConfig,
    client: MetaClient,
    now: datetime,
) -> dict[str, int]:
    """This hour's messages to people who pay for a Home Fund. Counts only."""
    counts = {"sent": 0, "failed": 0, "unknown": 0, "skipped": 0}
    if not settings.home_fund_enabled:
        return counts
    with factory() as session:
        for fund_id, payer_id in _open_funds(session):
            try:
                state = _one(session, settings, config, client, fund_id, payer_id, now)
            except SQLAlchemyError:
                state = "failed"
                logger.warning("whatsapp.fund", extra={"stage": "due", "outcome": "failed"})
            session.rollback()
            if state is not None:
                counts[state] += 1
    return counts


def _open_funds(session: Session) -> list[tuple[UUID, UUID]]:
    """Funds both people are in, whose payer has replies switched on."""
    payer, home = aliased(FundMember), aliased(FundMember)
    rows = session.execute(
        select(Fund.id, payer.user_id)
        .join(payer, (payer.fund_id == Fund.id) & (payer.role == "payer"))
        .join(home, (home.fund_id == Fund.id) & (home.role == "home"))
        .join(User, User.id == payer.user_id)
        .where(
            Fund.closed_at.is_(None),
            payer.left_at.is_(None),
            home.left_at.is_(None),
            User.deleted_at.is_(None),
            User.suspended_at.is_(None),
            exists().where(
                WhatsAppBinding.user_id == payer.user_id,
                WhatsAppBinding.enabled.is_(True),
                WhatsAppBinding.consented_at.is_not(None),
            ),
        )
        .order_by(Fund.id)
    ).all()
    session.rollback()
    return [(fund_id, payer_id) for fund_id, payer_id in rows]


def _one(
    session: Session,
    settings: Settings,
    config: ChannelConfig,
    client: MetaClient,
    fund_id: UUID,
    payer_id: UUID,
    now: datetime,
) -> str | None:
    """At most one message for this fund: a low balance before the week's summary. None when
    nothing is due."""
    seat, binding = members.seat(session, payer_id), binding_of(session, payer_id)
    if seat is None or seat.fund.id != fund_id or seat.other is None or binding is None:
        return None  # someone left while this ran
    to = checkin.number(settings, config, binding, True)
    if to is None:
        return "skipped"
    local = now.astimezone(zone(to))
    if not EVENING[0] <= local.time() < EVENING[1]:
        return None
    if not access.for_payer(session, settings, seat, now).open:
        return None
    today = now.astimezone(IST).date()  # the family's day, as its entries are dated
    notice = _low(session, settings, seat, binding, today)
    if notice is None:
        notice = _week(session, settings, seat, binding, local, today)
    if notice is None:
        return None
    if not evening.nothing_unasked(session, binding.id, local.date()):
        return "skipped"
    # Marked together with the day's row, before the send, so a crash can't repeat it.
    low = notice.kind == "fund_low"
    before = seat.fund.low_told_at, seat.fund.week_told_at
    if low:
        seat.fund.low_told_at = now
    else:
        seat.fund.week_told_at = now
    state = deliver(session, settings, config, client, binding, fund_id, notice, now, local.date())
    if state in {"failed", "skipped"}:
        session.rollback()
        fund = session.get(Fund, fund_id, populate_existing=True)
        if fund is not None:
            fund.low_told_at, fund.week_told_at = before
            session.commit()
    return state


def _low(
    session: Session, settings: Settings, seat: Seat, binding: WhatsAppBinding, today: date
) -> Notice | None:
    """The fund went below the payer's limit, and they haven't been told since money was added."""
    fund = seat.fund
    if not fund.low_alerts or fund.low_told_at is not None:
        return None
    limit, found = totals.low_limit(session, fund), totals.balance(session, fund.id)
    if limit is None or not found.known or found.left_minor > limit:
        return None
    fw, days = words_for(binding), totals.days_left(session, fund.id, found.left_minor, today)
    sent, later = fw.LOW_BUTTONS
    return Notice(
        "fund_low",
        fw.low_message(found.left_minor, days),
        settings.whatsapp_fund_low_template,
        (fw.left_value(found.left_minor), fw.lasts_value(days)),
        (("fundadd", sent), ("fundlater", later)),
    )


def _week(
    session: Session,
    settings: Settings,
    seat: Seat,
    binding: WhatsAppBinding,
    now: datetime,  # in the payer's time zone
    today: date,
) -> Notice | None:
    """The seven days up to today, once a week while anything happens in the fund. The first one
    comes on the first Sunday after the day both had joined."""
    fund, told = seat.fund, seat.fund.week_told_at
    if (
        not fund.weekly
        or now.weekday() not in {SUNDAY, MONDAY}
        or (told is not None and now - told < WEEKLY)
        or not _busy(session, fund.id, now - QUIET)
    ):
        return None
    if told is None and seat.other is not None:
        both = max(seat.me.joined_at, seat.other.joined_at)
        if both.astimezone(now.tzinfo).date() == now.date():
            return None
    fw, found = words_for(binding), views.week(session, seat, today)
    return Notice(
        "fund_week",
        fw.week_message(found.added_minor, found.spent_minor, found.left_minor, found.biggest),
        settings.whatsapp_fund_week_template,
        (
            money(found.added_minor),
            money(found.spent_minor),
            fw.left_value(found.left_minor),
        ),
    )


def _busy(session: Session, fund_id: UUID, since: datetime) -> bool:
    return bool(
        session.scalar(
            select(
                exists().where(Transaction.fund_id == fund_id, Transaction.occurred_at >= since)
                | exists().where(FundTopup.fund_id == fund_id, FundTopup.created_at >= since)
            )
        )
    )


def joined(conversation: Conversation, seat: Seat) -> None:
    """Tell the person who sent the invitation. Best effort: they also see it on "home fund"."""
    session, settings = conversation.session, conversation.settings
    try:
        if seat.other is None:
            return
        name = members.shown_name(session, seat.me)
        binding = binding_of(session, seat.other.user_id)
        if binding is None:
            return
        fw, now = words_for(binding), datetime.now(UTC)
        notice = (
            Notice("fund_joined", fw.joined_notice(), settings.whatsapp_fund_joined_template)
            if seat.role == "home"
            else Notice("fund_joined", fw.payer_joined(name))
        )
        deliver(
            session,
            settings,
            conversation.config,
            conversation.client,
            binding,
            seat.fund.id,
            notice,
            now,
            now.astimezone(IST).date(),
            must_claim=False,
        )
    except SQLAlchemyError:
        session.rollback()
        logger.warning("whatsapp.fund", extra={"stage": "fund_joined", "outcome": "failed"})
