"""From Start My Free Trial to a finished set-up, and every way to stop on the way (SCRUM-89,
docs/trial-setup-round/contract.md). Real PostgreSQL, the real processor and the real API; Meta and
Razorpay are stand-ins, numbers are synthetic."""

import hashlib
import hmac
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from finboy.db.models.billing import TrialSetup
from finboy.db.models.core import User
from finboy.main import create_app
from finboy.services.accounts import households
from finboy.services.billing import razorpay, setups
from finboy.services.whatsapp import english
from pydantic import SecretStr
from sqlalchemy import select

from .support import FIRST, SECOND, Phone
from .test_premium_whatsapp_postgres import cleanup, trial_signup  # noqa: F401

pytestmark = pytest.mark.integration
WEBVIEW = (
    "Mozilla/5.0 (Linux; Android 15; SM-A155F; wv) AppleWebKit/537.36 (KHTML, like Gecko)"
    " Version/4.0 Chrome/143.0.0.0 Mobile Safari/537.36"
)
CHROME = WEBVIEW.replace("; wv", "").replace("Version/4.0 ", "")
SECRET = "synthetic-razorpay-secret"


class Razorpay:
    status = "created"
    start: int
    expires: int

    def __init__(self, _settings) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_) -> None:
        pass

    def require_plan(self, _plan: str, _amount: int, _period: str) -> None:
        pass

    def create(
        self, _plan: str, start: int, expires: int, _cycles: int
    ) -> razorpay.SubscriptionState:
        Razorpay.start, Razorpay.expires = start, expires
        return self.subscription("sub_SyntheticTrial1")

    def subscription(self, sub_id: str) -> razorpay.SubscriptionState:
        return razorpay.SubscriptionState(
            id=sub_id,
            status=Razorpay.status,
            plan_id="plan_SyntheticPlan01",
            quantity=1,
            start_at=Razorpay.start,
            expire_by=Razorpay.expires,
            charge_at=Razorpay.start,
        )

    def invoices(self, _sub_id: str) -> list:
        return []


@pytest.fixture
def trial(cleanup, monkeypatch):  # noqa: F811
    settings, pg, config = cleanup
    monkeypatch.setattr(razorpay, "Client", Razorpay)
    Razorpay.status = "created"
    on = trial_signup(
        settings,
        razorpay_key_id="rzp_test_synthetic",
        razorpay_key_secret=SecretStr(SECRET),
        razorpay_plan_id="plan_SyntheticPlan01",
    )
    phone = Phone(pg, on, config, FIRST)
    phone.say("Hi FinBoy")

    def row(number: str = FIRST) -> TrialSetup | None:
        household = Phone(pg, on, config, number).household()
        with pg() as session:
            return session.get(TrialSetup, household)

    phone.row, phone.pg = row, pg
    return phone


def card(phone: Phone) -> str:
    """The pay link of the card that follows the third entry."""
    phone.say("milk 50")
    phone.say("bread 30")
    (_, offer) = phone.say("eggs 60")
    assert offer["url_button"][0] == english.START_TRIAL_BUTTON
    return offer["url_button"][1].split("#", 1)[1]


def test_every_step_is_kept_once_and_in_order(trial) -> None:
    assert trial.row() is None
    token = card(trial)
    sent = trial.row()
    assert sent is not None and sent.opened_at is None
    with TestClient(create_app(trial.settings), headers={"User-Agent": WEBVIEW}) as phone_browser:

        def post(path: str, **body):
            return phone_browser.post("/api/v1/billing/link" + path, json={"token": token, **body})

        # The page reports only on a window it opened.
        assert post("/step", step="closed").status_code == 204
        assert trial.row().closed_at is None
        offer = post("").json()["trial_offer"]["token"]
        opened = trial.row()
        assert opened.opened_at is not None and opened.browser == "in_app"
        assert opened.started_at is None
        started = post(
            "/checkout", provider="razorpay", prefill_whatsapp=True, trial_offer=offer
        ).json()
        assert started["prefill_contact"] == "+" + FIRST
        assert trial.row().started_at is not None
        for body in (
            {"step": "failed", "failure": "timed_out"},
            {"step": "closed"},
            {"step": "stopped", "reason": "app"},
        ):
            assert post("/step", **body).status_code == 204
        stuck = trial.row()
        assert (stuck.failure, stuck.reason) == ("timed_out", "app")
        assert stuck.failed_at is not None and stuck.closed_at is not None
        assert stuck.finished_at is None

        # The same link in Chrome, where the payment app opens: the first times stay.
        phone_browser.headers["User-Agent"] = CHROME
        offer = post("").json()["trial_offer"]["token"]
        again = post(
            "/checkout", provider="razorpay", prefill_whatsapp=True, trial_offer=offer
        ).json()
        assert again["checkout_id"] == started["checkout_id"]
        Razorpay.status = "authenticated"
        payment = "pay_SyntheticPay001"
        signature = hmac.new(
            SECRET.encode(), f"{payment}|sub_SyntheticTrial1".encode(), hashlib.sha256
        ).hexdigest()
        confirmed = post(
            "/checkout/confirm",
            checkout_id=again["checkout_id"],
            razorpay_subscription_id="sub_SyntheticTrial1",
            razorpay_payment_id=payment,
            razorpay_signature=signature,
        )
        assert confirmed.json()["trial_started"] is True
        done = trial.row()
        assert done.finished_at is not None and done.browser == "chrome"
        assert (done.created_at, done.opened_at, done.started_at) == (
            stuck.created_at,
            stuck.opened_at,
            stuck.started_at,
        )
        # A late report changes nothing once the trial has started.
        assert post("/step", step="stopped", reason="later").status_code == 204
        assert trial.row().reason == "app"
        assert (
            phone_browser.post(
                "/api/v1/billing/link/step", json={"token": "x" * 40, "step": "closed"}
            ).status_code
            == 410
        )


def test_typing_premium_counts_as_the_card_too(trial) -> None:
    (offer,) = trial.say("premium")
    assert offer["url_button"][0] == english.START_TRIAL_BUTTON
    assert trial.row() is not None


def test_totals_count_each_household_once(trial) -> None:
    other = Phone(trial.pg, trial.settings, trial.config, SECOND)
    other.say("Hi FinBoy")
    now = datetime.now(UTC)
    with trial.pg() as session:
        ids = [trial.household(), other.household()]
        mine = select(User.id).where(User.id.in_(ids))
        for user_id in ids:
            setups.card_sent(session, user_id, now)
            setups.opened(session, user_id, WEBVIEW, now)
            setups.started(session, user_id, now)
            setups.closed(session, user_id, now)
        setups.failed(session, ids[0], "declined", now)
        setups.stopped(session, ids[1], "amount")
        setups.finished(session, ids[0], now)
        session.commit()
        totals = setups.totals(session, now - timedelta(minutes=1), mine)
        assert (totals.sent, totals.opened, totals.started) == (2, 2, 2)
        assert (totals.tried, totals.finished, totals.in_app) == (1, 1, 2)
        assert totals.reasons == {"amount": 1} and totals.failures == {"declined": 1}
        assert setups.totals(session, now + timedelta(minutes=1), mine).sent == 0


def test_erasing_the_account_removes_it(trial) -> None:
    card(trial)
    with trial.pg() as session:
        user_id = trial.household()
        households.erase_household(session, user_id, trial.settings)
        session.commit()
        assert session.get(TrialSetup, user_id) is None
