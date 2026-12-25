"""An admin's view of a Home Fund (docs/home-fund-round/contract.md): who and what state, never a
figure; and the audited actions."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from finboy.core.errors import AccessError
from finboy.db.models.admin import AdminEvent, AdminUser
from finboy.services.admin import actions, funds, households
from finboy.services.billing import mandates
from finboy.services.funds import members
from sqlalchemy import delete, select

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
