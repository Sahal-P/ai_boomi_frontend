"""What someone new says before an entry, a language asked for in words, and the ad a message
came from (docs/first-day-round/contract.md). Synthetic messages and IDs only."""

import json

import pytest
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.events import AdClick, ad_click, asked_language, parse_events
from finboy.services.whatsapp.openers import kind

from .conftest import payload


@pytest.mark.parametrize(
    "text",
    [
        # what households from the 12–13 December ad wrote before any entry
        "Ok",
        "Okke",
        "M ok",
        "ready",
        "Finboy",
        "ChatGPT.",
        "Ith engane Ann ithine patti onnu vivarikavo",
        # and their kin
        "okay!!",
        "👍",
        "🙏🙏",
        "hi",
        "Hello FinBoy",
        "നമസ്കാരം",
        "नमस्ते",
        "thank you",
        "നന്ദി",
        "ശരി",
        "ठीक है",
        "help",
        "How does this work?",
        "how to use this",
        "how do I add an expense",
        "what is this",
        "What's FinBoy?",
        "what can you do",
        "ithu engane use cheyyum",
        "ഇത് എങ്ങനെ ഉപയോഗിക്കാം?",
        "ഇതെങ്ങനെയാ",
        "ye kya hai",
        "kaise use kare",
        "यह कैसे काम करता है?",
    ],
)
def test_openers(text: str) -> None:
    assert kind(text) is not None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # SCRUM-29's list
        *(
            (text, "ok")
            for text in ("ok", "K", "okay", "Thanks", "thank you!", "👍", "👍🏽", "yes")
        ),
        *((text, "ok") for text in ("ശരി", "ഓക്കെ", "നന്ദി", "അതെ", "ठीक है", "धन्यवाद")),
        *((text, "hello") for text in ("hi", "Hello FinBoy", "നമസ്കാരം", "नमस्ते", "ChatGPT")),
        *((text, "help") for text in ("help", "how does this work?", "ഇത് എങ്ങനെ ഉപയോഗിക്കാം?")),
    ],
)
def test_what_a_short_message_is(text: str, expected: str) -> None:
    assert kind(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "chai 20",
        "ok 20",
        "ചായ 20",
        "petrol",
        "how can I save 5000 a month?",
        "how to save money",
        "what did I spend today?",
        "this month",
        "today",
        "ഇന്ന്",
        "मेरे Other भुगतान ठीक करो",
        "can you explain how to save for a bike and also how much I spent on food this month",
        "",
        "   ",
    ],
)
def test_not_openers(text: str) -> None:
    assert kind(text) is None


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Malayalathil praa", "ml"),
        ("malayalathil para", "ml"),
        ("Malayalathil paranju tharu", "ml"),
        ("malayalam mathi", "ml"),
        ("in malayalam please", "ml"),
        ("മലയാളത്തിൽ പറയൂ", "ml"),
        ("english please", "en"),
        ("In English.", "en"),
        ("reply in english", "en"),
        ("hindi mein", "hi"),
        ("हिंदी में बोलो", "hi"),
        ("in hindi", "hi"),
    ],
)
def test_a_language_asked_for_in_words_chooses_it(text: str, language: str) -> None:
    assert asked_language(text) == language


@pytest.mark.parametrize(
    "text", ["malayalam movie 200", "english tuition 500", "hindi class", "I like malayalam"]
)
def test_a_sentence_that_names_a_language_chooses_nothing(text: str) -> None:
    assert asked_language(text) is None


def referral(**fields: object) -> dict:
    return {
        "source_url": "https://www.instagram.com/p/synthetic/",
        "source_id": "120253152540100520",
        "source_type": "ad",
        "headline": "Track spending on WhatsApp",
        "body": "Synthetic ad text",
        "media_type": "video",
        "ctwa_clid": "SYNTHETIC-CLICK-ID",
        **fields,
    }


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({}, AdClick("120253152540100520", "ad", "instagram")),
        (
            {"source_url": "https://fb.me/synthetic", "source_type": "post"},
            AdClick("120253152540100520", "post", "facebook"),
        ),
        ({"source_url": None}, AdClick("120253152540100520", "ad", "other")),
        ({"source_url": "http://[::1"}, AdClick("120253152540100520", "ad", "other")),
        ({"source_id": "not-an-ad-id"}, None),
        ({"source_id": 120253152540100520}, None),
        ({"source_type": "status"}, None),
    ],
)
def test_only_the_ads_id_kind_and_app_are_read(fields: dict, expected: AdClick | None) -> None:
    assert ad_click(referral(**fields)) == expected


@pytest.mark.parametrize("kind", ["text", "audio", "image"])
def test_a_message_from_a_click_to_whatsapp_ad_names_the_ad(
    config: ChannelConfig, kind: str
) -> None:
    body = payload(kind=kind, text="chai 20")
    body["entry"][0]["changes"][0]["value"]["messages"][0]["referral"] = referral()
    (question,), _ = parse_events(json.dumps(body).encode(), config)
    assert question.ad == AdClick("120253152540100520", "ad", "instagram")
    assert "SYNTHETIC-CLICK-ID" not in repr(question)


def test_an_unreadable_referral_never_costs_the_message(config: ChannelConfig) -> None:
    body = payload(text="chai 20")
    body["entry"][0]["changes"][0]["value"]["messages"][0]["referral"] = "not an object"
    (question,), _ = parse_events(json.dumps(body).encode(), config)
    assert question.text == "chai 20" and question.ad is None
