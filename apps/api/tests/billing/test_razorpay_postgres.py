import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from finboy.core.errors import AccessError
from finboy.db.models.billing import BillingPayment, RazorpayEnrollment, RazorpayEvent, Subscription
from finboy.db.models.core import User
from finboy.main import create_app
from finboy.services.billing import checkout, links, mandates, plans, razorpay, renewals, trial
from sqlalchemy import func, select

from .database import household
from .support import ACCOUNT, PLAN, WEBHOOK

pytestmark = pytest.mark.integration


class Gateway:
    status = "created"
    invoice_rows = ()
    created = 0
    unavailable = False
    start = None
    expires = None

    def __init__(self, _settings):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def require_plan(self, plan, amount, period):
        assert (plan, amount, period) == (PLAN, 9900, "monthly")

    def create(self, _plan, start, expires, cycles):
        assert cycles == 60
        assert start is None or expires <= start
        Gateway.created += 1
        Gateway.start, Gateway.expires = start, expires
        return self.subscription("sub_test")

    def subscription(self, sub_id):
        if self.unavailable:
            raise razorpay.Unavailable
        return razorpay.SubscriptionState(
            id=sub_id,
            status=self.status,
            plan_id=PLAN,
            quantity=1,
            start_at=self.start,
            expire_by=self.expires,
            charge_at=self.start,
        )

    def invoices(self, _id):
        return self.invoice_rows

    def payment(self, payment_id):
        inv = next(row for row in self.invoice_rows if row.payment_id == payment_id)
        return razorpay.Payment(
            id=payment_id,
            invoice_id=inv.id,
            status="captured",
            amount=inv.amount,
            currency=inv.currency,
            method="upi",
        )

    def cancel(self, sub_id):
        Gateway.status = "cancelled"
        return self.subscription(sub_id)


@pytest.fixture(autouse=True)
def gateway(monkeypatch):
    Gateway.status = "created"
    Gateway.invoice_rows = ()
    Gateway.created = 0
    Gateway.unavailable = False
    Gateway.start = Gateway.expires = None
    monkeypatch.setattr(razorpay, "Client", Gateway)


def test_async_trial_activation_renewal_and_cancellation(world):
    settings, factory = world
    user_id = household(factory, joined_days_ago=10)

    def create(via):
        with factory() as session:
            return checkout.start(session, settings, user_id, via=via).id

    with ThreadPoolExecutor(max_workers=2) as pool:
        web, link = list(pool.map(create, ["web", "link"]))
    assert web == link and Gateway.created == 1

    with factory() as session:
        enrollment = session.get(RazorpayEnrollment, web)
        assert enrollment and enrollment.first_charge_at > datetime.now(UTC)
        Gateway.status = "authenticated"
        assert not checkout.queue_event(session, "other", "sub_other", PLAN)
        assert not checkout.queue_event(
            session, "bad_plan", enrollment.subscription_id, "plan_other"
        )
        assert checkout.queue_event(session, "evt1", enrollment.subscription_id, PLAN)
        assert checkout.queue_event(session, "evt1", enrollment.subscription_id, PLAN)
        assert session.scalar(select(func.count()).select_from(RazorpayEvent)) == 1
        with Gateway(settings) as provider:
            assert renewals.run(session, settings, provider)["failed"] == 0
        plan = session.get(Subscription, user_id)
        assert plan and plan.renewal == "autopay" and plan.paid_through is None
        with pytest.raises(AccessError):
            renewals.grant(session, user_id, 2)
        session.rollback()
        Gateway.status = "active"
        start = enrollment.first_charge_at
        end = start + timedelta(days=30)
        Gateway.invoice_rows = (
            razorpay.Invoice(
                id="inv_first",
                status="paid",
                payment_id="pay_first",
                currency="INR",
                amount=9900,
                amount_paid=9900,
                billing_start=int(start.timestamp()),
                billing_end=int(end.timestamp()),
            ),
        )
        for event in ("evt2", "evt3"):
            checkout.queue_event(session, event, enrollment.subscription_id, PLAN)
            with Gateway(settings) as provider:
                renewals.run(session, settings, provider)
        session.expire_all()
        assert session.get(Subscription, user_id).paid_through == end
        assert (
            session.scalar(
                select(func.count())
                .select_from(BillingPayment)
                .where(BillingPayment.user_id == user_id)
            )
            == 1
        )
        mandates.turn_off(session, settings, user_id)
        assert session.get(Subscription, user_id).renewal == "off"
        assert session.get(Subscription, user_id).paid_through == end


