"""An admin's view of a Home Fund (docs/home-fund-round/contract.md): who and what state, never a
figure; and the audited actions."""

import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from finboy.core.errors import AccessError
from finboy.db.models.admin import AdminEvent, AdminUser
from finboy.db.models.billing import BillingPayment, Subscription
from finboy.db.models.funds import Fund, FundMember
from finboy.db.models.ledger import Transaction
from finboy.db.models.visits import SignupVisit
from finboy.services.accounts.visits import REF_LETTERS
from finboy.services.admin import actions, funds, households
from finboy.services.billing import mandates
from finboy.services.funds import members, totals, views
from sqlalchemy import delete, select, update

from .test_fund_postgres import add
from .test_views_postgres import paying

pytestmark = pytest.mark.integration


@pytest.fixture
def desk(world, monkeypatch):
    """A fund with money in it, an admin, and a note of every AutoPay stopped."""
    payer, home = world.person("Arjun"), world.person("Amma")
    fund = world.fund(payer, home)
    add(world, payer, 54_321)
    world.spend(home, 9_876, fund=fund, merchant="Secret Clinic", category="health")
    stopped: list = []
    monkeypatch.setattr(mandates, "stop_fund", lambda _s, _c, user: stopped.append(user) or True)
    admin = AdminUser(id=uuid4(), email=f"{uuid4().hex}@example.test", password_hash="x")
    with world.pg() as session:
        session.add(admin)
        session.commit()
    yield world, payer, home, fund, actions.Actor(admin.id, None), stopped
    with world.pg() as session:
        session.execute(delete(AdminEvent).where(AdminEvent.admin_id == admin.id))
        session.execute(delete(AdminUser).where(AdminUser.id == admin.id))
        session.commit()


def test_the_panel_shows_people_and_state_and_never_a_figure(desk):
    world, payer, home, *_ = desk
    now = datetime.now(UTC)
    with world.pg() as session:
        for user, role in ((payer, "payer"), (home, "home")):
            shown = households.detail(session, paying(world), user, now)
            assert (shown.fund.role, len(shown.fund.people)) == (role, 2)
            assert {"fund_include", "fund_member_remove", "fund_close"} <= set(shown.actions)
            text = shown.model_dump_json()
            for hidden in ("5432100", "987600", "4444500", "54,321", "Secret", "health"):
                assert hidden not in text
        assert "pay_link" not in households.detail(session, paying(world), home, now).actions
        nobody = households.detail(session, paying(world), world.person("Rema"), now)
        assert nobody.home_fund_on and nobody.fund is None
        off = paying(world).model_copy(update={"home_fund_enabled": False})
        assert households.detail(session, off, payer, now).fund is None


@pytest.mark.parametrize("action,by", [("fund_close", "admin"), ("fund_member_remove", "home")])
def test_ending_a_fund_stops_its_autopay_and_is_audited(desk, action, by):
    world, payer, home, fund, actor, stopped = desk
    now = datetime.now(UTC)
    with world.pg() as session:
        actions.home_fund(session, paying(world), actor, home, action, now)
        assert members.seat(session, payer) is None and members.seat(session, home) is None
        assert funds.summary(session, paying(world), payer, now).closed_by == by
        assert stopped == [payer]
        assert (
            len(
                session.scalars(
                    select(AdminEvent).where(AdminEvent.admin_id == actor.admin_id)
                ).all()
            )
            == 1
        )
        with pytest.raises(AccessError):
            actions.home_fund(session, paying(world), actor, home, action, now)


def test_including_a_fund_stops_autopay_first(desk):
    world, payer, _home, _fund, actor, stopped = desk
    now = datetime.now(UTC)
    with world.pg() as session:
        actions.home_fund(session, paying(world), actor, payer, "fund_include", now)
        assert stopped == [payer] and funds.summary(session, paying(world), payer, now).free
        actions.home_fund(session, paying(world), actor, payer, "fund_exclude", now)
        assert not funds.summary(session, paying(world), payer, now).free
        assert funds.growth(session, now.replace(year=now.year - 1), now).joined >= 1


