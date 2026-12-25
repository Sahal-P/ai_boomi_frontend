"""What the payer of a Home Fund is told about paying (docs/home-fund-round/contract.md).

Only the payer ever gets these lines: the card that starts the free month, after the family's
third entry and whenever their side is paused, and what happens to AutoPay when a fund closes.
Nothing here is sent to the person at home.
"""

import logging
from datetime import UTC, datetime
from types import ModuleType
from typing import TYPE_CHECKING

from finboy.core.errors import AccessError
from finboy.services.billing import checkout, mandates, plans
from finboy.services.billing.plans import fund_on_sale as on_sale
from finboy.services.funds import access
from finboy.services.funds.members import Seat
from finboy.services.whatsapp import premium

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)


def _card(conversation: Conversation, seat: Seat, allowed: access.Access) -> tuple[str, str]:
    """The card's words and its button: 30 free days once per payer, then just the price."""
    from finboy.services.whatsapp import fund

    fw = fund.words(conversation)
    plan = allowed.plan
    had = plan is not None and (
        plan.fund_free_until is not None
        or (plan.product == "home_fund" and plan.paid_through is not None)
    )
    if had:
        return (fw.STOPPED_LEAD if not allowed.open else "") + fw.RESTART_CARD, fw.RESTART_BUTTON
    lead = fw.paused_lead(allowed.entries) if not allowed.open else ""
    return lead + fw.START_CARD, fw.START_BUTTON


def start_card(conversation: Conversation, seat: Seat) -> str | None:
    """The reply while the payer's side is paused."""
    session, settings = conversation.session, conversation.settings
    conversation.settling = True
    allowed = access.for_payer(session, settings, seat)
    if not on_sale(settings):
        session.rollback()
        sent = conversation.send(conversation.words.AUTOPAY_UNAVAILABLE)
        return conversation.done(sent, "premium_required")
    text, button = _card(conversation, seat, allowed)
    seat.fund.start_told_at = seat.fund.start_told_at or datetime.now(UTC)
    conversation.binding.last_language = conversation.language
    session.commit()
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=text,
        url_button=(button, premium.pay_link(conversation)),
    )
    return conversation.done(sent, "premium_required")


def offer_start(conversation: Conversation, seat: Seat) -> bool:
    """Once, after a reply to the payer, when the family has made its third entry. Returns
    whether it took the reply's offer slot."""
    session, settings = conversation.session, conversation.settings
    if seat.role != "payer" or seat.fund.start_told_at is not None or not on_sale(settings):
        return False
    allowed = access.for_payer(session, settings, seat)
    if not allowed.card_due or not allowed.open:
        return False
    text, button = _card(conversation, seat, allowed)
    session.commit()
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=text,
        url_button=(button, premium.pay_link(conversation)),
        offer=True,
    )
    if sent:
        seat.fund.start_told_at = datetime.now(UTC)
        session.commit()
        logger.info("fund.start_card", extra={"outcome": "sent"})
    return True


def autopay_stops(conversation: Conversation, fw: ModuleType) -> str:
    """Said before a payer closes the fund, when its AutoPay is on."""
    open_now = checkout.open_enrollment(
        conversation.session, conversation.binding.user_id, fund=True
    )
    return fw.AUTOPAY_STOPS if open_now is not None and open_now.status != "created" else ""


def autopay_after(conversation: Conversation, fw: ModuleType) -> str:
    """What became of the AutoPay of a fund someone else ended, for the payer who had set it up."""
    plan = plans.plan_for(conversation.session, conversation.settings, conversation.binding.user_id)
    if plan.product != "home_fund" or plan.renewal is None:
        return ""
    return fw.AUTOPAY_STOPPING if autopay_stops(conversation, fw) else fw.AUTOPAY_OFF


def stop_paying(conversation: Conversation, seat: Seat, fw: ModuleType) -> str:
    """A closed fund's AutoPay ends with it, whoever closed it. What the payer is told; when
    Razorpay can't be reached the billing job keeps trying (services/billing/renewals.py)."""
    payer = seat.payer
    if payer is None:
        return ""
    try:
        stopped = mandates.stop_fund(conversation.session, conversation.settings, payer.user_id)
    except AccessError:
        conversation.session.rollback()
        logger.warning("fund.autopay_stop", extra={"outcome": "failed"})
        return fw.AUTOPAY_STOPPING
    if stopped:
        logger.info("fund.autopay_stop", extra={"outcome": "stopped"})
    return fw.AUTOPAY_OFF if stopped else ""