def test_amount_mismatch_and_cancellation_outage(world):
    settings, factory = world
    user_id = household(factory, joined_days_ago=40)
    with factory() as session:
        enrollment = checkout.start(session, settings, user_id, via="web")
        Gateway.status = "active"
        now = datetime.now(UTC)
        Gateway.invoice_rows = (
            razorpay.Invoice(
                id="inv_wrong",
                status="paid",
                payment_id="pay_wrong",
                currency="INR",
                amount=100,
                amount_paid=100,
                billing_start=int(now.timestamp()),
                billing_end=int((now + timedelta(days=30)).timestamp()),
            ),
        )
        checkout.queue_event(session, "evt_wrong", enrollment.subscription_id, PLAN)
        assert renewals.run(session, settings, Gateway(settings))["failed"] == 1
        assert session.get(Subscription, user_id) is None
        Gateway.unavailable = True
        with pytest.raises(AccessError):
            mandates.revoke_before_erasure(session, settings, user_id)
        assert session.get(RazorpayEnrollment, enrollment.id) is not None


def test_retry_uses_fixed_grace_and_keeps_paid_coverage(world):
    settings, factory = world
    user_id = household(factory, joined_days_ago=40)
    with factory() as session:
        enrollment = checkout.start(session, settings, user_id, via="web")
        now = datetime.now(UTC)
        cutoff = now - timedelta(hours=1)
        session.add(Subscription(user_id=user_id, paid_through=cutoff))
        session.commit()
        Gateway.status = "pending"
        provider = Gateway(settings)
        checkout.reconcile(session, provider, enrollment, now, settings=settings)
        session.commit()
        assert session.get(Subscription, user_id).grace_until == cutoff + timedelta(days=3)
        Gateway.status = "halted"
        checkout.reconcile(
            session, provider, enrollment, now + timedelta(hours=4), settings=settings
        )
        session.commit()
        assert session.get(Subscription, user_id).grace_until == cutoff + timedelta(days=3)
        assert session.get(Subscription, user_id).paid_through == cutoff
        mandates.turn_off(session, settings, user_id)
        assert session.get(Subscription, user_id).grace_until is None
        assert session.get(Subscription, user_id).paid_through == cutoff


