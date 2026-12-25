"""Paying for a Home Fund (docs/home-fund-round/contract.md): the payer pays, once, and the family
never sees a price. Razorpay is a fake that keeps its own subscriptions."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from billing.support import ENCRYPTION_KEY, GATEWAY, PLAN
from fastapi.testclient import TestClient
from finboy.core.errors import AccessError
from finboy.db.models.billing import BillingPayment, RazorpayEnrollment, Subscription
from finboy.db.models.core import User
from finboy.db.models.ledger import Transaction
from finboy.main import create_app
from finboy.services.billing import (
    checkout,
    links,
    mandates,
    plans,
    razorpay,
    renewals,
    trial,
    views,
)
from finboy.services.funds import access, members, totals
from pydantic import SecretStr
from sqlalchemy import select

from .test_fund_postgres import add

pytestmark = pytest.mark.integration

MONTHLY, YEARLY = "plan_fundmonthly", "plan_fundyearly"
PRICES = {
    PLAN: (9_900, "monthly", 60),
    MONTHLY: (29_900, "monthly", 60),
    YEARLY: (299_900, "yearly", 10),
}


@dataclass
class Sub:
    plan: str
    start: int | None
    expires: int
    status: str = "created"
    invoices: list[razorpay.Invoice] = field(default_factory=list)


class Bank:
    """Razorpay, with every subscription it was asked to make."""

    subs: dict[str, Sub] = {}
    down: set[str] = set()  # "cancel": it answers, but can't cancel; "all": it doesn't answer

    def __init__(self, _settings):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def require_plan(self, plan, amount, period):
        assert PRICES[plan][:2] == (amount, period)

    def create(self, plan, start, expires, cycles):
        assert cycles == PRICES[plan][2] and (start is None or expires <= start)
        sub_id = f"sub_fund{len(self.subs)}"
        self.subs[sub_id] = Sub(plan, start, expires)
        return self.subscription(sub_id)

    def subscription(self, sub_id):
        if "all" in self.down:
            raise razorpay.Unavailable
        sub = self.subs[sub_id]
        return razorpay.SubscriptionState(
            id=sub_id,
            plan_id=sub.plan,
            status=sub.status,
            quantity=1,
            start_at=sub.start,
            charge_at=sub.start,
            expire_by=sub.expires,
        )

    def cancel(self, sub_id):
        if self.down:
            raise razorpay.Unavailable
        self.subs[sub_id].status = "cancelled"
        return self.subscription(sub_id)

    def invoices(self, sub_id):
        return self.subs[sub_id].invoices

    def payment(self, payment_id):
        for sub in self.subs.values():
            for invoice in sub.invoices:
                if invoice.payment_id == payment_id:
                    return razorpay.Payment(
                        id=payment_id,
                        invoice_id=invoice.id,
                        status="captured",
                        amount=invoice.amount_paid,
                        currency="INR",
                        method="upi",
                    )
        raise razorpay.Unavailable


@pytest.fixture(autouse=True)
def bank(monkeypatch):
    Bank.subs, Bank.down = {}, set()
    monkeypatch.setattr(razorpay, "Client", Bank)
    return Bank


@pytest.fixture
def selling(world):
    """The fund world with Razorpay set up, as production will have it."""
    secrets = {"razorpay_key_secret", "razorpay_webhook_secret"}
    world.settings = world.settings.model_copy(
        update={
            "billing_enabled": True,
            "billing_checkout_enabled": True,
            "billing_owner_included": False,
            "billing_launch_date": None,
            "token_encryption_key": SecretStr(ENCRYPTION_KEY),
            "razorpay_fund_plan_id": MONTHLY,
            "razorpay_fund_year_plan_id": YEARLY,
            **{k: SecretStr(v) if k in secrets else v for k, v in GATEWAY.items()},
        }
    )
    return world


@pytest.fixture
def pair(selling):
    """Two people sharing a fund, both long past FinBoy's own trial."""
    payer = selling.person("Arjun", days_ago=60)
    home = selling.person("Amma", days_ago=60)
    return selling, payer, home, selling.fund(payer, home)


def offer(world, user):
    with world.pg() as session:
        return views.fund_offer(session, world.settings, user)


def begin(world, user, product="fund_month", token=None):
    token = token or offer(world, user).token
    with world.pg() as session:
        return checkout.start_fund(
            session, world.settings, user, product=product, offer=token, via="link"
        )


def job(world, now=None):
    with world.pg() as session:
        return renewals.run(session, world.settings, Bank(world.settings))


def settle(world, enrollment, status="authenticated", now=None):
    """Razorpay's side moves on, and FinBoy hears of it."""
    Bank.subs[enrollment.subscription_id].status = status
    with world.pg() as session:
        row = session.get(RazorpayEnrollment, enrollment.id)
        checkout.reconcile(
            session, Bank(None), row, now or datetime.now(UTC), settings=world.settings
        )
        session.commit()


