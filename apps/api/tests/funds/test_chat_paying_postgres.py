"""What each person is told about paying, in the chat (docs/home-fund-round/contract.md). The payer
gets one card, and the person at home is never told a price, a plan, a trial or a payment."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from billing.support import ENCRYPTION_KEY, GATEWAY
from finboy.db.models.billing import RazorpayEnrollment
from finboy.db.models.core import User
from finboy.services.billing import checkout, razorpay, renewals, views
from finboy.services.funds import members
from finboy.services.whatsapp import english, fund_english, fund_hindi, fund_malayalam
from sqlalchemy import select, update

from .test_chat_postgres import ABROAD, HOME, chat, hear, photo, together  # noqa: F401
from .test_paying_postgres import MONTHLY, YEARLY, Bank

pytestmark = pytest.mark.integration

WORDS = {"en": fund_english, "hi": fund_hindi, "ml": fund_malayalam}
MONEY_TALK = re.compile(r"₹\s?(?:99|299|2,999)\b|premium|autopay|trial|razorpay|/pay\b", re.I)


@pytest.fixture(autouse=True)
def bank(monkeypatch):
    Bank.subs, Bank.down = {}, set()
    monkeypatch.setattr(razorpay, "Client", Bank)


def selling() -> dict:
    return {
        "billing_enabled": True,
        "billing_checkout_enabled": True,
        "billing_owner_included": False,
        "token_encryption_key": ENCRYPTION_KEY,
        "cors_origins": ["http://127.0.0.1:3071"],
        "web_app_url": "http://127.0.0.1:3071",
        "razorpay_fund_plan_id": MONTHLY,
        "razorpay_fund_year_plan_id": YEARLY,
        **GATEWAY,
    }


def pair(chats, **changes):
    payer, home = together(chats, language="en", **selling(), **changes)
    # Neither has FinBoy's own trial: WhatsApp sign-ups wait for their AutoPay.
    return payer, home


def weekly_told(chats, payer):
    with chats.pg() as session:
        members.seat(session, payer.household()).fund.week_told_at = datetime.now(UTC)
        session.commit()


def approve(chats, payer, product="fund_month"):
    """The payer finishes Razorpay's window from the card."""
    user = payer.household()
    with chats.pg() as session:
        shown = views.fund_offer(session, payer.settings, user)
        row = checkout.start_fund(
            session, payer.settings, user, product=product, offer=shown.token, via="link"
        )
        Bank.subs[row.subscription_id].status = "authenticated"
        checkout.reconcile(session, Bank(None), row, datetime.now(UTC), settings=payer.settings)
        session.commit()
        return row


def test_the_start_card_comes_once_after_the_familys_third_entry(chat):  # noqa: F811
    payer, home = pair(chat)
    payer.say("sent 10000 home")
    home.say("fish 400")
    home.say("rice 300")
    assert len(payer.say("home fund")) == 1, "two entries"
    home.say("milk 50")
    status, card = payer.say("home fund")
    assert "Left" in status["text"] and card["text"] == fund_english.START_CARD
    title, link = card["url_button"]
    assert title == fund_english.START_BUTTON and "/pay#" in link
    assert len(payer.say("home fund")) == 1, "once"


def test_after_five_entries_and_the_first_week_the_payer_gets_the_card_instead(chat):  # noqa: F811
    payer, home = pair(chat)
    payer.say("sent 10000 home")
    for spend in ("fish 400", "rice 300", "milk 50", "oil 200", "soap 100", "tea 20"):
        assert "Home Fund" in home.say(spend)[0]["text"]
    assert "Left" in payer.say("home fund")[0]["text"], "the first week isn't over"
    weekly_told(chat, payer)
    for asked in ("home fund", "how much is left?"):
        (card,) = payer.say(asked)
        assert card["text"] == fund_english.paused_lead(6) + fund_english.START_CARD, asked
        assert "8,930" not in card["text"], "the figures wait"
    # Money sent is still written down, and the family's side goes on.
    assert payer.say("sent 5000 home")
    assert "₹13,930 left" in home.say("how much is left?")[0]["text"]
    approve(chat, payer)
    assert "₹13,930" in payer.say("home fund")[0]["text"]
    (on,) = payer.say("premium")
    assert on["text"].startswith("🏠 Your Home Fund is on, with Premium for you and your family.")
    assert "₹299" in on["text"]


