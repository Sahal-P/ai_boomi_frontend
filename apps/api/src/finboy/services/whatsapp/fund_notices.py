"""What FinBoy tells the other person in a Home Fund by itself (docs/home-fund-round/contract.md).

The person who sent an invitation hears once that the other one joined. The payer also gets one
message when the fund runs low, and a summary once a week (`send_due`, from a timer). Everything
goes to that person's own number, checked against its hash: inside WhatsApp's 24-hour window as a
message, outside it as an approved template, or not at all. The (number, day) row in
`whatsapp_evening_sends` is written first, so nobody gets two unasked messages a day. Logs carry
kinds and outcomes only.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from types import ModuleType
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finboy.core.clock import IST
from finboy.core.config import Settings
from finboy.db.models.whatsapp import WhatsAppBinding
from finboy.services.conversations import store
from finboy.services.funds import members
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
