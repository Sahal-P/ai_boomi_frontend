""" "list" on WhatsApp shows the household's own entries by date (SCRUM-33)."""

from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import Mock

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.whatsapp import (
    asking,
    clearing,
    english,
    export,
    hindi,
    listing,
    malayalam,
    pilot,
)
from finboy.services.whatsapp.statement import Statement

from .conftest import make_household

T = date(2026, 12, 24)
LANGUAGES = [english, hindi, malayalam]


@pytest.fixture
def no_model(monkeypatch):
    for owner, name in ((pilot.statement, "read_statements"), (pilot, "_advise")):
        monkeypatch.setattr(owner, name, Mock(side_effect=AssertionError(name)))


def entry(household, amount: int = 2000, *, ago: int = 0, hour: int = 6, **changes) -> Transaction:
    """A confirmed entry `ago` days back; 06:00 UTC is before noon in India the same day."""
    row = household.session.get(Transaction, household.record(amount=amount))
    row.occurred_at = datetime.combine(today_ist() - timedelta(days=ago), time(hour), UTC)
    row.status, row.review_reason, row.merchant = "confirmed", None, "Unknown"
    for field, value in changes.items():
        setattr(row, field, value)
    household.session.commit()
    return row


@pytest.mark.parametrize("words", LANGUAGES)
def test_entries_are_grouped_by_date_with_each_days_total(household, no_model, words) -> None:
    household.binding.language = {english: "en", hindi: "hi", malayalam: "ml"}[words]
    entry(household, 2000, category="food_dining")
    entry(household, 3000, hour=7, category="transport")
    entry(household, 50000, ago=1, direction="in", kind="income_other", merchant="Ravi")
    entry(household, 12000, ago=1, hour=8)
    entry(household, 99900, ago=1, status="rejected", merchant="Rejected shop")
    assert household.say("list all") is None
    today, yesterday = household.texts()[-1].split("\n\n")
    assert today.splitlines() == [
        f"📒 *{words.day_label(today_ist(), today_ist())}* · {words.flow(5000, 0)}",
        f"• ₹20 · {words.CATEGORY['food_dining']}",
        f"• ₹30 · {words.CATEGORY['transport']}",
    ]
    heading, received, spent = yesterday.splitlines()
    assert heading.endswith(f"* · {words.flow(12000, 50000)}")
    assert received.startswith("• ₹500 ") and received.endswith("· Ravi")
    assert spent.startswith("• ₹120 · ")


def test_only_the_days_asked_for_and_only_this_household(household, no_model) -> None:
    household.binding.language = "en"
    entry(household, 2000)
    entry(household, 3000, ago=1)
    other = entry(household, 70000, ago=1, merchant="Someone else's shop")
    other.user_id = make_household(household.session, name="Pilot household 2")
    household.session.commit()
    assert household.say("list yesterday") is None
    text = household.texts()[-1]
    assert text.startswith("📒 *Yesterday* · ₹30 spent") and "₹20" not in text
    assert "Someone else" not in text


def test_twenty_at_most_newest_first_and_excel_has_the_rest(household, no_model) -> None:
    household.binding.language = "en"
    for number in range(15):
        entry(household, 100 * (number + 1), hour=number)
    for number in range(8):
        entry(household, 10000, ago=1, hour=number)
    assert household.say("list last 2 days") is None
    text = household.texts()[-1]
    assert text.count("• ") == 20
    # Yesterday is cut to five lines, but its total counts all eight.
    assert "*Yesterday* · ₹800 spent" in text and text.count("• ₹100 ·") == 5
    assert text.endswith("…and 3 more. Send *excel last 2 days* for all of them.")
    assert export.command("excel last 2 days", today_ist()) is not None


def test_an_entry_waiting_for_a_check_is_marked_and_not_counted(household, no_model) -> None:
    household.binding.language = "en"
    entry(household, 2000)
    entry(household, 600000, hour=9, status="needs_review")
    assert household.say("list today") is None
    text = household.texts()[-1]
    assert text.startswith("📒 *Today* · ₹20 spent") and "• ₹6,000 · Groceries ⚠️" in text
    assert text.endswith(english.LIST_WAITING)


def test_days_without_entries_say_so(household, no_model) -> None:
    assert household.say("list today") is None
    assert household.texts()[-1] == hindi.TODAY_EMPTY
    assert household.say("list yesterday") is None
    assert household.texts()[-1] == hindi.LIST_EMPTY


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("list today", T, T),
        ("today's entries", T, T),
        ("list yesterday", date(2026, 12, 23), date(2026, 12, 23)),
        ("Show my entries this week", date(2026, 12, 21), T),
        ("आज की लिस्ट दिखाओ", T, T),
        ("कल की लिस्ट", date(2026, 12, 23), date(2026, 12, 23)),
        ("ഇന്നത്തെ ലിസ്റ്റ് കാണിക്കൂ", T, T),
        ("ഇന്നലത്തെ ലിസ്റ്റ്", date(2026, 12, 23), date(2026, 12, 23)),
        ("innathe list", T, T),
    ],
)
def test_the_day_asked_for_is_read_in_three_languages(text, start, end) -> None:
    asked = listing.command(text, T)
    assert asked is not None and asked.period != "all"
    assert (asked.period.start_date, asked.period.end_date) == (start, end)


@pytest.mark.parametrize("text", ["list", "date wise list", "लिस्ट", "തീയതി അനുസരിച്ചുള്ള ലിസ്റ്റ്"])
def test_a_list_without_a_day_is_this_months(text) -> None:
    assert listing.command(text, T) == asking.Asked(asking.PeriodSpec())


@pytest.mark.parametrize(
    "text",
    ["list price 20", "list 500", "shopping list 200", "delete my entries", "how many entries"]
    + ["today", "ഇന്ന്", "आज का खर्च", "tea 20"],
)
def test_other_messages_never_get_a_list(text) -> None:
    assert listing.command(text, T) is None


@pytest.mark.parametrize(
    "text",
    ["clear today", "Clear today's bills", "delete today’s entries", "remove entries from today"]
    + ["आज की एंट्री हटाओ", "आज का सब साफ़ करो", "aaj ka hisab hatao"]
    + ["ഇന്നത്തെ എൻട്രികൾ മാറ്റൂ", "ഇന്നത്തെ ബില്ലുകൾ കളയൂ", "innathe entries delete cheyyu"],
)
def test_clear_today_is_read_in_three_languages(text) -> None:
    assert clearing.command(text)


@pytest.mark.parametrize(
    "text",
    ["clear yesterday", "delete everything", "clear all", "today", "clear chat history", "undo"]
    + ["delete my account", "cleared today's bill 500", "ഇന്നത്തെ ചെലവ്", "आज का खर्च"],
)
def test_other_messages_never_clear_a_day(text) -> None:
    assert not clearing.command(text)


@pytest.mark.parametrize("words", LANGUAGES)
def test_the_words_say_how_to_ask_again(words) -> None:
    again = words.CLEAR_CHANGED.split("*")[1]
    assert clearing.command(again), again
    for title in (words.CLEAR_YES, words.CLEAR_NO, words.PUT_ALL_BACK):
        assert len(title.encode("utf-16-le")) // 2 <= 20


def test_a_waiting_amount_still_waits_after_a_list(household, monkeypatch) -> None:
    waiting = Statement("spent", None, "Ravi")
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: [waiting])
    household.say("paid Ravi")
    held = pilot.missing_amount._held
    assert len(held) == 1
    assert household.say("list") is None
    assert len(held) == 1
