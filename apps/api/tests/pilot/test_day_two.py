"""A new household's first replies (docs/day-two-round/contract.md): the first saved entry asks
for one more, its Amount question has a way out, and Start My Free Trial waits for the third.
SQLite unit doubles; the whole first day runs on PostgreSQL in
tests/accounts/test_first_day_postgres.py and test_premium_whatsapp_postgres.py."""

import re
from datetime import date
from types import SimpleNamespace

import pytest
from finboy.db.models.ledger import Transaction
from finboy.services.ingestion.hindi_numbers import only_amount
from finboy.services.whatsapp import english, hindi, malayalam, premium, replies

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
        premium, "awaiting_trial", lambda _c: SimpleNamespace(can_pay=lambda _now: True)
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
