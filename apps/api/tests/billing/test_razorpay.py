import hashlib
import hmac
import json

import httpx
import pytest
from finboy.core.access import password_hash
from finboy.main import create_app
from finboy.services.billing import cli, razorpay
from pydantic import ValidationError

from .support import ACCOUNT, ENCRYPTION_KEY, PLAN, WEBHOOK, billing_settings


def test_gateway_modes_are_isolated():
    with pytest.raises(ValidationError, match="deployment mode"):
        billing_settings(razorpay_key_id="rzp_live_example", razorpay_mode="live")
    with pytest.raises(ValidationError, match="complete Razorpay"):
        billing_settings(razorpay_key_secret=None)


def test_plan_and_subscription_http_contract(billing):
    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            assert request.url.path == "/v1/plans/" + PLAN
            return httpx.Response(
                200,
                json={
                    "id": PLAN,
                    "period": "monthly",
                    "interval": 1,
                    "item": {"amount": 9900, "currency": "INR"},
                },
            )
        assert request.url.path == "/v1/subscriptions"
        assert json.loads(request.content) == {
            "plan_id": PLAN,
            "quantity": 1,
            "total_count": 60,
            "expire_by": 100,
            "start_at": 110,
            "customer_notify": True,
        }
        return httpx.Response(
            200, json={"id": "sub_sample", "plan_id": PLAN, "quantity": 1, "status": "created"}
        )

    with razorpay.Client(billing) as gateway:
        gateway.http.close()
        gateway.http = httpx.Client(
            base_url="https://api.razorpay.com/v1/", transport=httpx.MockTransport(respond)
        )
        gateway.require_plan(PLAN, 9900)
        with pytest.raises(razorpay.Unavailable):
            gateway.require_plan(PLAN, 1)
        assert gateway.create(PLAN, 110, 100).status == "created"


def test_the_home_fund_plans_are_made_once_and_checked(monkeypatch, capsys):
    """`cli fund-plans`: makes the two plans, prints their settings lines, and from then on
    refuses a plan whose price or period isn't what FinBoy shows."""
    made: dict[str, dict] = {}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            body = json.loads(request.content)
            plan = {**body, "id": f"plan_made{len(made)}"}
            made[plan["id"]] = plan
            return httpx.Response(200, json=plan)
        plan = made.get(request.url.path.rsplit("/", 1)[1])
        return httpx.Response(200, json=plan) if plan else httpx.Response(400, json={})

    opened = razorpay.Client.__init__

    def faked(self, settings):
        opened(self, settings)
        self.http.close()
        self.http = httpx.Client(
            base_url="https://api.razorpay.com/v1/", transport=httpx.MockTransport(respond)
        )

    monkeypatch.setattr(razorpay.Client, "__init__", faked)
    assert cli.fund_plans(billing_settings(), create=False) == 2 and not made
    assert cli.fund_plans(billing_settings(), create=True) == 0
    printed = capsys.readouterr().out.split()
    assert printed == [
        "RAZORPAY_FUND_PLAN_ID=plan_made0",
        "RAZORPAY_FUND_YEAR_PLAN_ID=plan_made1",
    ]
    assert [(p["period"], p["interval"], p["item"]["amount"]) for p in made.values()] == [
        ("monthly", 1, 29_900),
        ("yearly", 1, 299_900),
    ]
    right = billing_settings(
        razorpay_fund_plan_id="plan_made0", razorpay_fund_year_plan_id="plan_made1"
    )
    assert cli.fund_plans(right, create=True) == 0 and len(made) == 2
    swapped = billing_settings(
        razorpay_fund_plan_id="plan_made1", razorpay_fund_year_plan_id="plan_made0"
    )
    assert cli.fund_plans(swapped, create=False) == 2


@pytest.mark.anyio
async def test_webhook_signatures_and_cors(monkeypatch, caplog):
    from finboy.api.v1 import billing as routes

    app = create_app(
        billing_settings(
            environment="production",
            razorpay_mode="live",
            razorpay_key_id=None,
            razorpay_key_secret=None,
            billing_enabled=False,
            billing_checkout_enabled=False,
            billing_launch_date="2026-11-30",
            web_app_url="https://finboy.example",
            cors_origins=["https://finboy.example"],
            household_password_hash=password_hash("synthetic_password_used_only_in_tests"),
            web_session_key=ENCRYPTION_KEY,
        )
    )
    seen = []

    def queue(_session, *args):
        seen.append(args)
        return True

    monkeypatch.setattr(routes.checkout, "queue_event", queue)
    body = json.dumps(
        {
            "account_id": ACCOUNT,
            "event": "subscription.charged",
            "payload": {
                "subscription": {"entity": {"id": "sub_example", "plan_id": PLAN}},
                "email": "private@example.test",
            },
        }
    ).encode()
    signature = hmac.new(WEBHOOK.encode(), body, hashlib.sha256).hexdigest()
    headers = {"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": "evt_example"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        path = "/api/v1/razorpay/webhook"
        assert (await api.post(path, content=body)).status_code == 401
        assert (await api.post(path, content=body + b" ", headers=headers)).status_code == 401
        assert (await api.post(path, content=body, headers=headers)).status_code == 200
        assert seen == [("evt_example", "sub_example", PLAN)]
        assert "private@example.test" not in caplog.text
        assert (
            await api.post(
                "/api/v1/billing/link/checkout/confirm",
                json={},
                headers={"Origin": "https://unrelated.test"},
            )
        ).status_code == 403
        assert (await api.post("/api/v1/payu/webhook", content=body)).status_code in {401, 403, 404}
