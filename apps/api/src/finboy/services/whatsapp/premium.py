"""FinBoy Premium on WhatsApp (docs/subscription-round/contract.md).

On the Free plan, a voice note, a photo or screenshot, a statement PDF or an AI question gets a
short reply in the person's language with their own pay link; nothing is downloaded, transcribed
or metered first. Typed entries and check-ups stay free. Inside the 24-hour window, one line
follows a reply as the trial ends — once per stage, in the reply's follow-up slot that a due
reminder may already have taken (then it waits for the next message).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finboy.core.clock import IST
from finboy.core.config import Settings
from finboy.db.models.billing import BillingProfile, RazorpayEnrollment
from finboy.db.models.core import User
from finboy.db.models.ledger import EmailSource, SourceEvent, Transaction
from finboy.services.billing import checkout, links, plans, setups

if TYPE_CHECKING:
    from finboy.services.whatsapp.pilot import Conversation

# The message kinds that need Premium, and the reply each gets on the Free plan.
REPLIES = {"audio": "PREMIUM_VOICE", "image": "PREMIUM_PHOTO", "document": "PREMIUM_STATEMENT"}


def allowed(conversation: Conversation) -> bool:
    """Pilot households and the owner always are; self-serve households while on Premium, and a
    free entry's voice note from one that waits to start its trial."""
    if not conversation.self_serve:
        return True
    plan = plans.plan_for(conversation.session, conversation.settings, conversation.binding.user_id)
    return plan.premium or (plan.awaiting_trial and free_message(conversation))


def pay_link(conversation: Conversation) -> str:
    user_id = conversation.binding.user_id
    epoch = conversation.session.get(User, user_id).session_epoch  # type: ignore[union-attr]
    return links.link(conversation.settings, user_id, epoch, conversation.language)


def is_command(text: str) -> bool:
    return " ".join(text.split()).casefold() in {
        "premium",
        "autopay",
        "autopay status",
        "प्रीमियम",
        "ऑटोपे",
        "പ്രീമിയം",
        "ഓട്ടോപേ",
    }


def can_offer(conversation: Conversation) -> bool:
    settings = conversation.settings
    return (
        conversation.self_serve and settings.billing_enabled and settings.billing_checkout_enabled
    )


def can_start(conversation: Conversation) -> bool:
    plan = plans.plan_for(conversation.session, conversation.settings, conversation.binding.user_id)
    return plan.can_pay(datetime.now(UTC))


def awaiting_trial(conversation: Conversation) -> plans.Plan | None:
    """The plan of a household that signed up in WhatsApp and hasn't started its trial yet."""
    if not conversation.self_serve or not conversation.settings.billing_enabled:
        return None
    plan = plans.plan_for(conversation.session, conversation.settings, conversation.binding.user_id)
    return plan if plan.awaiting_trial else None


def entries_made(conversation: Conversation) -> int:
    return entries_of(conversation.session, conversation.binding.user_id)


def entries_of(session: Session, user_id: UUID) -> int:
    """The free entries a household has used (docs/first-day-round/contract.md).

    Each WhatsApp diary message that saved something counts once, however many items it listed.
    Any other record counts on its own. Undone ones still count, so Undo can't hand an entry back.
    """
    diary = session.execute(
        select(EmailSource.provider_message_id, SourceEvent.transaction_id)
        .join(SourceEvent, SourceEvent.email_source_id == EmailSource.id)
        .where(
            EmailSource.user_id == user_id,
            EmailSource.source == "whatsapp_voice",
            SourceEvent.transaction_id.is_not(None),
        )
    ).all()
    # A message of several items is saved as "<message ID>#1", "#2", ... (pilot._record_many).
    messages = {message_id.split("#", 1)[0] for message_id, _ in diary}
    records = session.scalar(
        select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)
    )
    return len(messages) + max((records or 0) - len({record for _, record in diary}), 0)


