"""The Home Fund's rules on real PostgreSQL (docs/home-fund-round/contract.md): who can join, what
counts, and what each kind of record does to the balance. Synthetic people and amounts."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.funds import Fund, FundInvite, FundMember, FundTopup
from finboy.db.models.ledger import Transaction
from finboy.services.accounts import households
from finboy.services.funds import entries, members, topups, totals
from finboy.services.ledger.reconcile import merge_transactions
from finboy.services.money.engine import PeriodSpec, money_summary
from finboy.services.ux.decisions import DecisionRequest, decide, undo_decision
from finboy.services.ux.state import data_version
from finboy.services.whatsapp import capture
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import select

pytestmark = pytest.mark.integration


def balance(world, fund):
    with world.pg() as session:
        return totals.balance(session, fund)


def add(world, user, rupees, *, day=None, **extra):
    with world.pg() as session:
        seat = members.seat(session, user)
        found = topups.add(session, seat, rupees * 100, day or today_ist(), **extra)
        session.commit()
        return found


# --- Money in and money out ---------------------------------------------------------------------


def test_fifty_thousand_sent_and_spent_is_fifty_thousand_spent_and_nothing_left(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 50_000)
    world.spend(home, 30_000, fund=fund, category="rent")
    world.spend(home, 20_000, fund=fund, category="groceries")
    found = balance(world, fund)
    assert (found.added_minor, found.spent_minor, found.left_minor) == (5_000_000, 5_000_000, 0)
    with world.pg() as session:
        month = totals.period(session, fund, home, PeriodSpec())
        assert (month.added_minor, month.spent_minor) == (5_000_000, 5_000_000)
        assert [(c.category, c.amount_minor) for c in month.categories] == [
            ("rent", 3_000_000),
            ("groceries", 2_000_000),
        ]
        # The payer's own records say nothing about it: the transfer is not their spending.
        assert (
            money_summary(session, user_id=payer, period=PeriodSpec()).confirmed_outflows_minor == 0
        )


def test_the_balance_agrees_with_the_money_engine_for_every_kind_of_record(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 10_000)
    world.spend(home, 1_000, fund=fund)
    world.spend(home, 300, fund=fund, direction="in", kind="refund")  # given back
    world.spend(home, 700, fund=fund, status="needs_review")  # not counted yet
    world.spend(home, 800, fund=fund, status="rejected")  # undone
    world.spend(home, 900, fund=fund, kind="transfer", category="transfer")  # own account
    world.spend(home, 5_000, fund=None, category="shopping")  # private
    world.spend(home, 2_000, fund=None, direction="in", kind="income_other")  # own income
    found = balance(world, fund)
    assert (found.spent_minor, found.left_minor) == (70_000, 930_000)
    with world.pg() as session:
        engine = money_summary(session, user_id=home, period=PeriodSpec(), fund_id=fund)
        assert engine.confirmed_outflows_minor == found.spent_minor
        # The home's own diary still holds everything it did before the fund.
        whole = money_summary(session, user_id=home, period=PeriodSpec())
        assert whole.confirmed_outflows_minor == 70_000 + 500_000
        assert whole.tracked_income_minor == 200_000


def test_what_is_left_carries_over_and_can_go_below_zero(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    today = today_ist()
    before = today.replace(day=1) - timedelta(days=5)
    add(world, payer, 5_000, day=before)
    world.spend(home, 2_000, fund=fund, day=before)
    assert balance(world, fund).left_minor == 300_000
    world.spend(home, 4_200, fund=fund)
    assert balance(world, fund).left_minor == -120_000
    with world.pg() as session:
        months = totals.months(session, fund, 6, today)
        assert len(months) == 6 and months[-1].start == today.replace(day=1)
        assert (months[-2].added_minor, months[-2].spent_minor) == (500_000, 200_000)
        assert (months[-1].added_minor, months[-1].spent_minor) == (0, 420_000)


def test_the_same_rupees_from_both_people_wait_for_an_answer(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    first = add(world, payer, 46_000)
    assert first.twin is None
    second = add(world, home, 46_000, day=today_ist() - timedelta(days=2))
    assert second.twin.id == first.topup.id and second.topup.status == "asked"
    assert balance(world, fund).added_minor == 4_600_000, "counted once while FinBoy asks"
    with world.pg() as session:
        seat = members.seat(session, home)
        topups.same_money(session, seat, topups.get(session, fund, second.topup.id))
        session.commit()
    assert balance(world, fund).added_minor == 4_600_000
    third = add(world, home, 46_000)
    with world.pg() as session:
        seat = members.seat(session, home)
        topups.keep_both(session, seat, topups.get(session, fund, third.topup.id))
        session.commit()
    assert balance(world, fund).added_minor == 9_200_000


def test_other_rupees_or_another_week_are_not_asked_about(world):
    payer, home = world.person(), world.person()
    world.fund(payer, home)
    add(world, payer, 46_000, day=today_ist() - timedelta(days=10))
    assert add(world, home, 46_000).twin is None
    assert add(world, home, 45_000).twin is None
    assert add(world, home, 45_000).twin is None, "a person's own second transfer isn't a twin"


def test_a_statement_row_for_money_already_added_is_never_spending(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 50_000)
    sent = world.spend(payer, 50_000, fund=None, category="other", merchant="AMMA K")
    shop = world.spend(payer, 50_000, fund=None, category="shopping", merchant="Big Shop")
    received = world.spend(
        home, 50_000, fund=None, category="other_income", direction="in", kind="income_other"
    )
    with world.pg() as session:
        assert topups.settle(session, payer) == 1
        assert topups.settle(session, home) == 1
        assert topups.settle(session, payer) == 0, "one transfer explains one payment"
        session.commit()
        kinds = {
            row.id: row.kind
            for row in session.scalars(
                select(Transaction).where(Transaction.user_id.in_([payer, home]))
            )
        }
        assert (kinds[sent], kinds[received]) == ("transfer", "transfer")
        assert kinds[shop] == "purchase", "a shop is a shop, whatever the amount"
        assert (
            money_summary(session, user_id=payer, period=PeriodSpec()).confirmed_outflows_minor
            == 5_000_000
        )
        assert money_summary(session, user_id=home, period=PeriodSpec()).tracked_income_minor == 0
    assert balance(world, fund).added_minor == 5_000_000


def test_running_low_and_how_long_it_lasts(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    today = today_ist()
    with world.pg() as session:
        assert totals.automatic_low(session, fund) is None
    add(world, payer, 20_000, day=today - timedelta(days=9))
    with world.pg() as session:
        assert totals.automatic_low(session, fund) == 400_000, "a fifth of what was added"
        assert totals.days_left(session, fund, 2_000_000, today) is None, "nothing spent yet"
    for back in (9, 5, 0):
        world.spend(home, 1_000, fund=fund, day=today - timedelta(days=back))
    with world.pg() as session:
        # ₹3,000 in ten days: ₹17,000 lasts about 56 more.
        assert totals.days_left(session, fund, 1_700_000, today) == 56
        assert totals.days_left(session, fund, -100, today) is None
    add(world, payer, 1_00_000)
    with world.pg() as session:
        assert totals.automatic_low(session, fund) == totals.LOW_AT_MOST


# --- Invitations --------------------------------------------------------------------------------


def invited(world, user, role="payer", language="en"):
    with world.pg() as session:
        seat = members.seat(session, user) or members.start(session, user, role, "chat")
        found = members.invite(session, world.settings, seat, language)
        session.commit()
        return found


def state_of(world, code, user):
    with world.pg() as session:
        return members.find(session, world.settings, code, user).state


def test_an_invitation_works_once(world):
    payer, home, stranger = world.person(), world.person(), world.person()
    invitation = invited(world, payer)
    assert members.read_code(f"Join Home Fund {invitation.code.lower()}") == invitation.code
    assert state_of(world, invitation.code, home) == "open"
    assert state_of(world, invitation.code, payer) == "own"
    assert state_of(world, "AAAAA-AAAAA", home) == "gone"
    with world.pg() as session:
        members.join(session, invitation.id, home)
        session.commit()
    assert state_of(world, invitation.code, stranger) == "gone"
    with world.pg() as session, pytest.raises(members.FundError):
        members.join(session, invitation.id, stranger)
    with world.pg() as session:
        assert members.seat(session, stranger) is None
        stored = session.get(FundInvite, invitation.id)
        assert stored.code_digest != invitation.code and invitation.code not in stored.code_digest


def test_an_expired_or_cancelled_invitation_connects_nobody(world):
    payer, home = world.person(), world.person()
    invitation = invited(world, payer)
    with world.pg() as session:
        session.get(FundInvite, invitation.id).expires_at = datetime.now(UTC) - timedelta(hours=1)
        session.commit()
    assert state_of(world, invitation.code, home) == "gone"
    another = invited(world, payer)
    with world.pg() as session:
        members.cancel_invites(session, members.seat(session, payer).fund.id)
        session.commit()
    assert state_of(world, another.code, home) == "gone"


def test_two_people_cannot_take_one_place_at_the_same_moment(world):
    payer, first, second = world.person(), world.person(), world.person()
    invitation = invited(world, payer)

    def take(user):
        with world.pg() as session:
            try:
                members.join(session, invitation.id, user)
                session.commit()
                return True
            except members.FundError:
                return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(take, [first, second])) == [False, True]
    with world.pg() as session:
        fund = members.seat(session, payer).fund
        homes = select(FundMember).where(FundMember.fund_id == fund.id, FundMember.role == "home")
        assert len(session.scalars(homes).all()) == 1


def test_an_older_invitation_still_works_until_one_is_used(world):
    payer, home, late = world.person(), world.person(), world.person()
    codes = [invited(world, payer) for _ in range(members.OPEN_INVITES + 1)]
    assert state_of(world, codes[0].code, home) == "gone", "only the newest few stay open"
    assert state_of(world, codes[1].code, home) == "open"
    with world.pg() as session:
        members.join(session, codes[1].id, home)
        session.commit()
    assert state_of(world, codes[-1].code, late) == "gone"


def test_one_open_fund_per_person(world):
    payer, home, other = world.person(), world.person(), world.person()
    world.fund(payer, home)
    with world.pg() as session, pytest.raises(members.FundError):
        members.start(session, home, "payer", "chat")
    invitation = invited(world, other)
    assert state_of(world, invitation.code, home) == "in_a_fund"


def test_the_home_can_start_it_and_invite_the_payer(world):
    home, payer = world.person("Amma"), world.person()
    invitation = invited(world, home, role="home", language="ml")
    with world.pg() as session:
        seat = members.join(session, invitation.id, payer)
        assert seat.role == "payer" and seat.home.user_id == home
        assert members.shown_name(session, seat.home) == "Amma"


# --- Leaving ------------------------------------------------------------------------------------


@pytest.mark.parametrize("by", ["payer", "home"])
def test_after_either_person_leaves_nobody_is_in_it(world, by):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    entry = world.spend(home, 500, fund=fund)
    waiting = None
    with world.pg() as session:
        assert members.close(session, fund, by) and not members.close(session, fund, by)
        session.commit()
        assert members.seat(session, payer) is None and members.seat(session, home) is None
        assert session.get(Transaction, entry) is not None, "the home keeps its diary"
        told, leaver = (home, payer) if by == "payer" else (payer, home)
        month = timedelta(days=30)
        assert members.last_closed(session, told, month).id == fund
        assert members.last_closed(session, leaver, month) is waiting
        # Both are free to start another.
        members.start(session, payer, "payer", "chat")
        session.rollback()


def test_erasing_either_account_ends_the_fund_and_keeps_nothing_of_it(world):
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 1_000)
    entry = world.spend(home, 100, fund=fund)
    with world.pg() as session:
        households.erase_household(session, payer)
        session.commit()
        assert members.seat(session, home) is None
        assert session.get(Transaction, entry) is not None
        assert session.scalars(select(FundMember).where(FundMember.user_id == payer)).all() == []
    payer2 = world.person()
    again = world.fund(payer2, home)
    add(world, payer2, 2_000)
    with world.pg() as session:
        households.erase_household(session, home)
        session.commit()
        assert session.get(Transaction, entry) is None
        assert members.seat(session, payer2) is None
        assert session.scalars(select(FundTopup).where(FundTopup.fund_id == again)).all() == []
        left = session.get(Fund, again)
        assert left.closed_by == "home"


# --- The home's entries ---------------------------------------------------------------------------


def record(world, user, rupees, *, private=False, kind="spent"):
    entry = Statement(kind, rupees * 100, "Corner shop", "unknown", today_ist(), "groceries")
    with world.pg() as session:
        engine = session.get_bind()
    return capture.record_entry(
        engine,
        world.settings,
        user_id=user,
        entry_id=uuid4().hex,
        entry=entry,
        received_at=datetime.now(UTC),
        private=private,
    )


def fund_of(world, entry):
    with world.pg() as session:
        return session.get(Transaction, entry).fund_id


def test_a_new_entry_goes_into_the_fund_only_for_the_person_at_home(world):
    payer, home, stranger = world.person(), world.person(), world.person()
    fund = world.fund(payer, home)
    assert fund_of(world, record(world, home, 500).transaction_id) == fund
    assert fund_of(world, record(world, home, 600, private=True).transaction_id) is None
    assert fund_of(world, record(world, home, 700, kind="received").transaction_id) is None
    assert fund_of(world, record(world, payer, 800).transaction_id) is None
    assert fund_of(world, record(world, stranger, 900).transaction_id) is None
    off = world.settings.model_copy(update={"home_fund_enabled": False})
    world.settings, on = off, world.settings
    assert fund_of(world, record(world, home, 550).transaction_id) is None
    world.settings = on


def test_private_and_back_is_the_homes_own_choice(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 1_000)
    entry = world.spend(home, 400, fund=fund)
    with world.pg() as session:
        seat = members.seat(session, home)
        entries.set_private(session, seat, entries.mine(session, seat, entry), True)
        session.commit()
        assert totals.balance(session, fund).left_minor == 100_000
        entries.set_private(session, seat, entries.mine(session, seat, entry), False)
        session.commit()
        assert totals.balance(session, fund).left_minor == 60_000
        theirs = members.seat(session, payer)
        assert entries.mine(session, theirs, entry) is None, "the payer can't touch it"


def test_merging_a_statement_row_keeps_the_payment_in_the_fund(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    typed = world.spend(home, 640, fund=fund)
    imported = world.spend(home, 640, fund=None, merchant="CORNER SHOP LTD")
    with world.pg() as session:
        merge_transactions(session, user_id=home, keep_id=imported, merge_id=typed)
        session.commit()
        assert session.get(Transaction, imported).fund_id == fund
        assert totals.balance(session, fund).spent_minor == 64_000
    # One the home made private stays private, whatever it is merged with.
    typed, private = world.spend(home, 250, fund=fund), world.spend(home, 250, fund=fund)
    with world.pg() as session:
        seat = members.seat(session, home)
        entries.set_private(session, seat, entries.mine(session, seat, private), True)
        merge_transactions(session, user_id=home, keep_id=private, merge_id=typed)
        session.commit()
        assert session.get(Transaction, private).fund_id is None


def test_undo_and_put_back_move_the_balance(world):
    payer, home = world.person(), world.person()
    fund = world.fund(payer, home)
    add(world, payer, 1_000)
    entry = world.spend(home, 300, fund=fund)
    with world.pg() as session:
        done = decide(
            session,
            user_id=home,
            transaction_id=entry,
            request=DecisionRequest(action="reject", expected_version=data_version(session, home)),
        )
        assert totals.balance(session, fund).left_minor == 100_000
        undo_decision(
            session,
            user_id=home,
            transaction_id=entry,
            decision_id=done.decision_id,
            expected_version=done.data_version,
        )
        assert totals.balance(session, fund).left_minor == 70_000