def test_whatsapp_trial_quote_and_signed_reconciliation(world):
    settings, factory = world
    user_id = household(factory, joined_days_ago=0)
    other = household(factory, joined_days_ago=45)
    with factory() as session:
        user = session.get(User, user_id)
        user.trial_requires_setup = True
        session.commit()
        link = links.token(settings, user_id, user.session_epoch, "ml")
        other_link = links.token(settings, other, session.get(User, other).session_epoch, "en")
    endpoint = "/api/v1/billing/link"
    start = endpoint + "/checkout"
    body = {"token": link, "provider": "razorpay"}
    with TestClient(create_app(settings)) as api:
        offered = api.post(endpoint, json={"token": link}).json()
        assert offered["language"] == "ml" and offered["plan"]["awaiting_trial"]
        offer = trial.TrialOffer.model_validate(offered["trial_offer"])
        assert offer.first_charge_at == offer.expires_at + timedelta(days=30)
        assert (offer.expires_at - datetime.now(UTC)).total_seconds() > 7190
        assert api.post(start, json=body).json()["error"]["code"] == "trial_setup_required"
        expired = trial.issue(settings, user_id, datetime.now(UTC) - timedelta(hours=3), None)
        assert (
            api.post(start, json={**body, "trial_offer": expired.token}).json()["error"]["code"]
            == "trial_offer_expired"
        )
        body["trial_offer"] = offer.token
        assert api.post(start, json={**body, "token": other_link}).status_code == 409
        assert Gateway.created == 0

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: api.post(start, json=body), range(2)))
        assert all(response.status_code == 200 for response in responses)
        first, retry = [response.json() for response in responses]
        assert first == retry and Gateway.created == 1
        assert datetime.fromisoformat(first["first_charge_at"]) == offer.first_charge_at
        reopened = api.post(endpoint, json={"token": link}).json()
        assert reopened["trial_offer"]["first_charge_at"] == first["first_charge_at"]
        receipt_data = {"payment_id": first["checkout_id"]}
        receipt_endpoint = "/api/v1/billing/receipt"
        assert not api.post(receipt_endpoint, json=receipt_data).json()["trial_started"]

        Gateway.status = "authenticated"
        Gateway.invoice_rows = (
            razorpay.Invoice(
                id="inv_verification",
                status="paid",
                payment_id="pay_verification",
                currency="INR",
                amount=500,
                amount_paid=500,
            ),
        )
        event = json.dumps(
            {
                "event": "subscription.authenticated",
                "account_id": ACCOUNT,
                "payload": {
                    "subscription": {"entity": {"id": first["subscription_id"], "plan_id": PLAN}}
                },
            }
        ).encode()
        headers = {
            "X-Razorpay-Signature": hmac.new(WEBHOOK.encode(), event, hashlib.sha256).hexdigest(),
            "X-Razorpay-Event-Id": "evt_whatsapp_trial",
        }
        for _ in range(2):
            assert api.post("/api/v1/razorpay/webhook", content=event, headers=headers).is_success
        with factory() as session, Gateway(settings) as provider:
            assert renewals.run(session, settings, provider)["failed"] == 0
            plan = plans.plan_for(session, settings, user_id)
            assert plan.state == "trial" and plan.trial_ends_at == offer.first_charge_at
            assert session.scalar(select(func.count()).select_from(RazorpayEvent)) == 1
            assert session.scalar(select(func.count()).select_from(BillingPayment)) == 0
        assert api.post(receipt_endpoint, json=receipt_data).json()["trial_started"]
        assert api.post(start, json=body).json()["error"]["code"] == "trial_offer_expired"

        # Only the first scheduled ₹99 invoice enters payment history.
        Gateway.status = "active"
        billed_through = plans.add_month(offer.first_charge_at)
        Gateway.invoice_rows += (
            razorpay.Invoice(
                id="inv_trialfirst",
                status="paid",
                payment_id="pay_trialfirst",
                currency="INR",
                amount=9900,
                amount_paid=9900,
                billing_start=int(offer.first_charge_at.timestamp()),
                billing_end=int(billed_through.timestamp()),
            ),
        )
        with factory() as session, Gateway(settings) as provider:
            enrollment = checkout.open_enrollment(session, user_id)
            for _ in range(2):
                checkout.reconcile(
                    session, provider, enrollment, offer.first_charge_at, settings=settings
                )
                session.commit()
            assert (
                plans.plan_for(session, settings, user_id, offer.first_charge_at).state == "active"
            )
            assert session.scalar(select(func.count()).select_from(BillingPayment)) == 1


def test_cancelled_whatsapp_trial_keeps_coverage_and_cannot_restart(world):
    settings, factory = world
    user_id = household(factory, joined_days_ago=0)
    with factory() as session, Gateway(settings) as provider:
        user = session.get(User, user_id)
        user.trial_requires_setup = True
        session.commit()
        now = datetime.now(UTC)
        offer = trial.issue(settings, user_id, now, None)
        enrollment = checkout.start(session, settings, user_id, via="link", trial_offer=offer.token)
        Gateway.status = "authenticated"
        checkout.reconcile(session, provider, enrollment, now, settings=settings)
        session.commit()
        mandates.turn_off(session, settings, user_id)
        plan = plans.plan_for(session, settings, user_id)
        assert plan.state == "trial" and plan.trial_ends_at == offer.first_charge_at
        assert plan.renewal == "off"
        with pytest.raises(AccessError, match="trial_offer_expired"):
            checkout.start(session, settings, user_id, via="link", trial_offer=offer.token)