def diary_paused(session: Session, settings: Settings, user_id: UUID) -> bool:
    """Whether a typed or spoken entry from this household would wait for its trial now: a
    WhatsApp sign-up that used its free entries, or one whose trial ended without a plan. The
    evening check-in skips such a household (docs/first-day-round/contract.md)."""
    if not settings.billing_enabled:
        return False
    plan = plans.plan_for(session, settings, user_id)
    if plan.state != "free" or plan.at_home:
        return False
    if plan.awaiting_trial:
        free = settings.whatsapp_trial_free_entries
        return free < 1 or entries_of(session, user_id) >= free
    return plan.trial_requires_setup or (
        settings.whatsapp_trial_gate == "all"
        or (
            settings.whatsapp_trial_gate == "tester"
            and user_id == settings.whatsapp_trial_gate_household_id
        )
    )


def free_message(conversation: Conversation) -> bool:
    """Whether this message reaches the diary of a household waiting to start its trial.

    Typed messages and taps always do, so its cards keep taking fixes; the diary itself pauses
    new entries and questions once the free entries are used (`entries_used_up`). A voice note
    is heard before it is read, so it waits then too. Photos and statements wait for the trial.
    """
    free = conversation.settings.whatsapp_trial_free_entries
    kind = conversation.question.kind
    if free < 1 or kind not in {"text", "button", "audio"}:
        return False
    return kind != "audio" or entries_made(conversation) < free


def entries_used_up(conversation: Conversation) -> plans.Plan | None:
    """The plan once a household waiting to start its trial has used its free entries."""
    plan = awaiting_trial(conversation)
    if plan is None or entries_made(conversation) < (
        conversation.settings.whatsapp_trial_free_entries
    ):
        return None
    return plan


def diary_gate_enabled(conversation: Conversation) -> bool:
    settings = conversation.settings
    return (
        conversation.self_serve
        and settings.billing_enabled
        and (
            settings.whatsapp_trial_gate == "all"
            or (
                settings.whatsapp_trial_gate == "tester"
                and conversation.binding.user_id == settings.whatsapp_trial_gate_household_id
            )
        )
    )


def paused_diary_plan(conversation: Conversation) -> plans.Plan | None:
    if not conversation.self_serve or not conversation.settings.billing_enabled:
        return None
    plan = plans.plan_for(conversation.session, conversation.settings, conversation.binding.user_id)
    if plan.at_home:
        return None  # a Home Fund's family is never stopped by a plan
    if plan.state != "free" or (plan.awaiting_trial and free_message(conversation)):
        return None
    return plan if plan.trial_requires_setup or diary_gate_enabled(conversation) else None


def show(conversation: Conversation, *, paused: plans.Plan | None = None) -> str | None:
    session, settings = conversation.session, conversation.settings
    words = conversation.words
    user_id = conversation.binding.user_id
    now = datetime.now(UTC)
    plan = paused or plans.plan_for(session, settings, user_id, now)
    prefix = ""
    if paused is not None and not plan.awaiting_trial:
        prefix = (
            words.AUTOPAY_DIARY_PAUSED if plan.paid_through else words.AUTOPAY_TRIAL_ENDED
        ) + "\n\n"

    if plan.at_home:
        from finboy.services.whatsapp import fund

        return conversation.done(conversation.send(fund.words(conversation).FREE_FOR_YOU))
    if not conversation.self_serve or plan.state == "included":
        return conversation.done(conversation.send(words.AUTOPAY_INCLUDED))
    enrollment = checkout.open_enrollment(session, user_id)
    if enrollment and enrollment.status != "created" and enrollment.product != "premium":
        return _fund_plan(conversation, plan, enrollment)
    if enrollment and enrollment.status != "created":
        if enrollment.status in {"pending", "halted", "paused"}:
            return conversation.done(conversation.send(prefix + words.AUTOPAY_ATTENTION))
        if paused is not None:
            return conversation.done(conversation.send(prefix + words.AUTOPAY_ON))
        if plan.next_charge_on:
            date = plan.next_charge_on.strftime("%d/%m/%Y")
            return conversation.done(conversation.send(words.AUTOPAY_SET.format(date=date)))
        return conversation.done(conversation.send(words.AUTOPAY_ON))
    if plan.pays_home and (card := _fund_card(conversation)) is not None:
        return card
    if not can_offer(conversation) or not plan.can_pay(now):
        return conversation.done(conversation.send(prefix + words.AUTOPAY_UNAVAILABLE))
    trial_ended = paused is not None and plan.paid_through is None
    if plan.awaiting_trial:
        lead = _waiting_line(conversation) if paused is not None else ""
        text, button = lead + words.START_TRIAL_MESSAGE, words.START_TRIAL_BUTTON
    elif trial_ended:
        text, button = words.TRIAL_CHECKOUT_BODY, words.TRIAL_CHECKOUT_BUTTON
    else:
        text, button = prefix + words.PAYMENT_PRICE, words.AUTOPAY_BUTTON
    conversation.binding.last_language = conversation.language
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=text,
        url_button=(button, pay_link(conversation)),
    )
    if sent and plan.awaiting_trial:
        setups.card_sent(session, user_id, now)
        session.commit()
    return conversation.done(sent)


