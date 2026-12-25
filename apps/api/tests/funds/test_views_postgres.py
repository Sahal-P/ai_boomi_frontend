"""What the payer can and can't see (docs/home-fund-round/contract.md): the chat, the page, the
file and Ask all read `views.look`, so these tests hold for all of them."""

import re
from datetime import UTC, date, datetime, timedelta

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.funds import access, entries, members, topups, views
from finboy.services.money.engine import PeriodSpec

from .test_fund_postgres import add

pytestmark = pytest.mark.integration


def look(world, user, settings=None, **extra):
    with world.pg() as session:
        seat = members.seat(session, user)
        return views.look(session, settings or world.settings, seat, **extra) if seat else None


def share(world, home, **changes):
    with world.pg() as session:
        me = members.seat(session, home).me
        for name, value in changes.items():
            setattr(me, name, value)
        session.commit()


def test_both_people_see_the_same_figures(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 50_000)
    world.spend(home, 30_000, fund=fund, category="rent")
    world.spend(home, 20_000, fund=fund)
    theirs, ours = look(world, payer), look(world, home)
    assert theirs.balance == ours.balance and theirs.months == ours.months
    assert (theirs.balance.spent_minor, theirs.balance.left_minor) == (5_000_000, 0)
    assert (theirs.period.added_minor, theirs.period.spent_minor) == (5_000_000, 5_000_000)
    assert [item.category for item in theirs.period.categories] == ["rent", "groceries"]
    assert (theirs.other_name, ours.other_name) == ("Amma", "Arjun")
    assert theirs.low.low and theirs.low.limit_minor == 1_000_000
    assert theirs.topups[0].mine and not ours.topups[0].mine


