"""Lengths of time are never amounts (docs/period-questions/contract.md)."""

import pytest
from finboy.services.ingestion import durations
from finboy.services.ingestion.hindi_numbers import parse_amount


@pytest.mark.parametrize(
    "text",
    [
        "Outing last 7 day",
        "food last 3 days",
        "friends last 2 weeks",
        "groceries past 30 days",
        "last twenty five days",
        "7days",
        "पिछले 7 दिन का खर्च",
        "पिछले १५ दिनों में",
        "2 हफ़्ते",
        "pichle 7 din ka kharch",
        "കഴിഞ്ഞ 7 ദിവസത്തെ ചെലവ്",
        "കഴിഞ്ഞ ൭ ദിവസം",
        "kazhinja 7 divasam",
        "2 വര്‍ഷം",
    ],
)
def test_a_length_of_time_says_no_amount(text: str) -> None:
    assert durations.spans(text)
    assert parse_amount(durations.strip(text), entry=True) is None


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("milk 30 days 1800", 180000),
        ("rent for 3 months 15000", 1500000),
        ("7-day pass 500", 50000),
        ("EMI 5000 for 60 months", 500000),
        ("1 month rent 8000", 800000),
        ("3 महीने का किराया 9000", 900000),
        ("3 മാസത്തെ വാടക 9000", 900000),
    ],
)
def test_the_amount_beside_a_length_of_time_is_kept(text: str, amount: int) -> None:
    assert parse_amount(durations.strip(text), entry=True) == amount


@pytest.mark.parametrize(
    "text",
    ["maid 200 day", "rent 500 month", "₹500/month", "200 rs per day", "chai 20", "7 holidays 500"],
)
def test_rates_and_amounts_are_not_lengths_of_time(text: str) -> None:
    assert durations.spans(text) == ()
    assert durations.strip(text) == text


def test_blanking_keeps_every_other_character_in_place() -> None:
    text = "milk 30 days 1800"
    assert durations.strip(text) == "milk         1800"
    malayalam = "കഴിഞ്ഞ 7 ദിവസത്തെ ചെലവ്"
    assert len(durations.strip(malayalam)) == len(malayalam)
