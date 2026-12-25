"""Razorpay Subscriptions. Reduce provider responses to fields used for billing."""

import hashlib
import hmac
import re
from datetime import UTC, datetime

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from finboy.core.config import Settings

SUB_ID = r"^sub_[A-Za-z0-9]{1,40}$"
PLAN_ID = r"^plan_[A-Za-z0-9]{1,40}$"
PAYMENT_ID = r"^pay_[A-Za-z0-9]{1,40}$"
INVOICE_ID = r"^inv_[A-Za-z0-9]{1,40}$"
SIGNATURE = r"^[a-f0-9]{64}$"
PERIOD_END = 4_765_046_400
TERMINAL = {"cancelled", "completed", "expired"}
STATES = TERMINAL | {"created", "authenticated", "active", "pending", "halted", "paused", "resumed"}


class Unavailable(Exception):
    """The provider request failed or returned a response FinBoy cannot verify."""


class SubscriptionState(BaseModel):
    model_config = ConfigDict(strict=True)
    id: str = Field(pattern=SUB_ID)
    plan_id: str = Field(pattern=PLAN_ID)
    status: str
    quantity: int
    start_at: int | None = Field(default=None, ge=0, le=PERIOD_END)
    charge_at: int | None = Field(default=None, ge=0, le=PERIOD_END)
    expire_by: int | None = Field(default=None, ge=0, le=PERIOD_END)


class Invoice(BaseModel):
    model_config = ConfigDict(strict=True)
    id: str = Field(pattern=INVOICE_ID)
    payment_id: str | None = Field(default=None, pattern=PAYMENT_ID)
    status: str
    currency: str
    amount: int
    amount_paid: int
    billing_start: int | None = Field(default=None, ge=0, le=PERIOD_END)
    billing_end: int | None = Field(default=None, ge=0, le=PERIOD_END)


class InvoiceList(BaseModel):
    items: list[Invoice] = Field(max_length=100)


class Payment(BaseModel):
    model_config = ConfigDict(strict=True)
    id: str = Field(pattern=PAYMENT_ID)
    invoice_id: str | None = Field(default=None, pattern=INVOICE_ID)
    status: str
    amount: int
    currency: str
    method: str


class PlanItem(BaseModel):
    model_config = ConfigDict(strict=True)
    amount: int
    currency: str


class Plan(BaseModel):
    model_config = ConfigDict(strict=True)
    id: str = Field(pattern=PLAN_ID)
    period: str
    interval: int
    item: PlanItem


def at(seconds: int | None) -> datetime | None:
    return datetime.fromtimestamp(seconds, UTC) if seconds else None


def valid_signature(secret: str, body: bytes, signature: str) -> bool:
    return bool(re.fullmatch(SIGNATURE, signature)) and hmac.compare_digest(
        hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(), signature
    )


class Client:
    def __init__(self, settings: Settings) -> None:
        if not settings.razorpay_key_id or not settings.razorpay_key_secret:
            raise Unavailable
        self.http = httpx.Client(
            base_url="https://api.razorpay.com/v1/",
            auth=(settings.razorpay_key_id, settings.razorpay_key_secret.get_secret_value()),
            timeout=4.0,
            trust_env=False,
        )

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.http.close()

    def request[T: BaseModel](
        self, response_type: type[T], method: str, path: str, **kwargs: object
    ) -> T:
        try:
            response = self.http.request(method, path, **kwargs)  # type: ignore[arg-type]
            response.raise_for_status()
            return response_type.model_validate_json(response.content)
        except httpx.HTTPError, ValidationError:
            raise Unavailable from None

    def require_plan(self, plan_id: str, amount: int, period: str = "monthly") -> None:
        plan = self.request(Plan, "GET", f"plans/{plan_id}")
        if (plan.id, plan.period, plan.interval, plan.item.amount, plan.item.currency) != (
            plan_id,
            period,
            1,
            amount,
            "INR",
        ):
            raise Unavailable

    def create_plan(self, name: str, amount: int, period: str) -> str:
        """A new plan at Razorpay; plans can't be changed or removed there. Returns its ID."""
        item = {"name": name, "amount": amount, "currency": "INR"}
        body = {"period": period, "interval": 1, "item": item}
        plan = self.request(Plan, "POST", "plans", json=body)
        self.require_plan(plan.id, amount, period)
        return plan.id

    def create(
        self, plan_id: str, start: int | None, expires: int, cycles: int = 60
    ) -> SubscriptionState:
        body = {
            "plan_id": plan_id,
            "quantity": 1,
            "total_count": cycles,
            "expire_by": expires,
            "customer_notify": True,
        }
        if start is not None:
            body["start_at"] = start
        return self.request(SubscriptionState, "POST", "subscriptions", json=body)

    def subscription(self, sub_id: str) -> SubscriptionState:
        return self.request(SubscriptionState, "GET", f"subscriptions/{sub_id}")

    def invoices(self, sub_id: str) -> list[Invoice]:
        return self.request(
            InvoiceList,
            "GET",
            "invoices",
            params={
                "subscription_id": sub_id,
                "count": 100,
            },
        ).items

    def payment(self, payment_id: str) -> Payment:
        return self.request(Payment, "GET", f"payments/{payment_id}")

    def cancel(self, sub_id: str) -> SubscriptionState:
        return self.request(
            SubscriptionState,
            "POST",
            f"subscriptions/{sub_id}/cancel",
            json={"cancel_at_cycle_end": False},
        )