def test_growth_counts_match_the_funds(world):
    """Four funds in known states, as the difference they make to the counts."""
    now = datetime.now(UTC)
    since = now - timedelta(days=90)
    with world.pg() as session:
        before = funds.growth(session, since, now)
    # Together for five weeks, still logging, paid for, and joined through an invitation.
    payer, home = world.person("Arjun"), world.person("Amma")
    with world.pg() as session:
        seat = members.start(session, home, "home", "chat")
        found = members.invite(session, world.settings, seat, "ml")
        members.join(session, found.id, payer)
        old = seat.fund.id
        early = now - timedelta(days=35)
        session.execute(update(Fund).where(Fund.id == old).values(created_at=early))
        session.execute(update(FundMember).where(FundMember.fund_id == old).values(joined_at=early))
        session.add(Subscription(user_id=payer, product="home_fund", renewal="off"))
        session.add(
            BillingPayment(
                id=uuid4(),
                user_id=payer,
                txnid=uuid4().hex,
                kind="renewal",
                started_via="worker",
                status="paid",
                amount_minor=29_900,
            )
        )
        session.commit()
    world.spend(home, 120, fund=old)
    # Together just as long, and silent since the first day.
    quiet_payer, quiet_home = world.person("Biju"), world.person("Rema")
    quiet = world.fund(quiet_payer, quiet_home)
    first = world.spend(quiet_home, 80, fund=quiet)
    with world.pg() as session:
        session.execute(update(Fund).where(Fund.id == quiet).values(created_at=early))
        session.execute(
            update(FundMember).where(FundMember.fund_id == quiet).values(joined_at=early)
        )
        session.execute(update(Transaction).where(Transaction.id == first).values(created_at=early))
        session.commit()
    # Started from the website this week; nobody has joined yet.
    alone = world.person("Chandran")
    with world.pg() as session:
        members.start(session, alone, "payer", "page")
        session.add(
            SignupVisit(
                id=uuid4(),
                ref=(ref := "".join(secrets.choice(REF_LETTERS) for _ in range(6))),
                landing="/ml/home-fund",
                language="ml",
                browser="other",
                platform="android",
                tapped_at=now,
            )
        )
        session.commit()
    try:
        with world.pg() as session:
            after = funds.growth(session, since, now)
    finally:
        with world.pg() as session:
            session.execute(delete(SignupVisit).where(SignupVisit.ref == ref))
            session.commit()
    grew = {
        name: getattr(after, name) - getattr(before, name)
        for name in type(after).model_fields
        if name != "payers_from"
    }
    assert grew == {
        "page_opened": 1,
        "page_tapped": 1,
        "started": 3,
        "joined": 2,
        "four_weeks_over": 2,
        "still_logging": 1,
        "set_up": 1,
        "paid": 1,
    }
    came = {key: after.payers_from[key] - before.payers_from[key] for key in after.payers_from}
    assert came == {"page": 1, "chat": 1, "offer": 0, "invitation": 1}


@pytest.mark.parametrize("who", ["payer", "home"])
def test_suspending_one_household_leaves_the_other_working(desk, who, monkeypatch):
    world, payer, home, fund, actor, _stopped = desk
    now = datetime.now(UTC)
    settings = paying(world)
    with world.pg() as session:
        actions.suspend(session, settings, actor, payer if who == "payer" else home, now)
        other = members.seat(session, home if who == "payer" else payer)
        assert other is not None and other.other is not None
        seen = views.look(session, settings, other)
        assert seen.balance is not None and seen.balance.left_minor == (54_321 - 9_876) * 100
    if who == "payer":
        world.spend(home, 100, fund=fund)
        with world.pg() as session:
            assert totals.balance(session, fund).left_minor == (54_321 - 9_976) * 100
