"""The two messages FinBoy sends the payer by itself (docs/home-fund-round/contract.md): a low
balance and the week's summary, at most one a day, in their own evening. Synthetic only."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from accounts.support import Meta
from finboy.core.clock import IST
from finboy.db.models.funds import Fund, FundMember, FundTopup
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppBinding, WhatsAppEveningSend
from finboy.services.funds import members
from finboy.services.whatsapp import evening, fund_english, fund_hindi, fund_malayalam, fund_notices
from finboy.services.whatsapp.config import channel_config
from finboy.services.whatsapp.meta import MetaUnavailable, SendUnknown
from sqlalchemy import select, update

from .conftest import FundMeta
from .test_chat_postgres import ABROAD, HOME, chat, start, together  # noqa: F401
from .test_chat_postgres import phone as phone_with

pytestmark = pytest.mark.integration

DUBAI = ZoneInfo("Asia/Dubai")
# A Sunday; every time below is worked out from it.
SUNDAY = datetime(2027, 1, 10, 19, 10, tzinfo=DUBAI)
TEMPLATES = {
    "whatsapp_fund_low_template": "finboy_fund_low",
    "whatsapp_fund_week_template": "finboy_fund_week",
}


def run(chats, payer, now: datetime, client=FundMeta) -> list[dict]:
    """One hourly run at `now`; returns what reached WhatsApp."""
    before = len(Meta.log)
    config = channel_config(payer.settings)
    counts = fund_notices.send_due(chats.pg, payer.settings, config, client(config), now)
    assert set(counts) == {"sent", "failed", "unknown", "skipped"}
    return Meta.log[before:]


def settle(chats, payer, *, wrote: datetime, spent_on: datetime | None = None, both=None):
    """Move this fund's history to where the test's clock is."""
    with chats.pg() as session:
        fund = members.seat(session, payer.household()).fund.id
        session.execute(
            update(WhatsAppBinding)
            .where(WhatsAppBinding.user_id == payer.household())
            .values(last_inbound_at=wrote.astimezone(UTC))
        )
        if spent_on is not None:
            session.execute(
                update(Transaction)
                .where(Transaction.fund_id == fund)
                .values(occurred_at=spent_on.astimezone(UTC))
            )
            session.execute(
                update(FundTopup)
                .where(FundTopup.fund_id == fund)
                .values(day=spent_on.astimezone(IST).date(), created_at=spent_on.astimezone(UTC))
            )
        session.execute(
            update(FundMember)
            .where(FundMember.fund_id == fund)
            .values(joined_at=(both or wrote - timedelta(days=30)).astimezone(UTC))
        )
        session.commit()


def back_to_now(chats, person):
    """Before they write again: a message older than their last one would be ignored."""
    with chats.pg() as session:
        session.execute(
            update(WhatsAppBinding)
            .where(WhatsAppBinding.user_id == person.household())
            .values(last_inbound_at=datetime.now(UTC) - timedelta(minutes=5))
        )
        session.commit()


def low_fund(chats, language="en", **changes):
    """₹10,000 added and ₹9,000 spent, three days ago: ₹1,000 left, under a fifth of it."""
    payer, home = together(chats, language=language, **TEMPLATES, **changes)
    payer.say("sent 10000 home")
    home.say("rice 9000")
    friday = SUNDAY - timedelta(days=2)
    settle(chats, payer, wrote=friday, spent_on=friday - timedelta(days=1))
    return payer, home, friday


def test_low_once_until_money_is_added(chat):  # noqa: F811
    payer, home, friday = low_fund(chat)
    (told,) = run(chat, payer, friday)
    assert told["to"] == ABROAD
    assert told["text"] == "🏠 Your Home Fund is running low.\nLeft: *₹1,000*"
    assert [title for _, title in told["buttons"]] == list(fund_english.LOW_BUTTONS)
    for later in (timedelta(hours=1), timedelta(days=1)):
        assert run(chat, payer, friday + later) == []
    home.say("fish 500")
    assert run(chat, payer, friday + timedelta(days=1, hours=1)) == [], "still the same low"
    # Money comes in, it runs low again, and they hear again.
    back_to_now(chat, payer)
    payer.say("sent 5000 home")
    home.say("fees 5000")
    settle(chat, payer, wrote=friday + timedelta(days=4))
    assert "Left: *₹500*" in run(chat, payer, friday + timedelta(days=4))[0]["text"]


def test_the_buttons_on_a_low_message(chat):  # noqa: F811
    payer, _, friday = low_fund(chat)
    (told,) = run(chat, payer, friday)
    back_to_now(chat, payer)
    (later,) = payer.tap([told], "fundlater")
    assert later["text"] == fund_english.LOW_LATER
    (ask,) = payer.tap([told], "fundadd")
    assert ask["text"] == fund_english.ADD_ASK
    assert "Left: ₹21,000" in payer.say("20000")[0]["text"]


@pytest.mark.parametrize("hour,sent", [(17, 0), (18, 1), (20, 1), (21, 0), (23, 0), (3, 0)])
def test_only_in_the_payers_own_evening(chat, hour, sent):  # noqa: F811
    payer, _, friday = low_fund(chat)
    assert len(run(chat, payer, friday.replace(hour=hour))) == sent


@pytest.mark.parametrize(
    "number,name",
    [
        ("971500000071", "Asia/Dubai"),
        ("966500000071", "Asia/Riyadh"),
        ("447700900071", "Europe/London"),
        ("12025550171", "America/New_York"),
        ("919000000071", "Asia/Kolkata"),
        ("353850000071", "Europe/Dublin"),
        ("999000000071", "Asia/Kolkata"),
    ],
)
def test_the_country_code_gives_the_time_zone(number, name):
    assert fund_notices.zone(number).key == name


@pytest.mark.parametrize(
    "language,fw", [("en", fund_english), ("hi", fund_hindi), ("ml", fund_malayalam)]
)
def test_outside_the_window_the_approved_template_goes_with_the_same_values(chat, language, fw):  # noqa: F811
    payer, _, friday = low_fund(chat)
    with chat.pg() as session:
        session.execute(
            update(WhatsAppBinding)
            .where(WhatsAppBinding.user_id == payer.household())
            .values(last_language=language)
        )
        session.commit()
    settle(chat, payer, wrote=friday - timedelta(days=3), spent_on=friday - timedelta(days=1))
    (told,) = run(chat, payer, friday)
    assert (told["template"], told["language"]) == ("finboy_fund_low", language)
    assert told["values"] == [fw.left_value(100_000), fw.lasts_value(None)]
    assert len(told["buttons"]) == 2
    (told,) = run(chat, payer, SUNDAY)
    assert told["template"] == "finboy_fund_week"
    assert told["values"] == ["₹10,000", "₹9,000", "₹1,000"] and not told["buttons"]


def test_without_an_approved_template_nothing_goes_outside_the_window(chat):  # noqa: F811
    payer, home = together(chat, language="en")
    payer.say("sent 10000 home")
    home.say("rice 9000")
    settle(chat, payer, wrote=SUNDAY - timedelta(days=3), spent_on=SUNDAY - timedelta(days=3))
    assert run(chat, payer, SUNDAY) == []
    with chat.pg() as session:
        fund = members.seat(session, payer.household()).fund
        assert fund.low_told_at is None and fund.week_told_at is None, "it can still go later"


def test_the_weekly_summary_and_its_biggest_category(chat):  # noqa: F811
    payer, home = together(chat, language="en", **TEMPLATES)
    payer.say("sent 50000 home")
    home.say("rice 6200")
    settle(chat, payer, wrote=SUNDAY, spent_on=SUNDAY - timedelta(days=2))
    (told,) = run(chat, payer, SUNDAY)
    assert told["text"] == (
        "🏠 Your Home Fund this week\nAdded: ₹50,000\nSpent: ₹6,200\nLeft: *₹43,800*\n"
        "Most on: Groceries"
    )
    assert run(chat, payer, SUNDAY + timedelta(hours=1)) == []
    assert run(chat, payer, SUNDAY + timedelta(days=1)) == [], "Monday is only for a missed Sunday"
    # The family hides its categories: the figures stay.
    with chat.pg() as session:
        members.seat(session, home.household()).me.shares_categories = False
        session.commit()
    settle(chat, payer, wrote=SUNDAY + timedelta(days=7))
    (told,) = run(chat, payer, SUNDAY + timedelta(days=7))
    assert "Most on" not in told["text"] and "Spent: ₹0" in told["text"]


def test_one_message_a_day_and_the_low_one_first(chat):  # noqa: F811
    payer, _, _ = low_fund(chat)
    settle(chat, payer, wrote=SUNDAY + timedelta(hours=3))
    first = run(chat, payer, SUNDAY)
    assert len(first) == 1 and "running low" in first[0]["text"]
    assert run(chat, payer, SUNDAY + timedelta(hours=1)) == []
    monday = run(chat, payer, SUNDAY + timedelta(days=1))
    assert len(monday) == 1 and "this week" in monday[0]["text"]
    with chat.pg() as session:
        rows = session.scalars(
            select(WhatsAppEveningSend)
            .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppEveningSend.binding_id)
            .where(WhatsAppBinding.user_id == payer.household(), WhatsAppEveningSend.kind != "x")
            .order_by(WhatsAppEveningSend.day)
        ).all()
        kinds = [row.kind for row in rows if row.kind != "fund_joined"]
        assert kinds == ["fund_low", "fund_week"]


def test_another_unasked_message_that_day_leaves_no_room(chat):  # noqa: F811
    payer, _, friday = low_fund(chat)
    with chat.pg() as session:
        binding = session.scalar(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == payer.household())
        )
        evening.claim(session, binding, friday.date(), "evening", "message")
        session.commit()
    assert run(chat, payer, friday) == []
    assert len(run(chat, payer, friday + timedelta(days=1))) == 1


def test_the_first_summary_waits_for_the_first_sunday_after_both_joined(chat):  # noqa: F811
    payer, home = together(chat, language="en", **TEMPLATES)
    home.say("rice 500")
    settle(chat, payer, wrote=SUNDAY, spent_on=SUNDAY, both=SUNDAY - timedelta(hours=5))
    assert run(chat, payer, SUNDAY) == [], "they joined today"
    settle(chat, payer, wrote=SUNDAY + timedelta(days=7), both=SUNDAY - timedelta(hours=5))
    assert len(run(chat, payer, SUNDAY + timedelta(days=7))) == 1


def test_a_silent_fund_gets_no_summary(chat):  # noqa: F811
    payer, _ = together(chat, language="en", **TEMPLATES)
    settle(chat, payer, wrote=SUNDAY)
    assert run(chat, payer, SUNDAY) == [], "nothing was ever added or spent"
    payer.say("sent 5000 home")
    settle(chat, payer, wrote=SUNDAY, spent_on=SUNDAY - timedelta(days=20))
    assert run(chat, payer, SUNDAY) == [], "nothing for two weeks"


@pytest.mark.parametrize("how", ["setting", "stop", "leave", "home leaves", "switch"])
def test_nothing_after_they_switch_it_off_stop_or_leave(chat, how):  # noqa: F811
    payer, home, friday = low_fund(chat)
    if how == "setting":
        with chat.pg() as session:
            fund = members.seat(session, payer.household()).fund
            fund.low_alerts = fund.weekly = False
            session.commit()
    elif how == "stop":
        back_to_now(chat, payer)
        payer.say("STOP")
    elif how == "switch":
        payer.settings = payer.settings.model_copy(update={"home_fund_enabled": False})
    else:
        leaver = payer if how == "leave" else home
        back_to_now(chat, payer)
        (ask,) = leaver.say("leave home fund")
        leaver.tap([ask], "fundclose")
    for day in (friday, SUNDAY, SUNDAY + timedelta(days=1)):
        assert run(chat, payer, day) == []


def test_a_paused_side_hears_nothing(chat, monkeypatch):  # noqa: F811
    payer, _, friday = low_fund(chat)
    monkeypatch.setattr(
        fund_notices.access,
        "for_payer",
        lambda *_args, **_kwargs: fund_notices.access.Access("paused"),
    )
    assert run(chat, payer, friday) == [] and run(chat, payer, SUNDAY) == []


def test_a_failed_send_is_tried_the_next_day_and_an_unsure_one_is_not(chat):  # noqa: F811
    payer, _, friday = low_fund(chat)

    class Down(FundMeta):
        def send_buttons(self, *_args, **_kwargs):
            raise MetaUnavailable

    class Unsure(FundMeta):
        def send_buttons(self, *_args, **_kwargs):
            raise SendUnknown

    assert run(chat, payer, friday, Down) == []
    assert run(chat, payer, friday + timedelta(hours=1)) == [], "one try a day"
    with chat.pg() as session:
        assert members.seat(session, payer.household()).fund.low_told_at is None
    settle(chat, payer, wrote=friday + timedelta(days=1))
    assert run(chat, payer, friday + timedelta(days=1), Unsure) == []
    with chat.pg() as session:
        assert members.seat(session, payer.household()).fund.low_told_at is not None
        assert session.scalar(select(Fund.id).where(Fund.low_told_at.is_not(None)))


def test_below_zero_and_how_long_it_lasts(chat):  # noqa: F811
    payer, home = together(chat, language="en", **TEMPLATES)
    payer.say("sent 10000 home")
    for spend in ("rice 3000", "fish 3000", "oil 2500"):
        home.say(spend)
    friday = SUNDAY - timedelta(days=2)
    settle(chat, payer, wrote=friday, spent_on=friday - timedelta(days=2))
    # ₹8,500 over the three days to Friday: ₹1,500 lasts less than a day more.
    (told,) = run(chat, payer, friday)
    assert "Left: *₹1,500*" in told["text"]
    assert fund_english.left_value(-120_000) == "₹0 (₹1,200 more spent)"
    assert fund_malayalam.left_value(-120_000) == "₹0 (₹1,200 കൂടുതൽ ചെലവായി)"
    assert start and phone_with and HOME


def test_logs_say_the_kind_and_the_outcome_only(chat, caplog):  # noqa: F811
    payer, _, friday = low_fund(chat)
    caplog.clear()  # after other tests, INFO may already be on while the two people join
    with caplog.at_level("INFO"):
        run(chat, payer, friday)
    lines = [record for record in caplog.records if record.getMessage() == "whatsapp.fund"]
    assert [(line.stage, line.outcome) for line in lines] == [("fund_low", "sent")]
    assert "1,000" not in caplog.text and ABROAD not in caplog.text
