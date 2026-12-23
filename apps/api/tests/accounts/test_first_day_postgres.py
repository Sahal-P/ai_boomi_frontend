"""A household's first day from an ad, through real PostgreSQL and the real processor
(docs/first-day-round/contract.md). Meta is a recording fake; synthetic numbers only."""

import threading
import time
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.ledger import Transaction
from finboy.db.models.visits import SignupVisit
from finboy.db.models.whatsapp import WhatsAppBinding, WhatsAppDelivery, WhatsAppReceipt
from finboy.services.accounts import visits
from finboy.services.whatsapp import english, malayalam, pilot, processor
from finboy.services.whatsapp.events import AdClick, InboundQuestion
from finboy.services.whatsapp.receipts import admit
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import delete, func, select

from .support import FIRST, SECOND, Phone
from .test_premium_whatsapp_postgres import cleanup, trial_signup  # noqa: F401

pytestmark = pytest.mark.integration


def kinds(pg, receipt_id) -> list[str]:
    with pg() as session:
        return sorted(
            session.scalars(
                select(WhatsAppDelivery.kind).where(WhatsAppDelivery.receipt_id == receipt_id)
            )
        )


def last_receipt(pg, phone: Phone) -> WhatsAppReceipt:
    with pg() as session:
        return session.scalars(
            select(WhatsAppReceipt)
            .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppReceipt.binding_id)
            .where(WhatsAppBinding.user_id == phone.household())
            .order_by(WhatsAppReceipt.received_at.desc())
        ).first()


def test_the_first_free_entry_brings_the_trial_and_then_the_evening_offer(cleanup):  # noqa: F811
    settings, pg, config = cleanup
    phone = Phone(pg, trial_signup(settings, evening_checkin_enabled=True), config, FIRST)
    assert phone.say("Hi FinBoy")
    card, invite, ask = phone.say("milk 50")
    assert card["buttons"] and invite["url_button"][0] == english.START_TRIAL_BUTTON
    assert ask["text"] == english.EVENING_ASK
    # The entry's card, Start My Free Trial in the offer slot, the check-in in the follow-up one.
    assert kinds(pg, last_receipt(pg, phone).id) == ["interactive", "offer", "reminder"]
    (second,) = phone.say("bread 30")  # offered once, never twice
    assert second["buttons"] and english.EVENING_ASK not in second.get("text", "")


def test_a_list_in_one_message_is_one_free_entry(cleanup, monkeypatch):  # noqa: F811
    settings, pg, config = cleanup
    phone = Phone(pg, trial_signup(settings), config, FIRST)
    assert phone.say("Hi FinBoy")
    # The model splits a typed list; with no model here, the test hands over its reading.
    real = pilot.statement.read_statements
    listed = [
        Statement("spent", 5000, None, "unknown", today_ist(), "groceries"),  # type: ignore[arg-type]
        Statement("spent", 3000, None, "unknown", today_ist(), "groceries"),  # type: ignore[arg-type]
    ]
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: listed)
    phone.say("milk 50, bread 30")
    monkeypatch.setattr(pilot.statement, "read_statements", real)
    with pg() as session:
        made = select(func.count()).select_from(Transaction)
        assert session.scalar(made.where(Transaction.user_id == phone.household())) == 2
    (second,) = phone.say("eggs 60")
    assert second["buttons"], "the two-item list was one entry, so this one is still free"
    (paused,) = phone.say("tea 10")
    assert paused["text"].startswith(english.FREE_ENTRIES_USED)


def test_a_click_to_whatsapp_ad_is_where_the_household_came_from(cleanup):  # noqa: F811
    settings, pg, config = cleanup
    phone = Phone(pg, settings, config, SECOND)
    ad = AdClick("120253152540100520", "ad", "instagram")
    phone.send(
        InboundQuestion("wamid." + uuid4().hex, SECOND, datetime.now(UTC), "text", "chai 20", ad=ad)
    )
    with pg() as session:
        visit = session.scalars(
            select(SignupVisit).where(SignupVisit.user_id == phone.household())
        ).one()
        assert (visit.source, visit.medium, visit.campaign, visit.content) == (
            "meta",
            "whatsapp_ad",
            "120253152540100520",
            None,
        )
        assert (visit.landing, visit.browser, visit.platform) == (
            "/whatsapp-ad",
            "instagram",
            "other",
        )
        assert visit.created_at == visit.tapped_at == visit.joined_at
        assert visits.REF.fullmatch(visit.ref)
        rows = visits.funnel(session, datetime(2026, 1, 1, tzinfo=UTC))
        (row,) = [row for row in rows if row.campaign == "120253152540100520"]
        assert (row.source, row.medium, row.signed_up, row.direct) == (
            "meta",
            "whatsapp_ad",
            1,
            False,
        )
        session.execute(delete(SignupVisit).where(SignupVisit.id == visit.id))
        session.commit()


def test_a_language_asked_for_in_words_is_chosen(cleanup):  # noqa: F811
    settings, pg, config = cleanup
    phone = Phone(pg, settings, config, FIRST)
    assert phone.say("Hi FinBoy")
    (chosen,) = phone.say("Malayalathil praa")
    assert chosen["text"] == malayalam.LANGUAGE_CHOSEN
    with pg() as session:
        binding = session.scalars(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == phone.household())
        ).one()
        assert binding.language == "ml"


def test_two_messages_sent_together_are_both_answered_in_order(cleanup, monkeypatch):  # noqa: F811
    """13 December 2026: "Brunch" arrived while "Breakfast" was still being read, ran at the same
    time, failed and was never answered."""
    settings, pg, config = cleanup
    phone = Phone(pg, settings, config, FIRST)
    assert phone.say("Hi FinBoy")
    assert phone.say("milk 30")
    real = pilot.statement.read_statements
    reading, release, order = threading.Event(), threading.Event(), []

    def slow(text, *args):
        order.append(text)
        if text.startswith("Breakfast"):
            reading.set()
            release.wait(10)
        return real(text, *args)

    monkeypatch.setattr(pilot.statement, "read_statements", slow)
    now = datetime.now(UTC)
    questions = [
        InboundQuestion("wamid." + uuid4().hex, FIRST, now, "text", "Breakfast 50"),
        InboundQuestion("wamid." + uuid4().hex, FIRST, now, "text", "Brunch 80"),
    ]
    with pg() as session:
        admitted = admit(session, config, questions, [], settings=settings)
    threads = [
        threading.Thread(
            target=processor.process_question,
            args=(pg, settings, config, item.receipt_id, item.question),
        )
        for item in admitted
    ]
    threads[0].start()
    assert reading.wait(10)
    threads[1].start()
    time.sleep(0.5)  # long enough for the second to start, if it didn't wait its turn
    assert order == ["Breakfast 50"]
    release.set()
    for thread in threads:
        thread.join(30)
    assert order == ["Breakfast 50", "Brunch 80"]
    with pg() as session:
        done = session.execute(
            select(WhatsAppReceipt.state, WhatsAppReceipt.error_code).where(
                WhatsAppReceipt.id.in_([item.receipt_id for item in admitted])
            )
        ).all()
        assert sorted(done) == [("completed", None), ("completed", None)]
        made = select(func.count()).select_from(Transaction)
        assert session.scalar(made.where(Transaction.user_id == phone.household())) == 3
