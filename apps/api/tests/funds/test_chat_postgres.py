"""The Home Fund played through in WhatsApp, with the real processor and PostgreSQL. Meta is a
recording fake; every name, number and amount is synthetic (docs/home-fund-round/contract.md)."""

import re
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

import pytest
from accounts.support import Meta, Phone, settings_for
from finboy.core.clock import IST, today_ist
from finboy.db.models.core import User
from finboy.db.models.funds import FundInvite, FundMember, FundTopup
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppBinding, WhatsAppEveningSend
from finboy.services.funds import members, totals
from finboy.services.money.engine import PeriodSpec, money_summary
from finboy.services.statements.gpay import Row
from finboy.services.statements.gpay import Statement as GPayStatement
from finboy.services.statements.service import run_statement_import, start_import
from finboy.services.whatsapp import (
    capture,
    fund,
    fund_english,
    fund_hindi,
    fund_malayalam,
    pilot,
)
from finboy.services.whatsapp.config import channel_config
from finboy.services.whatsapp.events import InboundQuestion
from finboy.services.whatsapp.meta import DownloadedMedia
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import select, update

from .conftest import FundMeta

pytestmark = pytest.mark.integration

ABROAD, HOME, OTHER = "971500000071", "919000000072", "919000000073"
WORDS = {"en": fund_english, "hi": fund_hindi, "ml": fund_malayalam}


@pytest.fixture
def chat(chats):
    """Two phones: one abroad, one at home. Only entries read by rules, no model."""
    return chats


def phone(chats, number, **changes):
    settings = settings_for(home_fund_enabled=True, **changes)
    return Phone(chats.pg, settings, channel_config(settings), number)


def text_of(replies):
    return "\n".join(reply["text"] or "" for reply in replies)


def titles(reply):
    return [title for _, title in reply.get("buttons", [])]


def invitation(reply):
    """The code inside the invitation a "Send invitation" button shares."""
    _, url = reply["url_button"]
    assert url.startswith("https://wa.me/?text=") and len(url) < 2000
    message = parse_qs(urlsplit(url).query)["text"][0]
    link = re.search(r"https://wa\.me/919000000099\?text=(\S+)", message)
    assert link, message
    return message, unquote(link[1])


def start(chats, payer, name="Arjun", language="ml"):
    payer.say("Hi FinBoy")
    (intro,) = payer.say("home fund")
    (ask,) = payer.tap([intro], "fundsend")
    assert "name" in ask["text"].lower() or ask["text"] == fund_english.NAME_ASK_PAYER
    (which,) = payer.say(name)
    (ready,) = payer.tap([which], f"fundlang{language}")
    return invitation(ready)


def together(chats, *, language="ml", **changes):
    """A fund both have joined, by the real messages."""
    payer, home = phone(chats, ABROAD, **changes), phone(chats, HOME, **changes)
    _, words = start(chats, payer, language=language)
    (card,) = home.say(words)
    home.tap([card], "fundjoin")
    return payer, home


def balance(chats, person):
    with chats.pg() as session:
        seat = members.seat(session, person.household())
        return totals.balance(session, seat.fund.id)


# --- Starting and joining -------------------------------------------------------------------------


def test_from_home_fund_to_a_first_entry_without_a_form_or_the_website(chat):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    assert payer.say("Hi FinBoy")
    (intro,) = payer.say("Home fund")
    assert intro["text"] == fund_english.START
    assert titles(intro) == ["I send money", "I'm at home", "Not now"]
    (ask,) = payer.tap([intro], "fundsend")
    assert ask["text"] == fund_english.NAME_ASK_PAYER
    (which,) = payer.say("Arjun")
    assert "*Arjun*" in which["text"] and titles(which) == ["English", "हिंदी", "മലയാളം"]
    (ready,) = payer.tap([which], "fundlangml")
    assert ready["url_button"][0] == fund_english.SEND_INVITATION
    message, words = invitation(ready)
    assert message.startswith("🏠 ഞാൻ FinBoy-ൽ ഒരു ഹോം ഫണ്ട് തുടങ്ങി.") and "ചേരാൻ" in message
    assert re.fullmatch(r"Join Home Fund [2-9A-Z]{5}-[2-9A-Z]{5}", words)

    # The person at home has never written to FinBoy before.
    before = len(Meta.log)
    (card,) = home.say(words)
    assert card["text"] == fund_malayalam.join_home("Arjun"), "in the family's language"
    assert titles(card) == ["✅ ചേരാം", "വേണ്ട, നന്ദി"]
    replies = home.tap([card], "fundjoin")
    assert replies[0]["to"] == HOME and replies[0]["text"] == fund_malayalam.JOINED_HOME
    told = [reply for reply in Meta.log[before:] if reply["to"] == ABROAD]
    assert [reply["text"] for reply in told] == [fund_english.joined_notice()]

    (money,) = payer.say("sent 50000 home")
    assert money["text"] == "✅ Added to the Home Fund: ₹50,000. Left: ₹50,000"
    (first,) = home.say("മീൻ 500")
    assert "🏠 ഹോം ഫണ്ട്: ₹49,500 ബാക്കി" in first["text"]
    found = balance(chat, home)
    assert (found.added_minor, found.spent_minor) == (5_000_000, 50_000)