def paid(enrollment, start: datetime, end: datetime, amount: int, number: int = 1):
    Bank.subs[enrollment.subscription_id].invoices.append(
        razorpay.Invoice(
            id=f"inv_{enrollment.subscription_id[4:]}{number}",
            payment_id=f"pay_{enrollment.subscription_id[4:]}{number}",
            status="paid",
            currency="INR",
            amount=amount,
            amount_paid=amount,
            billing_start=int(start.timestamp()),
            billing_end=int(end.timestamp()),
        )
    )


def plan_of(world, user, now=None):
    with world.pg() as session:
        return plans.plan_for(session, world.settings, user, now)


def state_of(world, payer, now=None):
    with world.pg() as session:
        seat = members.seat(session, payer)
        return access.for_payer(session, world.settings, seat, now).state


def premium_autopay(world, user, *, paid_days: int):
    """Someone already on ₹99 by AutoPay, paid until `paid_days` from now."""
    with world.pg() as session:
        old = checkout.start(session, world.settings, user, via="web")
    now = datetime.now(UTC)
    paid(old, now - timedelta(days=30 - paid_days), now + timedelta(days=paid_days), 9_900)
    settle(world, old, "active")
    return old


# --- Starting -----------------------------------------------------------------------------------


@pytest.mark.parametrize("product,plan_id", [("fund_month", MONTHLY), ("fund_year", YEARLY)])
def test_thirty_free_days_then_the_price_they_were_shown(pair, product, plan_id):
    world, payer, home, _ = pair
    shown = offer(world, payer)
    assert shown.free_month and (shown.month_minor, shown.year_minor) == (29_900, 299_900)
    assert shown.first_charge_at == shown.expires_at + timedelta(days=30)
    enrollment = begin(world, payer, product, shown.token)
    assert Bank.subs[enrollment.subscription_id].plan == plan_id
    assert enrollment.first_charge_at == shown.first_charge_at
    assert state_of(world, payer) == "preview", "nothing changes until Razorpay confirms"
    settle(world, enrollment)
    assert state_of(world, payer) == "trial"
    theirs, ours = plan_of(world, payer), plan_of(world, home)
    assert theirs.product == "home_fund" and theirs.trial_ends_at == shown.first_charge_at
    assert ours.state == "included" and ours.premium and ours.at_home
    assert offer(world, payer) is None

    # The first payment, at the plan's own price and for its own period.
    start = shown.first_charge_at
    end = start + timedelta(days=365 if product == "fund_year" else 30)
    paid(enrollment, start, end, plans.PRODUCTS[product].price_minor)
    settle(world, enrollment, "active", start)
    later = end - timedelta(days=1)
    assert state_of(world, payer, later) == "active" and plan_of(world, home, later).premium
    with world.pg() as session:
        (row,) = session.scalars(select(BillingPayment).where(BillingPayment.user_id == payer))
        assert row.amount_minor == plans.PRODUCTS[product].price_minor
        view = views.plan_view(session, world.settings, payer, later)
        assert (view.product, view.price_minor) == ("home_fund", row.amount_minor)
        assert view.period == ("year" if product == "fund_year" else "month")


def test_the_wrong_amount_is_never_taken_as_a_payment(pair):
    world, payer, _, _ = pair
    enrollment = begin(world, payer, "fund_year")
    settle(world, enrollment)
    start = enrollment.first_charge_at
    paid(enrollment, start, start + timedelta(days=365), 29_900)
    with pytest.raises(razorpay.Unavailable):
        settle(world, enrollment, "active", start)
    assert plan_of(world, payer, start).paid_through is None


def test_changing_from_monthly_to_yearly_before_paying(pair):
    world, payer, _, _ = pair
    shown = offer(world, payer)
    first = begin(world, payer, "fund_month", shown.token)
    assert begin(world, payer, "fund_month", shown.token).id == first.id, "the same window again"
    second = begin(world, payer, "fund_year", shown.token)
    assert Bank.subs[first.subscription_id].status == "cancelled"
    assert second.first_charge_at == shown.first_charge_at and len(Bank.subs) == 2


def test_two_taps_open_one_subscription(pair):
    world, payer, _, _ = pair
    token = offer(world, payer).token
    with ThreadPoolExecutor(max_workers=2) as pool:
        made = list(pool.map(lambda _: begin(world, payer, "fund_month", token).id, range(2)))
    assert made[0] == made[1] and len(Bank.subs) == 1


