"""Stopping AutoPay from WhatsApp (SCRUM-87, docs/safety-net-round/contract.md).

"stop autopay" brings a card with the day Premium lasts to, and Yes cancels at Razorpay as the
website does. FinBoy never brings it up by itself, with one exception: someone on AutoPay who
sends STOP is told that it is still on. After STOP no button works, so the words alone stop it.
"""

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy.orm import Session

from finboy.core.clock import IST
from finboy.core.errors import AccessError
from finboy.services.billing import checkout, mandates, plans
from finboy.services.whatsapp import prompts

if TYPE_CHECKING:
    from finboy.db.models.whatsapp import WhatsAppPrompt
    from finboy.services.whatsapp.pilot import Conversation

logger = logging.getLogger(__name__)


def is_on(session: Session, user_id: UUID) -> bool:
    """Whether Razorpay may charge this household: set up, not only started."""
    enrollment = checkout.open_enrollment(session, user_id)
    return enrollment is not None and enrollment.status != "created"


def _question(conversation: Conversation) -> str:
    """ "Stop AutoPay?" with the day Premium lasts to, when there is one."""
    from finboy.services.whatsapp import fund

    words = conversation.words
    now = datetime.now(UTC)
    plan = plans.plan_for(
        conversation.session, conversation.settings, conversation.binding.user_id, now
    )
    if plan.product == "home_fund" and plan.renewal == "autopay":
        ends = plans.covered_until(plan, now)
        day = words.date_label(ends.astimezone(IST).date()) if ends is not None else None
        return fund.words(conversation).stop_autopay_ask(day)
    if plan.state == "trial" and plan.trial_ends_at is not None:
        until = plan.trial_ends_at.astimezone(IST).date()
        return words.AUTOPAY_STOP_TRIAL.format(date=words.date_label(until))
    if plan.paid_through is not None and plan.paid_through > now:
        until = plan.paid_through.astimezone(IST).date()
        return words.AUTOPAY_STOP_PAID.format(date=words.date_label(until))
    return words.AUTOPAY_STOP_NOW


def ask(conversation: Conversation) -> str | None:
    session, binding, words = conversation.session, conversation.binding, conversation.words
    conversation.settling = True
    if not is_on(session, binding.user_id):
        session.rollback()
        return conversation.done(conversation.send(words.AUTOPAY_NOT_ON))
    text = _question(conversation)
    prompt = prompts.open_prompt(session, binding, "stop_autopay")
    session.commit()
    sent = conversation.send(
        text,
        [
            (prompts.button(prompt, "stopautopay"), words.AUTOPAY_STOP_YES),
            (prompts.button(prompt, "keepautopay"), words.AUTOPAY_STOP_NO),
        ],
    )
    if sent:
        conversation.speak(text)
    return conversation.done(sent)


def choice(conversation: Conversation, prompt: WhatsAppPrompt, picked: str) -> str | None:
    session, words = conversation.session, conversation.words
    conversation.settling = True
    if picked == "keepautopay":
        prompts.answer(prompt)
        session.commit()
        return conversation.done(conversation.send(words.AUTOPAY_KEPT))
    user_id, prompt_id = conversation.binding.user_id, prompt.id
    session.rollback()  # the card stays open until Razorpay has confirmed
    text = _stop(conversation, user_id)
    if text != words.AUTOPAY_NOT_STOPPED:
        answered = prompts.claim(session, conversation.binding, prompt_id)
        if answered is not None:
            prompts.answer(answered)
        session.commit()
    return conversation.done(conversation.send(text))


def _stop(conversation: Conversation, user_id: UUID) -> str:
    """Cancels at Razorpay and returns what to say. Nothing is called stopped until it is."""
    session, words = conversation.session, conversation.words
    if not is_on(session, user_id):
        session.rollback()
        return words.AUTOPAY_NOT_ON
    try:
        mandates.turn_off(session, conversation.settings, user_id)
    except AccessError:
        session.rollback()
        logger.warning("billing.autopay_stop", extra={"stage": "whatsapp", "outcome": "failed"})
        return words.AUTOPAY_NOT_STOPPED
    logger.info("billing.autopay_stop", extra={"stage": "whatsapp", "outcome": "stopped"})
    return words.AUTOPAY_STOPPED


def stop_while_off(conversation: Conversation) -> str | None:
    """ "stop autopay" after STOP: the person has said it twice, and no card could be answered."""
    text = _stop(conversation, conversation.binding.user_id)
    sent = conversation.reply(
        conversation.session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=text,
        allow_disabled=True,
    )
    return conversation.done(sent)


def still_on(conversation: Conversation) -> str:
    """The line STOP's reply adds for a household on AutoPay, or nothing."""
    if not conversation.self_serve or not is_on(conversation.session, conversation.binding.user_id):
        return ""
    return "\n" + conversation.words.AUTOPAY_AFTER_STOP
