""" "excel" on WhatsApp sends the household's own entries as a file (SCRUM-81)."""

import re
from datetime import UTC, date, datetime, time, timedelta
from io import BytesIO
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.money.engine import period_dates
from finboy.services.whatsapp import english, export, hindi, malayalam, pilot, premium
from finboy.services.whatsapp.meta import MetaUnavailable
from finboy.services.whatsapp.statement import Statement

from .conftest import make_household

T = date(2026, 12, 23)


@pytest.fixture
def no_model(monkeypatch):
    for owner, name in ((pilot.statement, "read_statements"), (pilot, "_advise")):
        monkeypatch.setattr(owner, name, Mock(side_effect=AssertionError(name)))


def entry(household, **changes) -> Transaction:
    row = household.session.get(Transaction, household.record())
    for field, value in {"status": "confirmed", "review_reason": None, **changes}.items():
        setattr(row, field, value)
    household.session.commit()
    return row


def uploaded(household) -> tuple[str, str]:
    data, filename, media_type = household.client.upload_document.call_args.args
    assert media_type == export.export.MEDIA_TYPES["xlsx"]
    with ZipFile(BytesIO(data)) as book:
        return filename, book.read("xl/sharedStrings.xml").decode()


@pytest.mark.parametrize(
    ("language", "words", "text"),
    [
        ("en", english, "Share excel sheet"),
        ("hi", hindi, "एक्सेल भेजो"),
        ("ml", malayalam, "എക്സൽ അയക്കൂ"),
    ],
)
def test_the_file_comes_in_the_chat_with_its_own_words(
    household, no_model, language, words, text
) -> None:
    household.binding.language = language
    entry(household)
    entry(household, merchant="Synthetic salary", direction="in")
    entry(household, merchant="Rejected shop", status="rejected")
    household.client.upload_document.return_value = "777"
    assert household.say(text) is None
    (sent,) = household.sent
    today = today_ist()
    assert sent["document"] == ("777", f"finboy-{today:%Y-%m}.xlsx")
    first, last = period_dates(export.PeriodSpec(), today)
    assert sent["text"] == words.export_ready(words.export_period(first, last), 2)
    filename, names = uploaded(household)
    assert filename == f"finboy-{today:%Y-%m}.xlsx"
    assert "दूधवाला" in names and "Synthetic salary" in names and "Rejected shop" not in names


def test_another_household_is_never_in_the_file(household, no_model) -> None:
    entry(household)
    other = entry(household, merchant="Someone else's shop")
    other.user_id = make_household(household.session, name="Pilot household 2")
    household.session.commit()
    assert household.say("excel") is None
    _, names = uploaded(household)
    assert "दूधवाला" in names and "Someone else" not in names


def test_a_month_without_entries_says_so_and_sends_no_file(household, no_model) -> None:
    household.binding.language = "en"
    entry(household)
    assert household.say("excel november 2025") is None
    assert household.texts() == ["No entries for November 2025 yet. Send one, like: *tea 20*"]
    household.client.upload_document.assert_not_called()


def test_early_in_a_month_the_last_one_is_sent(household, no_model, monkeypatch) -> None:
    household.binding.language = "en"
    second = date(2027, 1, 2)
    monkeypatch.setattr(export, "today_ist", lambda: second)
    monkeypatch.setattr(export.export, "today_ist", lambda: second)
    entry(household, occurred_at=datetime.combine(T, time(12), UTC))
    assert household.say("excel") is None
    assert household.sent[-1]["document"][1] == "finboy-2026-12.xlsx"
    assert household.texts() == ["📄 Your entries for December 2026: 1 record."]


def test_all_runs_from_the_first_entry(household, no_model, monkeypatch) -> None:
    household.binding.language = "en"
    monkeypatch.setattr(export, "today_ist", lambda: T)
    entry(household, occurred_at=datetime(2024, 3, 5, 12, tzinfo=UTC))
    entry(household, occurred_at=datetime.combine(T, time(12), UTC))
    assert household.say("export all my entries") is None
    assert household.sent[-1]["document"][1] == "finboy-all.xlsx"
    assert household.texts() == ["📄 Your entries for 5 March 2024 – 23 December 2026: 2 records."]


def test_an_amount_still_waits_after_the_file(household, monkeypatch) -> None:
    entry(household)
    monkeypatch.setattr(pilot.statement, "read_statements", Mock(return_value=[Statement("spent")]))
    save = Mock(return_value=None)
    monkeypatch.setattr(pilot, "_save", save)
    assert household.say("दुकान को दिए") == "amount_unclear"
    assert household.say("excel") is None
    assert household.say("20") is None
    (payment,) = save.call_args.args[1]
    assert payment.amount_minor == 2000


def test_a_household_waiting_for_its_trial_still_gets_its_records(
    household, no_model, monkeypatch
) -> None:
    entry(household)
    monkeypatch.setattr(premium, "entries_used_up", Mock(side_effect=AssertionError("gate")))
    assert household.say("excel") is None
    assert household.sent[-1]["document"][1].endswith(".xlsx")


def test_a_failed_upload_asks_to_try_again(household, no_model) -> None:
    entry(household)
    household.client.upload_document.side_effect = MetaUnavailable
    assert household.say("excel") == "export_unavailable"
    assert household.texts() == [hindi.UNAVAILABLE]


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("excel", "2026-12-01", "2026-12-31"),
        ("can you send me the excel file?", "2026-12-01", "2026-12-31"),
        ("csv please", "2026-12-01", "2026-12-31"),
        ("send november excel", "2026-11-01", "2026-11-30"),
        ("excel last month", "2026-11-01", "2026-11-30"),
        ("excel 2026", "2026-01-01", "2026-12-23"),
        ("excel last 3 months", "2026-10-01", "2026-12-23"),
        ("पिछले महीने का एक्सेल", "2026-11-01", "2026-11-30"),
        ("नवंबर की एक्सेल शीट", "2026-11-01", "2026-11-30"),
        ("excel bhejo", "2026-12-01", "2026-12-31"),
        ("എക്സല്‍ ഷീറ്റ് വേണം", "2026-12-01", "2026-12-31"),  # a legacy chillu
        ("കഴിഞ്ഞ മാസത്തെ എക്സൽ", "2026-11-01", "2026-11-30"),
        ("നവംബറിലെ എക്സൽ", "2026-11-01", "2026-11-30"),
    ],
)
def test_the_ways_people_ask(text, start, end) -> None:
    wanted = export.command(text, T)
    assert tuple(map(str, period_dates(wanted, T))) == (start, end)


@pytest.mark.parametrize(
    "text",
    [
        "bought Excel 300",
        "excel 500",
        "excel course 500",
        "excel 3",
        "export duty 200",
        "excel and tea 20",
        "excel next month",
        "sheet 100",
        "statement",
        "last month",
        "full",
    ],
)
def test_entries_and_other_questions_keep_their_route(text) -> None:
    assert export.command(text, T) is None


def test_every_malayalam_month_reads_naturally() -> None:
    for month in range(1, 13):
        first = date(2026, month, 1)
        last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        ready = malayalam.export_ready(malayalam.export_period(first, last), 2)
        assert re.fullmatch(r"📄 2026 \S+ലെ നിങ്ങളുടെ എൻട്രികൾ: 2 എണ്ണം\.", ready), ready