def test_only_the_payer_with_their_own_fresh_offer_can_start(pair):
    world, payer, home, fund = pair
    token = offer(world, payer).token
    assert offer(world, home) is None
    stranger = world.person(days_ago=60)
    now = datetime.now(UTC)
    with world.pg() as session:
        old = trial.issue_fund(
            world.settings,
            payer,
            plans.plan_for(session, world.settings, payer),
            now - timedelta(hours=3),
            None,
        )
    premium = trial.issue(world.settings, payer, now, None)
    for user, bad in (
        (home, token),
        (stranger, token),
        (payer, old.token),
        (payer, premium.token),
        (payer, "x"),
    ):
        with pytest.raises(AccessError, match="trial_offer_expired"):
            begin(world, user, "fund_month", bad)
    with world.pg() as session:
        members.close(session, fund, "payer")
        session.commit()
    with pytest.raises(AccessError, match="trial_offer_expired"):
        begin(world, payer, "fund_month", token)
    assert not Bank.subs


# --- From ₹99 -----------------------------------------------------------------------------------


def test_someone_on_premium_moves_over_and_never_pays_for_both(pair):
    world, payer, home, _ = pair
    old = premium_autopay(world, payer, paid_days=20)
    assert not plan_of(world, payer).covers_fund
    with world.pg() as session:
        view = views.plan_view(session, world.settings, payer)
        assert view.can_pay and view.pays_home and view.product == "premium"
    shown = offer(world, payer)
    new = begin(world, payer, "fund_month", shown.token)
    assert Bank.subs[old.subscription_id].status == "active", "kept until the fund is approved"
    settle(world, new)
    assert Bank.subs[old.subscription_id].status == "cancelled"
    plan = plan_of(world, payer)
    assert plan.product == "home_fund" and plan.renewal == "autopay"
    assert shown.first_charge_at > datetime.now(UTC) + timedelta(days=20), "after their paid days"
    # Razorpay's late notices about the old one change nothing.
    settle(world, old, "cancelled")
    assert plan_of(world, payer).product == "home_fund" and plan_of(world, home).premium


def test_the_old_autopay_is_stopped_later_when_razorpay_does_not_answer(pair):
    world, payer, _, _ = pair
    old = premium_autopay(world, payer, paid_days=20)
    new = begin(world, payer, "fund_month")
    Bank.down = {"cancel"}
    settle(world, new)
    assert Bank.subs[old.subscription_id].status == "active"
    assert plan_of(world, payer).product == "home_fund", "the approval itself isn't lost"
    job(world)
    assert plan_of(world, payer).product == "home_fund", "the old one never takes the plan back"
    Bank.down = set()
    job(world)
    assert Bank.subs[old.subscription_id].status == "cancelled"
    with world.pg() as session:
        assert session.get(Subscription, payer).razorpay_subscription_id == new.subscription_id


def test_someone_who_already_had_the_free_month_pays_when_their_time_runs_out(pair):
    world, payer, _, fund = pair
    first = begin(world, payer)
    settle(world, first)
    with world.pg() as session:
        members.close(session, fund, "home")
        session.commit()
        assert mandates.stop_fund(session, world.settings, payer)
    again = world.person("Achan", days_ago=60)
    world.fund(payer, again)
    shown = offer(world, payer)
    assert not shown.free_month, "30 free days once per payer"
    assert shown.first_charge_at == first.first_charge_at, "but never inside the ones they have"
    second = begin(world, payer, "fund_month", shown.token)
    settle(world, second)
    assert plan_of(world, payer).trial_ends_at == first.first_charge_at
    late = first.first_charge_at + timedelta(minutes=1)
    with world.pg() as session:
        plan = plans.plan_for(session, world.settings, payer, late)
        quote = trial.fund_quote(plan, late, None)
        assert quote.first_charge_at is None and not quote.free_month


# --- When it stops ------------------------------------------------------------------------------


def test_a_failed_payment_pauses_the_payer_after_three_days_and_deletes_nothing(pair):
    world, payer, home, fund = pair
    add(world, payer, 10_000)
    world.spend(home, 400, fund=fund)
    enrollment = begin(world, payer)
    settle(world, enrollment)
    due = enrollment.first_charge_at
    settle(world, enrollment, "pending", due + timedelta(minutes=5))
    assert state_of(world, payer, due + timedelta(days=2)) == "grace"
    after = due + timedelta(days=3, minutes=1)
    with world.pg() as session:
        members.seat(session, payer).fund.week_told_at = due
        for _ in range(6):
            world.spend(home, 1, fund=fund)
        session.commit()
    assert state_of(world, payer, after) == "paused"
    with world.pg() as session:
        assert totals.balance(session, fund).left_minor == 1_000_000 - 40_600
        ours = views.plan_view(session, world.settings, home, after)
        assert ours.at_home and not ours.premium and ours.price_minor is None
        assert ours.model_dump(exclude={"state", "premium", "at_home", "product", "period"}) == {
            "trial_ends_at": None,
            "paid_through": None,
            "renewal": None,
            "next_charge_on": None,
            "grace_until": None,
            "price_minor": None,
            "can_pay": False,
            "autopay_status": None,
            "awaiting_trial": False,
            "pays_home": False,
        }
        assert len(session.scalars(select(Transaction).where(Transaction.user_id == home)).all())
    # Paid again: both sides are back.
    paid(enrollment, due, due + timedelta(days=30), 29_900)
    settle(world, enrollment, "active", after)
    assert state_of(world, payer, after) == "active" and plan_of(world, home, after).premium