def test_the_payer_stops_the_autopay_in_the_chat(chat):  # noqa: F811
    payer, home = pair(chat)
    home.say("fish 400")
    row = approve(chat, payer, "fund_year")
    (ask,) = payer.say("stop autopay")
    assert ask["text"].startswith("Stop the Home Fund's AutoPay? Nothing more will be charged, and")
    payer.tap([ask], "stopautopay")
    assert Bank.subs[row.subscription_id].status == "cancelled"
    (status,) = payer.say("home fund")
    assert "Spent" in status["text"], "the free month they started still runs"


@pytest.mark.parametrize("who", ["payer", "home"])
def test_only_the_payer_hears_that_the_autopay_ended_with_the_fund(chat, who):  # noqa: F811
    payer, home = pair(chat)
    row = approve(chat, payer)
    leaver, other = (payer, home) if who == "payer" else (home, payer)
    (ask,) = leaver.say("leave home fund")
    assert (fund_english.AUTOPAY_STOPS in ask["text"]) == (who == "payer")
    (left,) = leaver.tap([ask], "fundclose")
    assert (fund_english.AUTOPAY_OFF in left["text"]) == (who == "payer")
    assert Bank.subs[row.subscription_id].status == "cancelled"
    told = other.say("rice 100")[-1]
    assert "the Home Fund on" in told["text"]
    assert (fund_english.AUTOPAY_OFF in told["text"]) == (who == "home"), "only the payer's"
    assert not (who == "payer" and MONEY_TALK.search(told["text"]))


def test_an_autopay_razorpay_cannot_stop_yet_is_stopped_by_the_job(chat):  # noqa: F811
    payer, _home = pair(chat)
    row = approve(chat, payer)
    (ask,) = payer.say("leave home fund")
    Bank.down = {"cancel"}
    (left,) = payer.tap([ask], "fundclose")
    assert fund_english.AUTOPAY_STOPPING in left["text"]
    Bank.down = set()
    with chat.pg() as session:
        renewals.run(session, payer.settings, Bank(None))
        assert session.get(RazorpayEnrollment, row.id).status == "cancelled"


@pytest.mark.parametrize("language", ["en", "hi", "ml"])
def test_nobody_at_home_is_ever_told_about_money_for_finboy(chat, monkeypatch, language):  # noqa: F811
    """A whole life in the chat, with the payer's side unpaid: every reply is read."""
    payer, home = together(chat, language=language, **selling())
    fw = WORDS[language]
    entry = {"en": "fish 400", "hi": "मछली 400", "ml": "മീൻ 400"}[language]
    payer.say("sent 10000 home")
    replies = []
    for _ in range(7):
        replies += home.say(entry)
    weekly_told(chat, payer)
    assert payer.say("home fund")[0]["url_button"], "their side is paused"
    voice, _ = hear(home, monkeypatch, entry, language)
    assert voice[0]["text"] != fw.TYPE_VOICE, "their first 30 days have everything"
    # A month later, with nobody paying.
    with chat.pg() as session:
        session.execute(
            update(User)
            .where(User.id == home.household())
            .values(consented_at=datetime.now(UTC) - timedelta(days=40))
        )
        session.commit()
    voice, _ = hear(home, monkeypatch, entry, language)
    assert voice[0]["text"] == fw.TYPE_VOICE
    picture = photo(home, monkeypatch, chat, kind="spent", rupees=450, category="health")
    assert picture[0]["text"] == fw.TYPE_PHOTO
    replies += voice + picture
    for text in (
        "premium",
        "stop autopay",
        "home fund",
        "how much is left?",
        "today",
        "this month",
        "help",
        "home fund settings",
        "leave home fund",
        "stop",
        "start",
        entry,
    ):
        replies += home.say(text)
    shown = [reply["text"] or "" for reply in replies]
    shown += [title for reply in replies for _, title in reply.get("buttons", [])]
    shown += ["".join(reply["url_button"]) for reply in replies if reply.get("url_button")]
    told = [text for text in shown if MONEY_TALK.search(text)]
    # Someone who asks to stop AutoPay by name is told that it isn't on.
    assert told == [english.AUTOPAY_NOT_ON]
    assert len(replies) > 20
    with chat.pg() as session:
        assert not session.scalars(
            select(RazorpayEnrollment).where(RazorpayEnrollment.user_id == home.household())
        ).all()
