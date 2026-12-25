"""A new household's first replies (docs/day-two-round/contract.md): the first saved entry asks
for one more, its Amount question has a way out, and Start My Free Trial waits for the third.
SQLite unit doubles; the whole first day runs on PostgreSQL in
tests/accounts/test_first_day_postgres.py and test_premium_whatsapp_postgres.py."""

import re
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from finboy.db.models.advisor import AdvisorMessage, AdvisorThread
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppPrompt
from finboy.services.ingestion.hindi_numbers import only_amount
from finboy.services.whatsapp import (
    english,
    hindi,
    malayalam,
    pilot,
    premium,
    prompts,
    replies,
)

from .test_money_manager import captured, said, spent

LANGUAGES = [english, hindi, malayalam]


def titles(household) -> list[str]:
    return [title for _, title in household.buttons()]


def test_only_the_first_card_ever_offers_to_add_one_more(household, monkeypatch) -> None:
    said(monkeypatch, spent(2000, "चाय"))
    first, second = captured(household, monkeypatch, [2000, 3000])
    assert household.say("चाय 20") is None
    assert household.texts()[-1].endswith(hindi.FIRST_SAVED)
    assert titles(household) == [hindi.UNDO, hindi.AMOUNT, hindi.ADD_MORE]
    card = household.buttons()
    assert household.tap("more") is None
    assert household.texts()[-1] == hindi.ADD_MORE_REPLY
    # The card stays open: a second tap answers again, and Undo still takes the entry out.
    assert household.tap("more", button=card[2][0]) is None
    assert household.say("ऑटो 30") is None
    assert titles(household) == [hindi.UNDO, hindi.AMOUNT, hindi.CATEGORY_BUTTON]
    assert hindi.FIRST_SAVED not in household.texts()[-1]
    assert household.tap("undo", button=card[0][0]) is None
    assert household.session.get(Transaction, first).status == "rejected"
    assert household.session.get(Transaction, second).status == "confirmed"


def test_a_new_spend_after_the_amount_question_is_its_own_entry(household, monkeypatch) -> None:
    said(monkeypatch, spent(2000, "चाय"))
    first, second = captured(household, monkeypatch, [2000, 3000])
    household.say("चाय 20")
    assert household.tap("amount") is None
    assert household.texts()[-1] == hindi.CHANGE_ASK.format(amount="₹20")
    said(monkeypatch, spent(3000, "ऑटो"))
    assert household.say("ऑटो 30") is None
    assert household.session.get(Transaction, first).amount_minor == 2000
    assert household.session.get(Transaction, second).status == "confirmed"


@pytest.mark.parametrize("words", LANGUAGES)
def test_every_example_spend_reads_as_a_new_entry(words) -> None:
    """In Hindi "बस 30" means "just 30" as well as a bus: sent after the Amount button it would
    change the first entry. No example FinBoy gives may read as a bare amount."""
    copy = (
        words.WELCOME,
        words.WELCOME_BEFORE_TRIAL,
        words.HOW_TO,
        words.FIRST_SAVED,
        words.ADD_MORE_REPLY,
        words.NEXT_SPEND,
        words.FIRST_EVENING_ASK,
    )
    examples = [example for text in copy for example in re.findall(r"\*([^*]*\d[^*]*)\*", text)]
    assert len(examples) == len(copy)
    for example in examples:
        assert only_amount(example) is None, example
        assert replies.read_reply(example, date(2026, 12, 24), "past").kind == "other", example


@pytest.mark.parametrize("words", LANGUAGES)
def test_the_new_button_fits_whatsapps_twenty_characters(words) -> None:
    assert len(words.ADD_MORE.encode("utf-16-le")) // 2 <= 20


@pytest.mark.parametrize(
    ("made", "after", "free", "entered", "sent"),
    [
        (1, 3, 5, True, False),
        (3, 3, 5, True, True),
        (3, 3, 5, False, False),  # corrected or put back, not a new entry
        (4, 3, 5, True, False),
        (2, 3, 2, True, True),  # the last free entry, when that comes sooner
        (1, 1, 2, True, True),  # the settings that restore the rule before this round
    ],
)
def test_the_trial_card_follows_one_new_entry(monkeypatch, made, after, free, entered, sent):
    calls: list[dict] = []
    monkeypatch.setattr(
        premium,
        "awaiting_trial",
        lambda _c: SimpleNamespace(can_pay=lambda _now: True, pays_home=False),
    )
    monkeypatch.setattr(premium, "can_offer", lambda _c: True)
    monkeypatch.setattr(premium, "entries_made", lambda _c: made)
    monkeypatch.setattr(premium.checkout, "open_enrollment", lambda *_args: None)
    monkeypatch.setattr(premium, "pay_link", lambda _c: "https://example.invalid/pay")
    conversation = SimpleNamespace(
        session=None,
        config=None,
        client=None,
        receipt=None,
        question=None,
        words=english,
        language="en",
        binding=SimpleNamespace(user_id=None, last_language=None),
        settings=SimpleNamespace(whatsapp_trial_card_after=after, whatsapp_trial_free_entries=free),
        saved=True,
        entered=entered,
        reply=lambda *_args, **kwargs: calls.append(kwargs),
    )
    assert premium.invite(conversation) is sent  # type: ignore[arg-type]
    assert [call["offer"] for call in calls] == ([True] if sent else [])