def _fund_plan(
    conversation: Conversation, plan: plans.Plan, enrollment: RazorpayEnrollment
) -> str | None:
    """ "premium" from someone whose Home Fund AutoPay is on: what it covers, the next payment."""
    from finboy.services.whatsapp import fund

    fw = fund.words(conversation)
    if enrollment.status in {"pending", "halted", "paused"}:
        return conversation.done(conversation.send(fw.PLAN_ATTENTION))
    day = plan.next_charge_on.strftime("%d/%m/%Y") if plan.next_charge_on else None
    price = plans.PRODUCTS[enrollment.product].price_minor
    return conversation.done(conversation.send(fw.plan_on(price, day)))


def _fund_card(conversation: Conversation) -> str | None:
    """Someone who pays for a Home Fund is offered that, which includes Premium, not ₹99."""
    from finboy.services.whatsapp import fund, fund_pay

    seat = fund.seat_of(conversation)
    if seat is None or not fund_pay.on_sale(conversation.settings):
        return None
    return fund_pay.start_card(conversation, seat)


def _waiting_line(conversation: Conversation) -> str:
    """Why the diary of a household waiting to start its trial didn't take this message: its free
    entries are used, or a photo waits for the trial while typed and spoken entries are free.
    With no free entries the button needs no reason, as before they existed."""
    free = conversation.settings.whatsapp_trial_free_entries
    if free < 1:
        return ""
    if entries_made(conversation) >= free:
        return conversation.words.FREE_ENTRIES_USED + "\n\n"
    if conversation.question.kind == "image":
        return conversation.words.FREE_ENTRIES_PHOTO + "\n\n"
    return ""


def invite(conversation: Conversation) -> bool:
    """After the reply: Start My Free Trial follows a waiting household's third entry (or its
    last free one, if that comes sooner), once, in the reply's offer slot. An entry put back or
    corrected later isn't a new one. Returns whether it took that slot, so the evening
    check-in's offer takes the next one (docs/day-two-round/contract.md)."""
    plan = awaiting_trial(conversation)
    if (
        plan is None
        or plan.pays_home  # the Home Fund's own card is theirs
        or not (conversation.saved and conversation.entered and can_offer(conversation))
    ):
        return False
    session, words, settings = conversation.session, conversation.words, conversation.settings
    after = min(settings.whatsapp_trial_card_after, settings.whatsapp_trial_free_entries)
    if entries_made(conversation) != after:
        return False
    enrollment = checkout.open_enrollment(session, conversation.binding.user_id)
    if not plan.can_pay(datetime.now(UTC)) or (enrollment and enrollment.status != "created"):
        return False  # checkout is already under way
    conversation.binding.last_language = conversation.language
    user_id = conversation.binding.user_id
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=words.START_TRIAL_MESSAGE,
        url_button=(words.START_TRIAL_BUTTON, pay_link(conversation)),
        offer=True,
    )
    if sent:
        setups.card_sent(session, user_id, datetime.now(UTC))
        session.commit()
    return True  # the slot is used, whether or not Meta took the message


