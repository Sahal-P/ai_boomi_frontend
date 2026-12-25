"""The two chats on /home-fund and /ml/home-fund say only what FinBoy sends.

apps/web/src/lib/fund-chat.json holds both, in both languages. This rebuilds them from the bot's
own wording and checks that FinBoy reads what the two people type. When the wording changes, run
`python apps/api/tests/whatsapp/test_fund_page_chat.py` to write the file again.
"""

import json
from datetime import date
from pathlib import Path

from finboy.services.funds import said
from finboy.services.whatsapp import english, fund_english, fund_malayalam, malayalam

COPY = Path(__file__).resolve().parents[3] / "web/src/lib/fund-chat.json"
TODAY = date(2027, 1, 3)
WORDS = {"en": (english, fund_english), "ml": (malayalam, fund_malayalam)}
TYPED = {
    "en": {"sent": "sent 50000 home", "bought": "fish 500", "private": "shoes 900 personal"},
    "ml": {"sent": "വീട്ടിലേക്ക് 50000 അയച്ചു", "bought": "മീൻ 500", "private": "ചെരിപ്പ് 900 സ്വകാര്യം"},
}
# ₹14,200 was left before the ₹50,000; ₹500 of it is spent, and the shoes aren't.
LEFT_AFTER_SENT, LEFT = 6_420_000, 6_370_000


def you(text: str) -> dict:
    return {"from": "you", "text": text, "buttons": []}


def finboy(text: str, *buttons: str) -> dict:
    return {"from": "finboy", "text": text, "buttons": list(buttons)}


def saved(words, amount: int, payee: str, category: str) -> str:
    return words.saved(
        amount_minor=amount,
        out=True,
        counterparty=payee,
        day=TODAY,
        category=category,
        today=TODAY,
        budget=None,
    )[0]


def chats() -> dict:
    result = {}
    for language, (words, fw) in WORDS.items():
        typed = TYPED[language]
        fish, shoes = (typed[key].split()[0] for key in ("bought", "private"))
        spent = f"{saved(words, 50_000, fish, 'groceries')}\n{fw.left_line(LEFT, 0, True)[0]}"
        kept = f"{saved(words, 90_000, shoes, 'shopping')}\n{fw.PRIVATE_LINE}"
        result[language] = {
            "payer": [
                you(typed["sent"]),
                finboy(
                    fw.added(5_000_000, LEFT_AFTER_SENT, None, TODAY)[0], words.UNDO, words.AMOUNT
                ),
                finboy(fw.week_message(5_000_000, 50_000, LEFT, "groceries")),
            ],
            "home": [
                you(typed["bought"]),
                finboy(spent, words.UNDO, words.AMOUNT, fw.PRIVATE),
                you(typed["private"]),
                finboy(kept, words.UNDO, words.AMOUNT, fw.USE_FUND),
            ],
        }
    return result


def test_the_page_says_what_finboy_sends(monkeypatch) -> None:
    monkeypatch.setattr(fund_english, "today_ist", lambda: TODAY)
    monkeypatch.setattr(fund_malayalam, "today_ist", lambda: TODAY)
    assert json.loads(COPY.read_text(encoding="utf-8")) == chats(), (
        "FinBoy's Home Fund wording changed: write fund-chat.json again"
    )


def test_finboy_reads_what_the_page_shows_people_typing() -> None:
    for typed in TYPED.values():
        found = said.sent(typed["sent"], TODAY, role="payer")
        assert found is not None and found.amount_minor == 5_000_000
        assert said.private(typed["private"]) and said.private(typed["bought"]) is None


def test_the_pages_greeting_opens_the_home_fund() -> None:
    for greeting in ("Hi FinBoy, Home Fund", "നമസ്കാരം FinBoy, ഹോം ഫണ്ട്", "नमस्ते FinBoy, होम फंड"):
        asked = said.asked(greeting)
        assert asked is not None and asked.what == "open"
    assert said.asked("നമസ്കാരം FinBoy") is None and said.asked("Hi FinBoy") is None


if __name__ == "__main__":
    fund_english.today_ist = fund_malayalam.today_ist = lambda: TODAY
    COPY.write_text(json.dumps(chats(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