@pytest.mark.parametrize("language", ["en", "hi", "ml"])
def test_joining_in_each_language(chat, language):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    message, words = start(chat, payer, language=language)
    fw = WORDS[language]
    assert message.startswith(fw.invitation("")[:20])
    (card,) = home.say(words)
    assert card["text"] == fw.join_home("Arjun")
    joined = home.tap([card], "fundjoin")[0]
    assert joined["text"] == fw.JOINED_HOME
    (status,) = home.say("home fund")
    assert status["text"].startswith(
        fw.status(added=0, spent=0, left=0, known=False, days=None, low=False, top=None)[0][:12]
    )


def test_someone_at_home_can_start_it_and_invite_the_person_abroad(chat):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    home.say("Hi FinBoy")
    (intro,) = home.say("home fund")
    (ask,) = home.tap([intro], "fundhome")
    assert ask["text"] == fund_english.NAME_ASK_HOME
    (ready,) = home.say("Amma")
    assert "They won't see each thing you buy" in ready["text"], "what will be shared comes first"
    _, words = invitation(ready)
    (card,) = payer.say(words)
    assert card["text"] == fund_english.join_payer("Amma")
    (joined, told) = payer.tap([card], "fundjoin")
    assert joined["text"].startswith(fund_english.JOINED_PAYER)
    assert fund_english.NAME_ASK_PAYER in joined["text"], "the family sees this name"
    assert told["to"] == HOME and "has joined your Home Fund" in told["text"]
    (named,) = payer.say("Arjun")
    assert named["text"] == fund_english.named("Arjun")
    with chat.pg() as session:
        seat = members.seat(session, home.household())
        assert (seat.payer.name, seat.home.name, seat.fund.source) == ("Arjun", "Amma", "chat")


@pytest.mark.parametrize("words", ["ok", "join", "ശരി"])
def test_typing_yes_joins_like_the_button(chat, words):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    _, code = start(chat, payer)
    home.say(code)
    assert home.say(words)[0]["text"] == fund_malayalam.JOINED_HOME


def test_saying_no_keeps_nothing_about_someone_new(chat):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    _, words = start(chat, payer)
    (card,) = home.say(words)
    user = home.household()
    (reply,) = home.tap([card], "funddecline")
    assert reply["text"] == fund_malayalam.JOIN_DECLINED
    with chat.pg() as session:
        assert session.get(User, user) is None and home.household() is None
        mine = members.seat(session, payer.household()).fund.id
        (invite,) = session.scalars(select(FundInvite).where(FundInvite.fund_id == mine))
        assert invite.used_at is None, "the payer only sees that it hasn't been used"
    (status,) = payer.say("home fund")
    assert "hasn't joined yet" in status["text"] and status["url_button"]