# Short messages from a household with entries (SCRUM-29).
def with_entry(household, monkeypatch):
    """A household that has saved an entry; its messages may no longer reach a model."""
    household.started()
    monkeypatch.setattr(pilot.premium, "entries_made", lambda _conversation: 1)
    monkeypatch.setattr(pilot.statement, "read_statements", MagicMock(side_effect=AssertionError))
    monkeypatch.setattr(pilot, "_advise", MagicMock(side_effect=AssertionError))
    household.settings = household.settings.model_copy(update={"advisor_enabled": True})
    return household


@pytest.mark.parametrize(
    ("text", "reply"),
    [
        ("ok", f"👍 {hindi.NEXT_SPEND}"),
        ("धन्यवाद", f"👍 {hindi.NEXT_SPEND}"),
        ("👍", f"👍 {hindi.NEXT_SPEND}"),
        ("yes", f"👍 {hindi.NEXT_SPEND}"),
        ("नमस्ते", f"👋 {hindi.NEXT_SPEND}"),
        ("यह कैसे काम करता है?", hindi.HOW_TO),
    ],
)
def test_short_messages_are_answered_without_a_model(household, monkeypatch, text, reply) -> None:
    assert with_entry(household, monkeypatch).say(text) is None
    assert household.texts()[-1] == reply


def ask_said(household, text: str, *, ago: timedelta = timedelta(minutes=2)) -> None:
    thread = AdvisorThread(id=uuid4(), user_id=household.user_id, channel="whatsapp")
    household.session.add(thread)
    household.session.flush()
    household.session.add(
        AdvisorMessage(
            id=uuid4(),
            thread_id=thread.id,
            user_id=household.user_id,
            role="assistant",
            text=text,
            created_at=datetime.now(UTC) - ago,
        )
    )
    household.session.commit()


def test_yes_goes_to_ask_when_it_spoke_after_finboys_own_question(household, monkeypatch) -> None:
    with_entry(household, monkeypatch)
    prompts.open_prompt(household.session, household.binding, "evening_opt_in")
    household.session.commit()
    ask_said(household, "Shall I set a food budget of ₹5,000?", ago=timedelta(seconds=-1))
    asked: list[str] = []
    monkeypatch.setattr(
        pilot.statement, "read_statements", lambda *_args: [pilot.statement.Statement("unclear")]
    )
    monkeypatch.setattr(pilot, "_advise", lambda _conversation, text: asked.append(text))
    household.say("yes")
    assert asked == ["yes"] and household.binding.evening_opt_in_at is None


def test_yes_answers_what_ask_just_asked(household, monkeypatch) -> None:
    with_entry(household, monkeypatch)
    household.session.query(WhatsAppPrompt).delete()
    ask_said(household, "You spent ₹900 on food. Shall I set a food budget of ₹5,000?")
    asked: list[str] = []
    monkeypatch.setattr(
        pilot.statement, "read_statements", lambda *_args: [pilot.statement.Statement("unclear")]
    )
    monkeypatch.setattr(pilot, "_advise", lambda _conversation, text: asked.append(text))
    household.say("yes")
    assert asked == ["yes"]


@pytest.mark.parametrize("why", ["it asked nothing", "too long ago", "a card came since"])
def test_ok_after_anything_else_gets_the_short_reply(household, monkeypatch, why) -> None:
    with_entry(household, monkeypatch)
    household.session.query(WhatsAppPrompt).delete()
    question = "Shall I set a food budget of ₹5,000?"
    if why == "it asked nothing":
        ask_said(household, "You spent ₹900 on food this month.")
    elif why == "too long ago":
        ask_said(household, question, ago=timedelta(minutes=31))
    else:
        ask_said(household, question)
        household.started()  # a saved entry's card, after the question
    assert household.say("ok") is None
    assert household.texts()[-1] == f"👍 {hindi.NEXT_SPEND}"