def refuse(conversation: Conversation, reply: str) -> str | None:
    """The Free plan's answer to a Premium feature; the receipt records `premium_required`.
    Someone at home in a Home Fund is only asked to type it: no price and no reason."""
    from finboy.services.whatsapp import fund, fund_pay

    plan = plans.plan_for(conversation.session, conversation.settings, conversation.binding.user_id)
    if plan.at_home:
        fw = fund.words(conversation)
        text = {"PREMIUM_PHOTO": fw.TYPE_PHOTO, "PREMIUM_STATEMENT": fw.TYPE_FILE}.get(
            reply, fw.TYPE_VOICE
        )
        return conversation.done(conversation.send(text), "premium_required")
    seat = fund.seat_of(conversation) if plan.pays_home else None
    if seat is not None and fund_pay.on_sale(conversation.settings):
        return fund_pay.start_card(conversation, seat)
    text = getattr(conversation.words, reply).format(link=pay_link(conversation))
    return conversation.done(conversation.send(text), "premium_required")


def days_left(plan: plans.Plan, now: datetime) -> int:
    """Calendar days in India until the trial's last day; 0 on that day."""
    if plan.trial_ends_at is None:
        return 0
    return (plan.trial_ends_at.astimezone(IST).date() - now.astimezone(IST).date()).days


def stage(plan: plans.Plan, now: datetime) -> str | None:
    """Which trial nudge is due: 3 days left, the last day, or just ended (then never again)."""
    if plan.state == "grace":
        return "renewal_failed"
    if plan.trial_ends_at is None or plan.paid_through is not None or plan.renewal == "autopay":
        return None
    left = days_left(plan, now)
    if plan.state == "free":
        return "trial_over" if left >= -7 else None
    if left <= 0:
        return "trial_last"
    return "trial_3d" if left <= 3 else None


def nudge(conversation: Conversation) -> None:
    """After a reply: the trial-ending line, if one is due and not yet sent for this stage."""
    if not conversation.self_serve or not conversation.settings.billing_enabled:
        return
    session, user_id = conversation.session, conversation.binding.user_id
    session.rollback()
    now = datetime.now(UTC)
    plan = plans.plan_for(session, conversation.settings, user_id, now)
    if plan.at_home or (plan.pays_home and plan.product != "home_fund"):
        return  # nobody at home hears about a plan, and a payer has the Home Fund's own card
    if plan.state == "free" and (plan.trial_requires_setup or diary_gate_enabled(conversation)):
        return
    due = stage(plan, now)
    if plan.product == "home_fund" and due != "renewal_failed":
        return  # the free month was the fund's; the start card says what follows
    profile = session.get(BillingProfile, user_id)
    if due is None or (profile is not None and profile.last_nudge == due):
        session.rollback()
        return
    words, link = conversation.words, pay_link(conversation)
    text = {
        "trial_3d": words.TRIAL_ENDING.format(days=max(days_left(plan, now), 1), link=link),
        "trial_last": words.TRIAL_LAST_DAY.format(link=link),
        "trial_over": words.TRIAL_OVER.format(link=link),
        "renewal_failed": words.RENEWAL_FAILED.format(link=link),
    }[due]
    if plan.product == "home_fund":
        from finboy.services.whatsapp import fund

        text = fund.words(conversation).payment_failed(link)
    session.commit()
    sent = conversation.reply(
        session,
        conversation.config,
        conversation.client,
        conversation.receipt,
        conversation.question,
        text=text,
        reminder=True,
    )
    if not sent:
        return
    profile = session.get(BillingProfile, user_id, with_for_update=True)
    if profile is None:
        profile = BillingProfile(user_id=user_id)
        session.add(profile)
    profile.last_nudge = due
    session.commit()
