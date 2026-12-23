"""Money in hand is never saved as income or spending (SCRUM-84)."""

import json
import logging
from datetime import date

import pytest
from finboy.core.config import Settings
from finboy.core.logging import JsonFormatter
from finboy.db.models.ledger import Transaction
from finboy.services.triage import service as triage
from finboy.services.whatsapp import english, hindi, holding, malayalam, pilot, statement
from pydantic import SecretStr
from sqlalchemy import func, select

TODAY = date(2026, 12, 23)

HELD = [
    ("I have ₹2000 in my hand.", 200000),
    ("cash in hand 2,000", 200000),
    ("500 with me", 50000),
    ("i have 500 left", 50000),
    ("Now I have only 300 rupees", 30000),
    ("balance 500", 50000),
    ("मेरे पास ₹500 हैं।", 50000),
    ("अभी हाथ में 200 रुपये बचे हैं", 20000),
    ("mere paas 500 hai", 50000),
    ("എന്റെ കയ്യിൽ ₹500 ഉണ്ട്.", 50000),
    ("എന്‍റെ കയ്യില്‍ 500 ഉണ്ട്", 50000),  # legacy chillus and joiners
    ("ഇപ്പോൾ കയ്യിലുള്ളത് 2000", 200000),
    ("കയ്യിൽ അഞ്ഞൂറ് രൂപ ഉണ്ട്", 50000),
    ("കയ്യിൽ 500രൂപ ഉണ്ട്", 50000),
    ("ente kayyil 500 roopa undu", 50000),
]
NOT_HELD = [
    "got 500 in hand",
    "I have paid 500",
    "I have to pay 500",
    "I have 500 rent due on 5th",
    "gave 500 in hand to Ramesh",
    "salary 20000 got",
    "hand loan 5000 got",
    "wallet 500",
    "left hand glove 200",
    "500",
    "tea 20",
    "balance",
    "500 मिले",
    "मेरे पास से 500 गए",
    "എനിക്ക് 500 കിട്ടി",
    "ഇന്ന് കയ്യിൽ 500 കിട്ടി",
    "കയ്യിൽ നിന്ന് 500 പോയി",
    "രമേശിന്റെ കയ്യിൽ 500 കൊടുത്തു",
    "ബാക്കി 500 കൊടുത്തു",
]


@pytest.mark.parametrize(("text", "amount"), HELD)
def test_money_in_hand_is_read_without_the_model(monkeypatch, settings, text, amount) -> None:
    monkeypatch.setattr(triage, "first", lambda *_: pytest.fail("the model was asked"))
    assert holding.amount(text) == amount
    assert statement.read_statements(text, settings, TODAY) == [
        statement.Statement("holding", amount)
    ]


@pytest.mark.parametrize(
    ("text", "kind", "category"),
    [
        *(
            (text, "received", "other_income")
            for text in (
                "got 500 in hand",
                "received 500 in hand",
                "I got 500 cash in hand today",
                "ഇന്ന് കയ്യിൽ 500 കിട്ടി",
                "हाथ में 500 मिले",
                "kayyil 500 kitti",
            )
        ),
        ("gave 500 in hand", "spent", "other"),
        ("हाथ में 500 दिए", "spent", "other"),
    ],
)
def test_money_that_moved_is_saved_whatever_the_model_makes_of_in_hand(
    monkeypatch, settings, text, kind, category
) -> None:
    """At the 24 December 2026 release check production's reader took "got 500 in hand" for money
    already there, so these are read by rule."""
    live = settings.model_copy(
        update={
            "openai_api_key": SecretStr("synthetic"),
            "openai_assistant_model": "synthetic-model",
        }
    )
    monkeypatch.setattr(triage, "first", lambda *_: pytest.fail("the model was asked"))
    (reading,) = statement.read_statements(text, live, TODAY)
    assert (reading.kind, reading.amount_minor, reading.category) == (kind, 50000, category)
    assert (reading.mode, reading.day) == ("cash", TODAY)


@pytest.mark.parametrize(
    "text",
    ["I have 500 left after I paid rent", "gave 500 in hand to Ramesh", "I have 500 in hand"]
    + ["got 500", "കയ്യിൽ നിന്ന് 500 പോയി", "I have 500 in hand, paid 200"],
)
def test_only_a_message_that_says_nothing_else_is_read_as_money_that_moved(text) -> None:
    assert not holding.moved(text)


@pytest.mark.parametrize("text", NOT_HELD)
def test_any_other_word_leaves_the_message_to_the_reader(text) -> None:
    assert holding.amount(text) is None


def test_fast_rules_leave_a_mention_of_money_in_hand_to_the_model() -> None:
    today = date(2026, 12, 23)
    assert holding.mentioned("500 in hand from uncle")
    assert not holding.mentioned("കയ്യിൽ നിന്ന് 500 പോയി")  # it left the hand: still spending
    unclear = statement.Statement("unclear")
    assert statement.as_entry(unclear, "500 in hand uncle", today) is None
    assert statement.as_entry(unclear, "uncle 500", today).kind == "spent"


@pytest.mark.parametrize(
    ("language", "words", "text"),
    [
        ("en", english, "I have ₹500 in hand"),
        ("hi", hindi, "मेरे पास ₹500 हैं"),
        ("ml", malayalam, "എന്റെ കയ്യിൽ ₹500 ഉണ്ട്"),
    ],
)
def test_the_reply_says_why_and_nothing_is_saved(household, caplog, language, words, text) -> None:
    household.binding.language = language
    household.session.commit()
    before = household.session.scalar(select(func.count()).select_from(Transaction))
    with caplog.at_level(logging.INFO, logger=pilot.__name__):
        assert household.say(text) is None
    assert household.texts() == [words.holding("₹500")]
    assert household.sent[-1]["spoken"] == words.HOLDING_SPEECH
    assert household.session.scalar(select(func.count()).select_from(Transaction)) == before
    (event,) = [record for record in caplog.records if record.msg == "diary.not_saved"]
    logged = json.loads(JsonFormatter().format(event))
    assert logged["stage"] == "holding" and "500" not in json.dumps(logged)


def test_without_a_readable_amount_the_reply_names_none(household, monkeypatch) -> None:
    household.binding.language = "en"
    household.session.commit()
    monkeypatch.setattr(
        pilot.statement, "read_statements", lambda *_: [statement.Statement("holding")]
    )
    assert household.say("some money in my purse") is None
    assert household.texts() == [english.holding(None)]


def test_the_model_may_also_say_holding() -> None:
    reading = statement.StatementReading(
        type="holding",
        amount_phrase="700",
        counterparty=None,
        mode="unknown",
        day_phrase=None,
        category=None,
        due_day=None,
        due_label=None,
    )
    assert statement._ground_all(reading, "found 700 in my purse", TODAY) == [
        statement.Statement("holding", 70000)
    ]


def test_quick_add_on_the_website_does_not_offer_it_as_an_entry(settings: Settings) -> None:
    # entries.preview turns the kinds quick add can't save into "unclear".
    assert statement.read_statement("cash in hand 500", settings, TODAY).kind == "holding"
