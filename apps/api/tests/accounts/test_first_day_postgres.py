"""A household's first day from an ad, through real PostgreSQL and the real processor
(docs/first-day-round/contract.md). Meta is a recording fake; synthetic numbers only."""

import threading
import time
from datetime import UTC, datetime, timedelta
from datetime import time as clock
from uuid import uuid4

import pytest
from finboy.core.clock import IST, today_ist
from finboy.db.models.core import User
from finboy.db.models.ledger import Transaction
from finboy.db.models.visits import SignupVisit
from finboy.db.models.whatsapp import (
    WhatsAppBinding,
    WhatsAppDelivery,
    WhatsAppEveningSend,
    WhatsAppReceipt,
)
from finboy.services.accounts import visits
from finboy.services.whatsapp import english, evening, malayalam, pilot, processor
from finboy.services.whatsapp.events import AdClick, InboundQuestion
from finboy.services.whatsapp.receipts import admit
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import delete, func, select

from .support import FIRST, SECOND, Meta, Phone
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


def test_the_first_entry_only_asks_for_one_more_and_the_offers_come_later(cleanup):  # noqa: F811
    """docs/day-two-round/contract.md: nothing competes with the first entry's question."""
    settings, pg, config = cleanup
    phone = Phone(pg, trial_signup(settings, evening_checkin_enabled=True), config, FIRST)
    assert phone.say("Hi FinBoy")
    (first,) = phone.say("milk 50")
    assert first["text"].endswith(english.FIRST_SAVED)
    titles = [title for _, title in first["buttons"]]
    assert titles == [english.UNDO, english.AMOUNT, english.ADD_MORE]
    assert kinds(pg, last_receipt(pg, phone).id) == ["interactive"]
    # "Add one more" says how, and the card it sits on still takes its other buttons.
    (how,) = phone.tap([first], "more")
    assert how["text"] == english.ADD_MORE_REPLY
    second, ask = phone.say("bread 30")
    assert [title for _, title in second["buttons"]][-1] == english.CATEGORY_BUTTON
    assert ask["text"] == english.EVENING_ASK
    # The third entry brings the trial, in the offer slot; the check-in was offered already.
    third, invite = phone.say("eggs 60")
    assert third["buttons"] and invite["url_button"][0] == english.START_TRIAL_BUTTON
    assert kinds(pg, last_receipt(pg, phone).id) == ["interactive", "offer"]
    (fourth,) = phone.say("tea 10")  # each offer comes once
    assert fourth["buttons"] and "url_button" not in fourth
    (undone,) = phone.tap([first], "undo")
    assert undone["buttons"][0][1] == english.PUT_BACK


def test_a_list_in_one_message_is_one_free_entry(cleanup, monkeypatch):  # noqa: F811
    settings, pg, config = cleanup
    phone = Phone(pg, trial_signup(settings, whatsapp_trial_free_entries=2), config, FIRST)
    assert phone.say("Hi FinBoy")
    # The model splits a typed list; with no model here, the test hands over its reading.
    real = pilot.statement.read_statements
    listed = [
        Statement("spent", 5000, None, "unknown", today_ist(), "groceries"),  # type: ignore[arg-type]
        Statement("spent", 3000, None, "unknown", today_ist(), "groceries"),  # type: ignore[arg-type]
    ]
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: listed)
    (both,) = phone.say("milk 50, bread 30")
    titles = [title for _, title in both["buttons"]]
    assert titles == [english.UNDO_ALL, english.FIX_ONE, english.ADD_MORE]
    monkeypatch.setattr(pilot.statement, "read_statements", real)
    with pg() as session:
        made = select(func.count()).select_from(Transaction)
        assert session.scalar(made.where(Transaction.user_id == phone.household())) == 2
    second, invite = phone.say("eggs 60")
    assert second["buttons"], "the two-item list was one entry, so this one is still free"
    assert invite["url_button"][0] == english.START_TRIAL_BUTTON, (
        "the last free one brings the card"
    )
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


def test_the_first_evening_reaches_a_new_household_once(cleanup):  # noqa: F811
    """docs/day-two-round/contract.md, with the real job, tables and constraints."""
    settings, pg, config = cleanup
    on = trial_signup(settings, evening_checkin_enabled=True, evening_first_enabled=True)
    phone = Phone(pg, on, config, FIRST)
    assert phone.say("Hi FinBoy")
    assert len(phone.say("milk 50")) == 1
    # The second entry would bring the offer's card; the first evening brings it instead.
    assert len(phone.say("bread 30")) == 1
    tonight = datetime.combine(today_ist(), clock(20), IST)
    with pg() as session:
        user = session.get(User, phone.household())
        user.consented_at = tonight - timedelta(hours=5)
        binding = session.scalars(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == user.id)
        ).one()
        binding.last_inbound_at = tonight - timedelta(hours=2)
        session.commit()

    def run(when: datetime) -> list[dict]:
        before = len(Meta.log)
        evening.send_evenings(pg, on, config, Meta(config), when)
        return [item for item in Meta.log[before:] if item["to"] == FIRST]

    (message,) = run(tonight)
    assert message["text"] == english.first_evening(8000, 2)
    titles = [title for _, title in message["buttons"]]
    assert titles == [english.EVENING_ADD, english.EVENING_DAILY, english.EVENING_NO]
    assert run(tonight + timedelta(minutes=30)) == []
    with pg() as session:
        rows = session.scalars(
            select(WhatsAppEveningSend)
            .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppEveningSend.binding_id)
            .where(WhatsAppBinding.user_id == phone.household())
        ).all()
        assert [(row.kind, row.via, row.state) for row in rows] == [("first", "message", "sent")]
    # "Yes" to "Anything else today?" says how to add it; the card still takes "Ask me daily".
    (more,) = phone.say("yes")
    assert more["text"] == english.EVENING_ADD_REPLY
    (daily,) = phone.tap([message], "evening")
    assert daily["text"] == english.EVENING_ON
