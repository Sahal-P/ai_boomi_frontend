"""What asks to stop AutoPay on WhatsApp, and the wording (docs/safety-net-round/contract.md)."""

import re
from datetime import UTC, datetime

import pytest
from finboy.services.whatsapp import autopay, english, hindi, malayalam, prompts
from finboy.services.whatsapp.events import InboundQuestion, asks_to_stop_autopay

LANGUAGES = [english, hindi, malayalam]


def command(text: str) -> str | None:
    return InboundQuestion("wamid.x", "919000000001", datetime.now(UTC), "text", text).command


@pytest.mark.parametrize(
    "text",
    [
        "stop autopay",
        "Stop AutoPay.",
        "*stop autopay*",
        "cancel premium",
        "please cancel my subscription",
        "how to cancel autopay?",
        "how can i cancel my subscription",
        "unsubscribe",
        "turn off auto pay",
        "cancel free trial",
        "autopay cancel",
        "autopay बंद करो",
        "ऑटो पे बंद कर दीजिए",
        "प्रीमियम कैंसल करना है",
        "सदस्यता रद्द करें",
        "autopay band karo",
        "subscription ko cancel kar do",
        "autopay നിർത്തൂ",
        "ഓട്ടോ പേ നിര്‍ത്തൂ",  # a legacy chillu with its joiner
        "സബ്‌സ്ക്രിപ്ഷൻ റദ്ദാക്കൂ",
        "എനിക്ക് പ്രീമിയം ക്യാൻസൽ ചെയ്യണം",
        "premium venda",
        "enikku autopay nirthanam",
        "subscription cancel cheyyanam",
    ],
)
def test_these_ask_to_stop_autopay(text: str) -> None:
    assert command(text) == "stop_autopay"


@pytest.mark.parametrize(
    ("text", "means"),
    [
        ("stop", "stop"),
        ("बंद", "stop"),
        ("നിർത്തൂ", "stop"),
        ("start", "start"),
        ("premium", None),
        ("autopay", None),
        ("cancel", None),
        ("subscription 199", None),
        ("cancel order 500", None),
        ("cancel netflix subscription", None),
        ("premium petrol 500", None),
        ("plan a budget", None),
        ("is autopay on", None),
        ("trial room dress 500", None),
        ("വേണ്ട", None),
        ("", None),
    ],
)
def test_everything_else_keeps_its_meaning(text: str, means: str | None) -> None:
    assert command(text) == means


@pytest.mark.parametrize("words", LANGUAGES)
def test_the_wording_fits_whatsapp_and_its_own_hints_work(words) -> None:
    for title in (words.AUTOPAY_STOP_YES, words.AUTOPAY_STOP_NO):
        assert 1 <= len(title) <= 20
    for text in (words.AUTOPAY_STOP_TRIAL, words.AUTOPAY_STOP_PAID):
        assert "{date}" in text and len(text) < 1000
    for text in (words.AUTOPAY_NOT_STOPPED, words.AUTOPAY_AFTER_STOP):
        (hint,) = re.findall(r"\*(.+?)\*", text)
        assert asks_to_stop_autopay(hint)


def test_the_card_is_a_known_kind_with_a_typed_answer() -> None:
    assert {"stopautopay", "keepautopay"} <= prompts.CHOICES
    assert prompts.ASKS["stop_autopay"][:2] == ("stopautopay", "keepautopay")
    assert autopay.ask and "stop_autopay" in prompts.LIFETIME