def test_a_private_entry_reaches_nothing_the_payer_can_open(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    share(world, home, shares_entries=True)
    add(world, payer, 1_000)
    world.spend(home, 200, fund=fund, merchant="Corner shop")
    secret = world.spend(home, 777, fund=None, merchant="Secret Clinic", category="health")
    undone = world.spend(home, 888, fund=fund, merchant="Undone Store", status="rejected")
    unsure = world.spend(home, 999, fund=fund, merchant="Unsure Store", status="needs_review")
    seen = look(world, payer)
    assert [entry.payee for entry in seen.entries] == ["Corner shop"]
    text = seen.model_dump_json()
    for hidden in ("Secret", "77700", "health", "Undone", "Unsure", "88800", "99900"):
        assert hidden not in text
    for entry in (secret, undone, unsure):
        assert str(entry) not in text
    # Not even an entry's own id: the payer has nothing to ask another route for.
    assert "id" not in seen.entries[0].model_dump()


def test_a_refund_does_not_name_the_private_purchase_it_belongs_to(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 1_000)
    bought = world.spend(home, 500, fund=None, category="health")
    back = world.spend(home, 100, fund=fund, direction="in", kind="refund", category="other")
    with world.pg() as session:
        session.get(Transaction, back).linked_transaction_id = bought
        session.commit()
    assert [item.category for item in look(world, payer).period.categories] == ["other"]


def test_category_totals_and_entries_follow_what_the_home_shares(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 1_000)
    world.spend(home, 300, fund=fund, category="health")
    seen = look(world, payer)
    assert seen.period.categories and seen.entries is None, "entries are off to start with"
    share(world, home, shares_categories=False)
    seen = look(world, payer)
    assert seen.period.categories is None and "health" not in seen.model_dump_json()
    assert seen.period.spent_minor == 30_000, "the totals stay"
    assert look(world, home).period.categories, "the home still sees its own"
    share(world, home, shares_entries=True)
    assert len(look(world, payer).entries) == 1
    with world.pg() as session:
        seat = members.seat(session, payer)
        assert views.week(session, seat, today_ist()).biggest is None


def test_the_payer_sees_nothing_after_either_person_leaves(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    world.spend(home, 300, fund=fund)
    assert look(world, payer) is not None
    with world.pg() as session:
        members.close(session, fund, "home")
        session.commit()
    assert look(world, payer) is None and look(world, home) is None


def paying(world, **changes):
    """Billing on, as in production."""
    return world.settings.model_copy(update={"billing_enabled": True, **changes})


def test_the_payers_side_pauses_after_five_entries_and_the_home_never_knows(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 5_000)
    add(world, home, 700)
    settings = paying(world)
    for made in range(1, access.FREE_ENTRIES + 1):
        world.spend(home, 100, fund=fund)
        seen = look(world, payer, settings)
        assert seen.plan.state == "preview" and seen.balance is not None
        assert seen.plan.start_due == (made >= access.CARD_AFTER)
    world.spend(home, 100, fund=fund)
    assert look(world, payer, settings).plan.state == "preview", "until the first weekly summary"
    with world.pg() as session:
        members.seat(session, payer).fund.week_told_at = datetime.now(UTC)
        session.commit()
    paused = look(world, payer, settings)
    assert paused.paused and paused.plan.state == "paused"
    assert paused.balance is None and paused.period is None and paused.months == []
    assert [item.amount_minor for item in paused.topups] == [500_000], "only what they added"
    ours = look(world, home, settings)
    assert ours.balance.left_minor == 510_000 and ours.plan is None and ours.messages is None
    # Without the random IDs, where any three digits can turn up.
    text = re.sub(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", "", ours.model_dump_json())
    assert not any(word in text for word in ("trial", 'paused":true', "preview", "299"))


def test_the_free_look_also_ends_when_no_weekly_summary_could_be_sent(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    for _ in range(access.FREE_ENTRIES + 1):
        world.spend(home, 100, fund=fund)
    settings, now = paying(world), datetime.now(UTC)
    with world.pg() as session:
        seat = members.seat(session, payer)
        assert access.for_payer(session, settings, seat, now).open
        assert not access.for_payer(session, settings, seat, now + access.FIRST_WEEK).open


def test_a_fund_an_admin_included_never_pauses(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    for _ in range(access.FREE_ENTRIES + 3):
        world.spend(home, 100, fund=fund)
    with world.pg() as session:
        members.seat(session, payer).fund.week_told_at = datetime.now(UTC)
        members.seat(session, payer).fund.free = True
        session.commit()
    assert look(world, payer, paying(world)).plan.state == "included"


def test_before_anyone_joins_or_anything_is_added(world):
    payer = world.person("Arjun")
    with world.pg() as session:
        seat = members.start(session, payer, "payer", "chat")
        members.invite(session, world.settings, seat, "ml")
        session.commit()
    seen = look(world, payer)
    assert not seen.joined and seen.invite is not None and not seen.balance.known
    assert seen.other_name is None and seen.days_left is None and seen.low.limit_minor is None


def test_the_payers_own_limit_and_another_month(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 50_000)
    before = today_ist().replace(day=1) - timedelta(days=1)
    world.spend(home, 400, fund=fund, day=before)
    with world.pg() as session:
        members.seat(session, payer).fund.low_minor = 4_970_000
        session.commit()
    seen = look(world, payer)
    assert seen.low.low and not seen.low.automatic and seen.low.limit_minor == 4_970_000
    spec = PeriodSpec(kind="month", year=before.year, month=before.month)
    assert look(world, payer, spec=spec).period.spent_minor == 40_000
    assert look(world, payer).period.spent_minor == 0


def test_the_payer_cannot_change_the_homes_entries(world):
    payer, home, other = world.person(), world.person(), world.person()
    fund = world.fund(payer, home)
    entry = world.spend(home, 100, fund=fund)
    with world.pg() as session:
        assert entries.mine(session, members.seat(session, payer), entry) is None
        added = topups.add(session, members.seat(session, payer), 1_000, today_ist())
        stranger = members.start(session, other, "payer", "chat")
        assert topups.get(session, stranger.fund.id, added.topup.id) is None
        session.rollback()


def test_the_payer_gets_whole_months_until_the_home_shares_entries(world):
    """One day's total is often one purchase, so no period may be shorter than its month."""
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 10_000)
    today = date(2026, 12, 20)
    world.spend(home, 850, fund=fund, day=date(2026, 12, 3))
    world.spend(home, 400, fund=fund, day=date(2026, 12, 9))
    one_day = PeriodSpec(kind="range", start_date=date(2026, 12, 3), end_date=date(2026, 12, 3))
    settings = paying(world)

    def spent(person):
        with world.pg() as session:
            seat = members.seat(session, person)
            during = views.look(session, settings, seat, one_day, today=today).period
            return during.start, during.end, during.spent_minor

    month = (date(2026, 12, 1), date(2026, 12, 31), 1_250_00)
    day = (date(2026, 12, 3), date(2026, 12, 3), 850_00)
    assert spent(payer) == month
    assert spent(home) == day, "it is their own"
    share(world, home, shares_entries=True)
    assert spent(payer) == day
