"""The amount question names the item (SCRUM-55), and answers that never came are counted
(SCRUM-56)."""

import json
import logging
from unittest.mock import Mock
from uuid import uuid4

import pytest
from finboy.core.logging import JsonFormatter
from finboy.db.models.ledger import Transaction
from finboy.services.whatsapp import english, hindi, malayalam, missing_amount, pilot
from finboy.services.whatsapp.statement import Statement


def reads(monkeypatch, *readings: Statement) -> Mock:
    reader = Mock(return_value=list(readings))
    monkeypatch.setattr(pilot.statement, "read_statements", reader)
    return reader


def abandoned(caplog) -> list[str]:
    events = [record for record in caplog.records if record.msg == "diary.amount_abandoned"]
    return [json.loads(JsonFormatter().format(event))["stage"] for event in events]


@pytest.mark.parametrize(
    ("lang", "words", "text", "item"),
    [
        ("en", english, "paid for tea", "tea"),
        ("hi", hindi, "चाय के लिए दिए", "चाय"),
        ("ml", malayalam, "ചായ വാങ്ങി", "ചായ"),
        ("ml", malayalam, "ചായയ്ക്ക് കൊടുത്തു", None),  # no word of its own: the category's name
    ],
)
def test_the_question_names_the_item_and_a_number_finishes_the_entry(
    household, monkeypatch, lang, words, text, item
) -> None:
    household.binding.language = lang
    household.session.commit()
    reader = reads(monkeypatch, Statement("spent", category="food_dining"))
    save = Mock(return_value=None)
    monkeypatch.setattr(pilot, "_save", save)
    assert household.say(text) == "amount_unclear"
    subject = item or words.CATEGORY["food_dining"]
    assert household.texts() == [words.NAMED_AMOUNT.format(item=subject)]
    assert household.sent[-1]["spoken"] == words.NAMED_AMOUNT_SPEECH.format(item=subject)
    assert household.say("20") is None
    reader.assert_called_once()
    (payment,) = save.call_args.args[1]
    assert payment.amount_minor == 2000 and payment.counterparty is None


def test_a_due_and_a_payee_are_named_by_their_own_words(household, monkeypatch) -> None:
    reads(monkeypatch, Statement("due", category="loan_emi", label="स्कूल की फीस"))
    assert household.say("स्कूल की फीस देनी है") == "amount_unclear"
    reads(monkeypatch, Statement("spent", counterparty="रमेश"))
    assert household.say("रमेश को दिए") == "amount_unclear"
    assert household.texts() == [
        hindi.NAMED_AMOUNT.format(item="स्कूल की फीस"),
        hindi.NAMED_AMOUNT.format(item="रमेश"),
    ]


@pytest.mark.parametrize("payee", ["synthetic@okbank", "Shop 24"])
def test_an_id_or_a_number_is_never_repeated(household, monkeypatch, payee) -> None:
    reads(monkeypatch, Statement("spent", counterparty=payee))
    assert household.say("दुकान को पैसे दिए") == "amount_unclear"
    assert household.texts() == [hindi.AMOUNT_MISSING]


def test_an_unclear_correction_names_the_payee(household, monkeypatch) -> None:
    record = household.record()
    household.card(record)
    household.tap("yes")
    household.tap("amount")
    reads(monkeypatch, Statement("unclear"))
    assert household.say("पता नहीं") == "amount_unclear"
    named = hindi.NAMED_AMOUNT.format(item="दूधवाला")
    assert household.texts()[-1] == f"{hindi.AMOUNT_UNCLEAR_PREFIX} {named}"
    assert household.session.get(Transaction, record).amount_minor == 50000


def test_another_message_counts_as_an_amount_that_never_came(
    household, monkeypatch, caplog
) -> None:
    reads(monkeypatch, Statement("spent", category="food_dining"))
    monkeypatch.setattr(pilot, "_save", Mock(return_value=None))
    with caplog.at_level(logging.INFO, logger=missing_amount.__name__):
        household.say("चाय के लिए दिए")
        household.say("बाद में बताता हूँ")  # not a number: the tea is forgotten
        assert abandoned(caplog) == ["replaced"]
        household.say("20")  # answers the second question
    assert abandoned(caplog) == ["replaced"]


def test_an_entry_that_waited_too_long_counts_once(monkeypatch, caplog) -> None:
    clock = [1000.0]
    monkeypatch.setattr(missing_amount, "monotonic", lambda: clock[0])
    first, second = uuid4(), uuid4()
    with caplog.at_level(logging.INFO, logger=missing_amount.__name__):
        missing_amount.hold(first, Statement("spent"))
        clock[0] += missing_amount.LIFETIME_SECONDS + 1
        assert missing_amount.take(first) is None
        assert missing_amount.take(first) is None
        missing_amount.hold(first, Statement("spent", 2000, needs_item=True))
        clock[0] += missing_amount.LIFETIME_SECONDS + 1
        missing_amount.hold(second, Statement("spent"))  # clears the expired one
    assert abandoned(caplog) == ["expired", "expired"]
    assert missing_amount.take(second) is not None


def test_a_due_waiting_for_its_date_is_not_a_lost_amount(caplog) -> None:
    due = Statement("due", 50000, date_problem="month_only")
    with caplog.at_level(logging.INFO, logger=missing_amount.__name__):
        missing_amount.abandoned(due, "replaced")
    assert abandoned(caplog) == []