@pytest.mark.parametrize("who", ["payer", "home"])
def test_closing_stops_the_autopay_whoever_closes(pair, who):
    world, payer, _, fund = pair
    enrollment = begin(world, payer)
    settle(world, enrollment)
    with world.pg() as session:
        members.close(session, fund, who)
        session.commit()
        Bank.down = {"cancel"}
        with pytest.raises(AccessError):
            mandates.stop_fund(session, world.settings, payer)
    assert job(world)["failed"] == 1
    assert Bank.subs[enrollment.subscription_id].status == "authenticated"
    Bank.down = set()
    assert job(world)["failed"] == 0
    assert Bank.subs[enrollment.subscription_id].status == "cancelled"
    # The terms: the payer keeps the time they already have.
    assert plan_of(world, payer).renewal == "off" and plan_of(world, payer).premium


def test_the_familys_deleted_account_ends_the_autopay_too(pair):
    from finboy.services.accounts import households

    world, payer, home, _ = pair
    enrollment = begin(world, payer)
    settle(world, enrollment)
    with world.pg() as session:
        households.remove_household_data(session, home)
        session.commit()
    job(world)
    assert Bank.subs[enrollment.subscription_id].status == "cancelled"


def test_a_running_fund_is_never_cancelled_by_the_job(pair):
    world, payer, _, _ = pair
    enrollment = begin(world, payer)
    settle(world, enrollment)
    job(world)
    assert Bank.subs[enrollment.subscription_id].status == "authenticated"


def test_deleting_the_payers_account_ends_every_autopay(pair):
    world, payer, _, _ = pair
    old = premium_autopay(world, payer, paid_days=20)
    new = begin(world, payer)
    with world.pg() as session:
        mandates.revoke_before_erasure(session, world.settings, payer)
        session.commit()
    assert {Bank.subs[row.subscription_id].status for row in (old, new)} == {"cancelled"}


# --- The person at home -------------------------------------------------------------------------


def test_the_person_at_home_can_never_pay_and_sees_no_price(pair):
    world, payer, home, _ = pair
    with world.pg() as session:
        for call in (
            lambda: checkout.start(session, world.settings, home, via="web"),
            lambda: checkout.start_fund(
                session, world.settings, home, product="fund_month", offer="x", via="web"
            ),
        ):
            with pytest.raises(AccessError):
                call()
            session.rollback()
        link = links.token(world.settings, home, session.get(User, home).session_epoch, "ml")
        theirs = links.token(world.settings, payer, session.get(User, payer).session_epoch, "en")
    with TestClient(create_app(world.settings)) as api:
        page = api.post("/api/v1/billing/link", json={"token": link}).json()
        assert page["plan"]["at_home"] and page["fund_offer"] is None
        assert page["trial_offer"] is None and page["plan"]["price_minor"] is None
        assert "99" not in str({k: v for k, v in page["plan"].items()})
        shown = api.post("/api/v1/billing/link", json={"token": theirs}).json()
        assert shown["fund_offer"]["month_minor"] == 29_900 and shown["trial_offer"] is None
        start = "/api/v1/billing/link/checkout"
        body = {"token": theirs, "provider": "razorpay", "product": "fund_year"}
        assert api.post(start, json=body).status_code == 422, "the shown date must come with it"
        body["fund_offer"] = shown["fund_offer"]["token"]
        opened = api.post(start, json=body).json()
        assert opened["first_charge_at"] == shown["fund_offer"]["first_charge_at"]
        receipt = api.post("/api/v1/billing/receipt", json={"payment_id": opened["checkout_id"]})
        assert receipt.json()["home_fund"] and receipt.json()["status"] == "started"


def test_someone_at_home_who_pays_for_their_own_premium_can_still_stop_it(selling):
    world = selling
    payer, home = world.person("Arjun", days_ago=60), world.person("Amma", days_ago=60)
    own = premium_autopay(world, home, paid_days=10)
    world.fund(payer, home)
    with world.pg() as session:
        view = views.plan_view(session, world.settings, home)
        assert not view.at_home and view.renewal == "autopay" and view.price_minor == 9_900
        mandates.turn_off(session, world.settings, home)
        assert views.plan_view(session, world.settings, home).at_home
    assert Bank.subs[own.subscription_id].status == "cancelled"