def test_used_expired_and_made_up_invitations_connect_nobody(chat):
    payer, home, other = phone(chat, ABROAD), phone(chat, HOME), phone(chat, OTHER)
    _, words = start(chat, payer, language="en")
    assert home.say("Join Home Fund AAAAA-BBBBB")[0]["text"] == fund_english.INVITE_GONE
    with chat.pg() as session:
        mine = members.seat(session, payer.household()).fund.id
        session.execute(
            update(FundInvite)
            .where(FundInvite.fund_id == mine)
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        session.commit()
    assert home.say(words)[0]["text"] == fund_english.INVITE_GONE
    (again,) = payer.say("home fund")
    _, fresh = invitation(again)
    assert payer.say(fresh)[0]["text"] == fund_english.INVITE_OWN
    (card,) = home.say(fresh)
    home.tap([card], "fundjoin")
    assert other.say(fresh)[0]["text"] == fund_english.INVITE_GONE
    with chat.pg() as session:
        mine = members.seat(session, payer.household()).fund.id
        assert len(session.scalars(select(FundMember).where(FundMember.fund_id == mine)).all()) == 2


def test_two_people_open_one_invitation_and_only_the_first_joins(chat):
    payer, home, other = phone(chat, ABROAD), phone(chat, HOME), phone(chat, OTHER)
    _, words = start(chat, payer, language="en")
    (card,), (theirs,) = home.say(words), other.say(words)
    assert home.tap([card], "fundjoin")[0]["text"] == fund_english.JOINED_HOME
    assert other.tap([theirs], "fundjoin")[0]["text"] == fund_english.INVITE_GONE
    assert members_of(chat, other) is None


def members_of(chats, person):
    with chats.pg() as session:
        user = person.household()
        return members.seat(session, user) if user else None


def test_an_invited_person_joins_when_finboy_is_full(chat):
    payer = phone(chat, ABROAD)
    _, words = start(chat, payer, language="en")
    home = phone(chat, HOME, signup_limit=1)
    assert home.say("Hi FinBoy")[0]["text"].startswith("FinBoy is full")
    (card,) = home.say(words)
    assert home.tap([card], "fundjoin")[0]["text"] == fund_english.JOINED_HOME


def test_an_existing_household_joins_and_its_earlier_entries_stay_private(chat):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    home.say("Hi FinBoy")
    home.say("medicine 300")
    _, words = start(chat, payer, language="en")
    (card,) = home.say(words)
    home.tap([card], "fundjoin")
    home.say("fish 500")
    assert balance(chat, home).spent_minor == 50_000


# --- Money sent -----------------------------------------------------------------------------------


def test_money_in_every_way_it_is_said(chat):
    payer, _ = together(chat)
    assert "₹46,000 (2,000 AED)" in payer.say("sent 2000 AED (₹46,000)")[0]["text"]
    (ask,) = payer.say("sent 1500 dirhams")
    assert ask["text"] == fund_english.RUPEES_ASK, "FinBoy never guesses a rate"
    (done,) = payer.say("34500")
    assert "₹34,500 (1,500 AED)" in done["text"]
    (menu,) = payer.say("home fund")
    assert payer.tap([menu], "fundadd")[0]["text"] == fund_english.ADD_ASK
    assert "₹10,000" in payer.say("10000")[0]["text"]
    assert balance(chat, payer).added_minor == 4_600_000 + 3_450_000 + 1_000_000


def test_undo_put_back_and_the_right_amount(chat):
    payer, home = together(chat)
    home.say("fish 500")
    (card,) = payer.say("sent 5000 home")
    assert titles(card) == ["↩️ Undo", "✏️ Amount"]
    (gone,) = payer.tap([card], "undo")
    assert gone["text"] == "↩️ Taken out of the Home Fund: ₹5,000. ₹500 more spent than was sent"
    (back,) = payer.tap([gone], "putback")
    assert "Left: ₹4,500" in back["text"]
    (ask,) = payer.tap([back], "amount")
    assert ask["text"] == fund_english.TOPUP_AMOUNT_ASK
    assert payer.say("6000")[0]["text"] == "✏️ Now ₹6,000. Left: ₹5,500"
    # The next bare amount isn't taken for another fix.
    payer.say("7000")
    assert balance(chat, payer).added_minor == 600_000


def test_the_same_transfer_told_by_both_counts_once(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 46000 home")
    (ask,) = home.say("Arjun sent 46000")
    assert ask["text"].startswith("⚠️ Arjun already added ₹46,000 on")
    assert titles(ask) == ["Same money", "No, add it too"]
    assert balance(chat, home).added_minor == 4_600_000
    assert home.tap([ask], "fundsame")[0]["text"] == "👍 Counted once. Left: ₹46,000"
    assert balance(chat, home).added_minor == 4_600_000
    (ask,) = home.say("Arjun sent 46000")
    home.tap([ask], "fundboth")
    assert balance(chat, home).added_minor == 9_200_000


def test_money_the_home_got_from_anyone_is_asked_about_and_never_counted_twice(chat):
    payer, home = together(chat, language="en")
    saved, ask = home.say("got 12000")
    assert saved["buttons"] and ask["text"] == "🏠 Is this from Arjun, for the Home Fund?"
    home.tap([ask], "yes")
    found = balance(chat, home)
    assert found.added_minor == 1_200_000
    with chat.pg() as session:
        (row,) = session.scalars(
            select(Transaction).where(
                Transaction.user_id == home.household(), Transaction.amount_minor == 1_200_000
            )
        )
        assert (row.kind, row.category, row.fund_id) == ("transfer", "transfer", None)
    # The payer tells FinBoy as well: the same money.
    (same,) = payer.say("sent 12000 home")
    payer.tap([same], "fundsame")
    assert balance(chat, home).added_minor == 1_200_000


@pytest.mark.parametrize(
    "text,fw",
    [
        ("Arjun 12000", fund_english),
        ("അർജുൻ 12000", fund_malayalam),
        ("अर्जुन 12000", fund_hindi),
    ],
)
def test_the_payers_name_beside_an_amount_is_asked_about(chat, text, fw):
    """Neither "sent" nor "paid" was said, and the AI readers don't agree on it."""
    _payer, home = together(chat, language="en")
    saved, ask = home.say(text)
    assert saved["buttons"] and ask["text"] == fw.entry_ask_home("Arjun")
    assert balance(chat, home).spent_minor == 0, "never taken out of the fund"
    (added,) = home.tap([ask], "yes")
    found = balance(chat, home)
    assert (found.added_minor, found.spent_minor) == (1_200_000, 0)
    assert "₹12,000" in added["text"]
    with chat.pg() as session:
        (row,) = session.scalars(
            select(Transaction).where(
                Transaction.user_id == home.household(), Transaction.amount_minor == 1_200_000
            )
        )
        assert (row.direction, row.kind) == ("in", "transfer")
    # Undone: it was other money that came in, not spending.
    home.tap([added], "undo")
    found = balance(chat, home)
    assert (found.added_minor, found.spent_minor) == (0, 0)


def test_a_voice_note_that_lost_the_word_for_sent_is_asked_about(chat):
    _payer, home = together(chat, language="en")
    _saved, ask = home.say("Arjun 12000 പഴച്ചു")
    assert ask["text"] == fund_malayalam.entry_ask_home("Arjun")
    assert balance(chat, home).spent_minor == 1_200_000, "read as paid until they answer"
    home.tap([ask], "yes")
    found = balance(chat, home)
    assert (found.added_minor, found.spent_minor) == (1_200_000, 0)


def test_no_leaves_the_payers_name_and_an_amount_out_of_the_fund(chat):
    _payer, home = together(chat, language="en")
    _saved, ask = home.say("Arjun 12000")
    assert home.tap([ask], "no")[0]["text"] == fund_english.ENTRY_KEPT
    found = balance(chat, home)
    assert (found.added_minor, found.spent_minor) == (0, 0)


def test_the_payers_name_after_they_added_it_is_the_same_money(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 60000 home")
    (big,) = home.say("Arjun 60000")  # a large amount is checked before it is saved
    *_, ask = home.tap([big], "yes")
    assert ask["text"].startswith("⚠️ Arjun already added ₹60,000 on")
    home.tap([ask], "fundsame")
    found = balance(chat, home)
    assert (found.added_minor, found.spent_minor) == (6_000_000, 0)


@pytest.mark.parametrize("text", ["Amma 46000", "home 46000", "wife 46000"])
def test_family_beside_an_amount_from_the_payer_is_asked_about_too(chat, text):
    payer, _home = together(chat, language="en")
    saved, ask = payer.say(text)
    assert "₹46,000 paid" in saved["text"], "never as money they got"
    assert ask["text"] == fund_english.ENTRY_ASK_PAYER
    payer.tap([ask], "yes")
    assert balance(chat, payer).added_minor == 4_600_000


@pytest.mark.parametrize("text", ["Arjun 500", "Arjun stores 12000", "Rajan 12000"])
def test_small_amounts_shops_and_other_people_are_just_spending(chat, text):
    _payer, home = together(chat, language="en")
    (saved,) = home.say(text)
    assert saved["buttons"] and balance(chat, home).spent_minor > 0


# --- Spending at home -----------------------------------------------------------------------------


def test_what_is_left_follows_undo_a_fix_and_several_entries(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    (first,) = home.say("fish 400")
    assert first["text"].splitlines()[4] == "🏠 Home Fund: ₹9,600 left"
    (second,) = home.say("rice 1000")
    assert titles(second) == ["↩️ Undo", "✏️ Amount", "🔒 Private"]
    (undone,) = home.tap([second], "undo")
    assert undone["text"].endswith("🏠 Home Fund: ₹9,600 left")
    (many,) = home.say("oil 200, soap 100")
    assert many["text"].count("Home Fund") == 1 and "₹9,300 left" in many["text"]
    (third,) = home.say("milk 50")
    (ask,) = home.tap([third], "amount")
    assert "₹50" in ask["text"]
    assert "₹9,220 left" in home.say("80")[0]["text"]
    assert balance(chat, payer).left_minor == 922_000


def test_private_by_word_by_button_and_afterwards(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("fish 400")
    (typed,) = home.say("shoes 900 personal")
    assert fund_english.PRIVATE_LINE in typed["text"] and "personal" not in typed["text"].lower()
    assert titles(typed)[-1] == fund_english.USE_FUND
    assert balance(chat, home).spent_minor == 40_000
    (tapped,) = home.say("shirt 700")
    (private,) = home.tap([tapped], "private")
    assert private["text"].startswith(fund_english.kept_private("Arjun"))
    assert private["text"].endswith("🏠 Home Fund: ₹9,600 left")
    (shared,) = home.tap([private], "usefund")
    assert "₹8,900 left" in shared["text"]
    home.say("bag 100")
    assert "Kept private" in home.say("personal")[0]["text"]
    assert balance(chat, home).spent_minor == 110_000
    (mixed,) = home.say("rice 300, watch 2000 personal")
    assert "🔒" in mixed["text"] and "₹8,600 left" in mixed["text"]
    # "category" still opens the list, which the button no longer does.
    (listed,) = home.say("category")
    assert "rows" not in listed or listed["rows"]


def test_cash_from_an_atm_changes_nothing(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    assert home.say("ATM withdrawal 5000")[0]["text"] == fund_english.CASH
    found = balance(chat, home)
    assert (found.spent_minor, found.left_minor) == (0, 1_000_000)
    (listed,) = home.say("atm 3000, fish 500")
    assert "₹9,500 left" in listed["text"] and "Taking out cash" in listed["text"]


def test_how_much_is_left_and_this_month(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("fish 400")
    for person in (payer, home):
        assert person.say("how much is left?")[0]["text"] == "🏠 Home Fund: ₹9,600 left"
    for asked in ("this month", "today", "total", "balance"):
        assert "🏠 Home Fund: ₹9,600 left" in text_of(home.say(asked)), asked
    assert "Home Fund" not in text_of(home.say("groceries total")), "one category only"
    (status,) = payer.say("home fund")
    assert (
        "Added this month: ₹10,000" in status["text"] and "Spent this month: ₹400" in status["text"]
    )
    assert titles(status) == ["➕ Money sent", "⚙️ Settings"]


def test_nobody_else_sees_any_difference(chat):
    stranger = phone(chat, OTHER)
    stranger.say("Hi FinBoy")
    stranger.say("tea 20")
    (card,) = stranger.say("shoes 900 personal")
    assert titles(card)[-1] == "🏷️ Category" and "Home Fund" not in card["text"]
    (cash,) = stranger.say("ATM withdrawal 5000")
    assert "Saved" in cash["text"]
    off = phone(chat, OTHER)
    off.settings = settings_for(home_fund_enabled=False)
    assert fund_english.START not in text_of(off.say("home fund"))


# --- Settings and leaving -------------------------------------------------------------------------


def rows(reply):
    return {key.rsplit(":", 1)[1]: (key, title) for key, title in reply["rows"]}


def pick(person, reply, choice):
    key = rows(reply)[choice][0]
    return person.tap([{"buttons": [(key, "")]}], choice)


def test_the_home_decides_what_is_shared(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("medicine 400")
    assert "Most on:" in payer.say("home fund")[0]["text"]
    (settings,) = home.say("home fund settings")
    assert rows(settings)["fundtotals"][1] == fund_english.ROW_HIDE_TOTALS
    (ask,) = pick(home, settings, "fundtotals")
    assert ask["text"] == fund_english.hide_totals_ask("Arjun"), "it explains before they decide"
    assert home.tap([ask], "fundhide")[0]["text"] == fund_english.HIDDEN
    assert "Most on:" not in payer.say("home fund")[0]["text"]
    assert "Most on:" in home.say("home fund")[0]["text"]
    (settings,) = home.say("home fund settings")
    (ask,) = pick(home, settings, "fundentries")
    home.tap([ask], "fundshare")
    with chat.pg() as session:
        me = members.seat(session, home.household()).me
        assert (me.shares_categories, me.shares_entries) == (False, True)


def test_the_payers_settings(chat):
    payer, _ = together(chat, language="en")
    (settings,) = payer.say("home fund settings")
    assert pick(payer, settings, "fundlow")[0]["text"] == fund_english.LOW_OFF
    assert pick(payer, settings, "fundweek")[0]["text"] == fund_english.WEEK_OFF
    pick(payer, settings, "fundlimit")
    assert payer.say("4000")[0]["text"] == fund_english.limit_set(400_000)
    with chat.pg() as session:
        row = members.seat(session, payer.household()).fund
        assert (row.low_alerts, row.weekly, row.low_minor) == (False, False, 400_000)
    assert payer.say("home fund limit 6000")[0]["text"] == fund_english.limit_set(600_000)


@pytest.mark.parametrize("who", ["payer", "home"])
def test_leaving_works_from_the_next_message(chat, who):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("fish 400")
    leaver, other = (payer, home) if who == "payer" else (home, payer)
    (ask,) = leaver.say("leave home fund")
    assert leaver.tap([ask], "fundstay")[0]["text"] == fund_english.UNCHANGED
    (ask,) = leaver.say("leave home fund")
    leaver.tap([ask], "fundclose")
    (told,) = other.say("home fund")
    ended = "The person who sends money closed" if who == "payer" else "Your family left"
    assert told["text"].startswith(f"🏠 {ended} the Home Fund on")
    assert "₹" not in told["text"]
    assert "Home Fund" not in home.say("rice 100")[0]["text"], "the diary goes on as before"
    with chat.pg() as session:
        assert members.seat(session, payer.household()) is None
        mine = Transaction.user_id == home.household()
        assert len(session.scalars(select(Transaction).where(mine)).all()) == 2


def test_this_month_is_the_funds_for_a_payer_without_a_diary(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("fish 400")
    (month,) = payer.say("this month")
    assert "Spent this month: ₹400" in month["text"] and "chai 20" not in month["text"]
    payer.say("lunch 25")
    (own,) = payer.say("this month")
    assert "₹25" in own["text"] and own["text"].endswith("🏠 Home Fund: ₹9,600 left")


@pytest.mark.parametrize("by", ["payer", "home", "admin"])
def test_whoever_did_not_end_it_is_told_once(chat, by):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("fish 400")
    with chat.pg() as session:
        members.close(session, members.seat(session, home.household()).fund.id, by)
        session.commit()
    line = {
        "payer": "🏠 The person who sends money closed the Home Fund on",
        "home": "🏠 Your family left the Home Fund on",
        "admin": "🏠 The Home Fund was closed on",
    }[by]
    for person, role in ((home, "home"), (payer, "payer")):
        if by == role:
            assert "Home Fund" not in text_of(person.say("rice 100")), "they ended it themselves"
            continue
        first = person.say("rice 100")
        assert first[0]["text"].startswith("✅ Saved: ₹100 paid")
        assert first[-1]["text"].startswith(line)
        assert first[-1]["text"].endswith("To start again, send *home fund*.")
        assert "Home Fund" not in text_of(person.say("tea 20")), "once is enough"


def test_how_much_is_left_says_that_it_ended(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    (ask,) = home.say("leave home fund")
    home.tap([ask], "fundclose")
    (told,) = payer.say("how much is left?")
    assert told["text"].startswith("🏠 Your family left the Home Fund on")
    assert "I send money" in titles(told)
    assert "Home Fund" not in text_of(payer.say("how much is left?")), "then their own diary"


def test_the_joined_notice_uses_the_template_outside_the_window(chat):
    payer = phone(chat, ABROAD, whatsapp_fund_joined_template="finboy_fund_joined")
    home = phone(chat, HOME, whatsapp_fund_joined_template="finboy_fund_joined")
    _, words = start(chat, payer, language="en")
    with chat.pg() as session:
        session.execute(
            update(WhatsAppBinding)
            .where(WhatsAppBinding.user_id == payer.household())
            .values(last_inbound_at=datetime.now(UTC) - timedelta(hours=30))
        )
        session.commit()
    (card,) = home.say(words)
    told = home.tap([card], "fundjoin")[-1]
    assert (told["to"], told["template"], told["language"]) == (ABROAD, "finboy_fund_joined", "en")
    with chat.pg() as session:
        (row,) = session.scalars(
            select(WhatsAppEveningSend)
            .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppEveningSend.binding_id)
            .where(WhatsAppBinding.user_id == payer.household())
        )
        assert (row.kind, row.via, row.state, row.day) == (
            "fund_joined",
            "template",
            "sent",
            today_ist(),
        )


def test_the_invitation_code_is_never_kept(chat):
    payer, home = phone(chat, ABROAD), phone(chat, HOME)
    _, words = start(chat, payer)
    code = words.rsplit(" ", 1)[1]
    with chat.pg() as session:
        assert all(code not in row.code_digest for row in session.scalars(select(FundInvite)))
    from finboy.services.conversations import store

    assert store.clean(words) == "[Home Fund invitation]"
    assert store.clean("a well-known never-early") == "a well-known never-early"
    assert home and fund.JOIN_TEXT in words


def test_topups_belong_to_the_person_who_added_them(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    with chat.pg() as session:
        (row,) = session.scalars(select(FundTopup).where(FundTopup.user_id == payer.household()))
        assert (row.added_by, row.user_id, row.status) == ("payer", payer.household(), "counted")


# --- Other ways to say it -------------------------------------------------------------------------


def hear(person, monkeypatch, words, language):
    """A voice note: what speech-to-text hears, and whether FinBoy answers aloud as well."""
    spoken = []
    monkeypatch.setattr(
        pilot.speech,
        "transcribe_audio",
        lambda **_kwargs: SimpleNamespace(transcript=words, detected_language=language),
    )
    note = DownloadedMedia(b"x", "audio/ogg")
    monkeypatch.setattr(FundMeta, "download_audio", lambda *_args: note, raising=False)
    monkeypatch.setattr(pilot.Conversation, "speak", lambda _c, text, *_a: spoken.append(text))
    sent = person.send(
        InboundQuestion(
            "wamid." + uuid4().hex,
            person.number,
            datetime.now(UTC),
            "audio",
            media_id="1",
            mime_type="audio/ogg",
        )
    )
    return sent, spoken


def test_a_voice_note_is_answered_with_what_is_left_aloud_too(chat, monkeypatch):
    payer, home = together(chat)
    (money,), aloud = hear(payer, monkeypatch, "വീട്ടിലേക്ക് അമ്പതിനായിരം അയച്ചു", "ml")
    assert money["text"].startswith("✅ ഹോം ഫണ്ടിൽ ചേർത്തു: ₹50,000.")
    assert aloud == ["ഹോം ഫണ്ടിൽ 50,000 രൂപ ചേർത്തു. 50,000 രൂപ ബാക്കിയുണ്ട്."]
    (saved,), aloud = hear(home, monkeypatch, "മീൻ 500", "ml")
    assert "🏠 ഹോം ഫണ്ട്: ₹49,500 ബാക്കി" in saved["text"]
    assert aloud[0].endswith("ഹോം ഫണ്ടിൽ 49,500 രൂപ ബാക്കിയുണ്ട്.")
    (cash,), _ = hear(home, monkeypatch, "എടിഎമ്മിൽ നിന്ന് പതിനായിരം എടുത്തു", "ml")
    assert cash["text"] == fund_malayalam.CASH
    (status,), aloud = hear(home, monkeypatch, "ഹോം ഫണ്ട്", "ml")
    assert status["text"].startswith("🏠 *ഹോം ഫണ്ട്*") and "🏠" not in aloud[0]


def test_family_money_is_saved_as_usual_and_then_asked_about(chat):
    payer, home = together(chat, language="en")
    saved, ask = payer.say("gave uncle 5000")
    assert "Saved" in saved["text"] and ask["text"] == fund_english.ENTRY_ASK_PAYER
    assert payer.tap([ask], "no")[0]["text"] == fund_english.ENTRY_KEPT
    assert balance(chat, home).added_minor == 0
    _, ask = payer.say("gave uncle 6000")
    (added,) = payer.tap([ask], "yes")
    assert added["text"] == "✅ Added to the Home Fund: ₹6,000. Left: ₹6,000"
    with chat.pg() as session:
        month = money_summary(session, user_id=payer.household(), period=PeriodSpec())
        assert month.confirmed_outflows_minor == 500_000, "only what didn't go to the fund"
    # Undo gives the payer their entry back.
    payer.tap([added], "undo")
    with chat.pg() as session:
        month = money_summary(session, user_id=payer.household(), period=PeriodSpec())
        assert month.confirmed_outflows_minor == 1_100_000
    assert balance(chat, home).added_minor == 0


def photo(person, monkeypatch, chats, **entry):
    """A UPI screenshot, already read."""

    def captured(_engine, settings, _client, question, user_id, **_kwargs):
        with chats.pg() as session:
            engine = session.get_bind()
        return capture.record_entry(
            engine,
            settings,
            user_id=user_id,
            entry_id=question.message_id,
            entry=Statement(
                entry["kind"], entry["rupees"] * 100, None, "upi", today_ist(), entry["category"]
            ),
            received_at=question.provider_at,
        )

    monkeypatch.setattr(pilot.capture, "capture_screenshot", captured)
    return person.send(
        InboundQuestion(
            "wamid." + uuid4().hex,
            person.number,
            datetime.now(UTC),
            "image",
            media_id="1",
            mime_type="image/jpeg",
        )
    )


def test_a_screenshot_of_money_already_added_counts_once(chat, monkeypatch):
    payer, home = together(chat, language="en")
    payer.say("sent 20000 home")
    _, ask = photo(payer, monkeypatch, chat, kind="spent", rupees=20_000, category="other")
    assert ask["text"].startswith("⚠️ You already added ₹20,000 to the Home Fund on")
    payer.tap([ask], "fundsame")
    _, ask = photo(home, monkeypatch, chat, kind="received", rupees=20_000, category="other_income")
    assert ask["text"].startswith("⚠️ Arjun already added ₹20,000 on")
    home.tap([ask], "fundsame")
    assert balance(chat, home).added_minor == 2_000_000
    with chat.pg() as session:
        out = money_summary(session, user_id=payer.household(), period=PeriodSpec())
        came = money_summary(session, user_id=home.household(), period=PeriodSpec())
        assert (out.confirmed_outflows_minor, came.tracked_income_minor) == (0, 0)


def test_a_bill_photo_comes_out_of_the_fund(chat, monkeypatch):
    payer, home = together(chat, language="en")
    payer.say("sent 5000 home")
    (saved,) = photo(home, monkeypatch, chat, kind="spent", rupees=450, category="health")
    assert "🏠 Home Fund: ₹4,550 left" in saved["text"]


def test_the_home_fund_is_mentioned_once_ever_and_only_when_switched_on(chat):
    quiet = phone(chat, OTHER)
    quiet.say("Hi FinBoy")
    quiet.say("tea 20")
    assert len(quiet.say("gave uncle 5000")) == 1, "the second switch is off"
    person = phone(chat, HOME, home_fund_offered=True)
    person.say("Hi FinBoy")
    person.say("tea 20")
    _, mention = person.say("gave uncle 5000")
    assert mention["text"] == fund_english.MENTION_PAYER
    assert titles(mention) == ["Tell me more", "No, thanks"]
    (intro,) = person.tap([mention], "fundopen")
    assert intro["text"] == fund_english.START
    assert len(person.say("gave uncle 7000")) == 1
    person.tap([intro], "fundsend")
    with chat.pg() as session:
        assert members.seat(session, person.household()).fund.source == "offer"


def test_a_name_is_never_taken_from_something_else(chat):
    payer = phone(chat, ABROAD)
    payer.say("Hi FinBoy")
    (intro,) = payer.say("home fund")
    payer.tap([intro], "fundsend")
    assert "Saved" in payer.say("tea 20")[0]["text"]
    payer.say("today")
    payer.say("ok")
    with chat.pg() as session:
        assert members.seat(session, payer.household()).me.name is None
    assert "*Arjun K*" in payer.say("Arjun K")[0]["text"]


def test_a_statement_never_counts_money_already_added(chat):
    payer, home = together(chat, language="en")
    payer.say("sent 30000 home")
    day = today_ist()
    row = Row(
        page=1,
        position=1,
        occurred_at=datetime(day.year, day.month, day.day, 9, tzinfo=IST),
        direction="out",
        name="AMMA K",
        detail="Paid to AMMA K",
        upi_id="123412341234",
        bank="Sample Bank",
        last4="1234",
        amount_minor=3_000_000,
    )
    paper = GPayStatement(
        phone=None,
        period_start=day,
        period_end=day,
        sent_minor=3_000_000,
        received_minor=0,
        rows=(row,),
        pages=1,
    )
    user = payer.household()
    with chat.pg() as session:
        run, holder = start_import(
            session, settings=payer.settings, user_id=user, statement=paper, file_sha256="f" * 64
        )
        engine = session.get_bind()
    run_statement_import(engine, run.id, paper, file_sha256="f" * 64, holder=holder)
    with chat.pg() as session:
        month = money_summary(session, user_id=user, period=PeriodSpec())
        assert month.confirmed_outflows_minor == 0
    assert balance(chat, home).added_minor == 3_000_000
