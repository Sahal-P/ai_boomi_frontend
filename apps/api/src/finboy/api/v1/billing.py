"""FinBoy Premium and the Home Fund. Only the signed Razorpay webhook bypasses Origin checks."""

import logging
import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from finboy.api.deps import DB, CurrentUser
from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.core.languages import Language
from finboy.db.models.billing import BillingPayment, RazorpayEnrollment, Subscription
from finboy.services.billing import (
    checkout,
    contact,
    links,
    mandates,
    plans,
    razorpay,
    setups,
    trial,
)
from finboy.services.billing.views import PlanView, fund_offer, plan_view

logger = logging.getLogger(__name__)
router = APIRouter(tags=["billing"])


class StartInput(BaseModel):
    provider: Literal["razorpay"]
    # A Home Fund, paid monthly or yearly, needs the offer that showed its first payment date.
    product: plans.Sold = "premium"
    fund_offer: str | None = Field(default=None, max_length=512)

    @model_validator(mode="after")
    def _offer(self) -> StartInput:
        if (self.product == "premium") != (self.fund_offer is None):
            raise ValueError("fund_offer")
        return self


class LinkInput(BaseModel):
    token: str = Field(min_length=20, max_length=512)


class LinkStartInput(StartInput, LinkInput):
    prefill_whatsapp: bool = False
    trial_offer: str | None = Field(default=None, max_length=512)


class LinkStepInput(LinkInput):
    """What happened in Razorpay's window, told by the pay page: fixed codes only."""

    step: Literal["closed", "failed", "stopped"]
    failure: setups.Failure | None = None
    reason: setups.Reason | None = None

    @model_validator(mode="after")
    def _one_code(self) -> LinkStepInput:
        if (self.failure is not None) != (self.step == "failed"):
            raise ValueError("failure")
        if (self.reason is not None) != (self.step == "stopped"):
            raise ValueError("reason")
        return self


class Confirmation(BaseModel):
    checkout_id: UUID
    razorpay_subscription_id: str = Field(pattern=razorpay.SUB_ID)
    razorpay_payment_id: str = Field(pattern=razorpay.PAYMENT_ID)
    razorpay_signature: str = Field(pattern=razorpay.SIGNATURE)


class LinkConfirmation(Confirmation, LinkInput):
    pass


class CheckoutView(BaseModel):
    checkout_id: UUID
    key_id: str
    subscription_id: str
    first_charge_at: datetime | None
    prefill_contact: str | None = None


class ReceiptInput(BaseModel):
    payment_id: UUID


class ReceiptView(BaseModel):
    status: Literal["started", "scheduled", "pending", "paid", "failed", "abandoned", "cancelled"]
    covers_to: datetime | None = None
    first_charge_at: datetime | None = None
    autopay: bool = False
    trial_started: bool = False
    home_fund: bool = False


class PaymentView(BaseModel):
    id: UUID
    kind: Literal["checkout", "renewal"]
    status: Literal["pending", "paid", "failed"]
    amount_minor: int
    mode: str | None
    autopay: bool
    covers_from: datetime | None
    covers_to: datetime | None
    created_at: datetime


class PaymentsView(BaseModel):
    payments: list[PaymentView]


class LinkView(BaseModel):
    language: Language
    plan: PlanView
    # FinBoy's public WhatsApp number, for "Back to WhatsApp".
    whatsapp_number: str | None
    # The household's number goes to Razorpay with Start, so the page says so first.
    can_prefill_whatsapp: bool = False
    trial_offer: trial.TrialOffer | None = None
    # For the person who pays for a Home Fund, instead of Premium's trial or price.
    fund_offer: trial.FundOffer | None = None


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _plan(session: Session, settings: Settings, user_id: UUID) -> PlanView:
    view = plan_view(session, settings, user_id)
    if view is None:
        raise HTTPException(404)
    return view


def _started(
    session: Session,
    settings: Settings,
    user_id: UUID,
    via: Literal["web", "link"],
    body: StartInput,
    trial_offer: str | None = None,
) -> CheckoutView:
    if settings.razorpay_key_id is None:
        raise AccessError("billing_unavailable")
    if body.product != "premium":
        enrollment = checkout.start_fund(
            session,
            settings,
            user_id,
            product=body.product,
            offer=body.fund_offer or "",
            via=via,
        )
    elif trial_offer is not None:
        enrollment = checkout.start(session, settings, user_id, via=via, trial_offer=trial_offer)
    else:
        enrollment = checkout.start(session, settings, user_id, via=via)
    return CheckoutView(
        checkout_id=enrollment.id,
        key_id=settings.razorpay_key_id,
        subscription_id=enrollment.subscription_id,
        first_charge_at=enrollment.first_charge_at,
    )


@router.post("/billing/checkout")
def start_checkout(
    body: StartInput, request: Request, session: DB, user_id: CurrentUser
) -> CheckoutView:
    return _started(session, _settings(request), user_id, "web", body)


@router.get("/billing/fund-offer")
def signed_in_fund_offer(
    request: Request, session: DB, user_id: CurrentUser
) -> trial.FundOffer | None:
    """The Home Fund's price for the signed-in person who pays for one; null for anyone else."""
    return fund_offer(session, _settings(request), user_id)


@router.post("/billing/link")
def link_view(body: LinkInput, request: Request, session: DB) -> LinkView:
    settings = _settings(request)
    holder = links.read(session, settings, body.token)
    plan = _plan(session, settings, holder.user_id)
    fund = fund_offer(session, settings, holder.user_id)
    if plan.awaiting_trial:
        agent = request.headers.get("user-agent", "")
        setups.opened(session, holder.user_id, agent, datetime.now(UTC))
        session.commit()
    return LinkView(
        language=holder.language,
        plan=plan,
        trial_offer=trial.issue(
            settings,
            holder.user_id,
            datetime.now(UTC),
            checkout.open_enrollment(session, holder.user_id, fund=False),
        )
        if plan.awaiting_trial and plan.can_pay
        else None,
        fund_offer=fund,
        whatsapp_number=settings.whatsapp_public_number,
        can_prefill_whatsapp=contact.linked_whatsapp_number(session, settings, holder.user_id)
        is not None,
    )


@router.post("/billing/link/checkout")
def link_checkout(body: LinkStartInput, request: Request, session: DB) -> CheckoutView:
    settings = _settings(request)
    holder = links.read(session, settings, body.token, lock=True)
    # The link goes only to the household's own chat, so its holder may see the household's number
    # in Razorpay's window: typing it first is where people left (docs/trial-setup-round).
    phone = (
        contact.linked_whatsapp_number(session, settings, holder.user_id)
        if body.prefill_whatsapp
        else None
    )
    result = _started(session, settings, holder.user_id, "link", body, body.trial_offer)
    if body.trial_offer is not None and body.product == "premium":
        setups.started(session, holder.user_id, datetime.now(UTC))
        session.commit()
    result.prefill_contact = phone
    return result


@router.post("/billing/link/step", status_code=204)
def link_step(body: LinkStepInput, request: Request, session: DB) -> None:
    holder = links.read(session, _settings(request), body.token)
    now = datetime.now(UTC)
    if body.failure is not None:
        setups.failed(session, holder.user_id, body.failure, now)
    elif body.reason is not None:
        setups.stopped(session, holder.user_id, body.reason)
    else:
        setups.closed(session, holder.user_id, now)
    session.commit()


def _receipt(session: Session, enrollment: RazorpayEnrollment) -> ReceiptView:
    state = enrollment.status
    plan = session.get(Subscription, enrollment.user_id)
    if state == "cancelled":
        status = "cancelled"
    elif enrollment.paid_invoices:
        status = "paid"
    elif (
        state == "authenticated"
        and enrollment.first_charge_at
        and enrollment.first_charge_at > datetime.now(UTC)
    ):
        status = "scheduled"
    elif state == "expired":
        status = "abandoned"
    elif state == "halted":
        status = "failed"
    elif state == "created":
        status = "started"
    else:
        status = "pending"
    return ReceiptView(
        status=status,
        covers_to=plan.paid_through if enrollment.paid_invoices and plan else None,
        first_charge_at=enrollment.first_charge_at,
        autopay=state != "created" and state not in razorpay.TERMINAL,
        trial_started=enrollment.starts_trial and status == "scheduled",
        home_fund=enrollment.product != "premium",
    )


def _confirm(
    session: Session, settings: Settings, user_id: UUID, body: Confirmation
) -> ReceiptView:
    enrollment = checkout.confirm(
        session,
        settings,
        user_id,
        body.checkout_id,
        body.razorpay_subscription_id,
        body.razorpay_payment_id,
        body.razorpay_signature,
    )
    return _receipt(session, enrollment)


@router.post("/billing/checkout/confirm")
def confirm_checkout(
    body: Confirmation, request: Request, session: DB, user_id: CurrentUser
) -> ReceiptView:
    return _confirm(session, _settings(request), user_id, body)


@router.post("/billing/link/checkout/confirm")
def confirm_link(body: LinkConfirmation, request: Request, session: DB) -> ReceiptView:
    settings = _settings(request)
    holder = links.read(session, settings, body.token, lock=True)
    return _confirm(session, settings, holder.user_id, body)


@router.post("/billing/receipt")
def receipt(body: ReceiptInput, session: DB) -> ReceiptView:
    enrollment = session.get(RazorpayEnrollment, body.payment_id)
    if enrollment:
        return _receipt(session, enrollment)
    payment = session.get(BillingPayment, body.payment_id)
    if payment is None or payment.kind != "checkout":
        raise HTTPException(404)
    return ReceiptView(
        status=payment.status,
        covers_to=payment.covers_to,  # type: ignore[arg-type]
        autopay=False,
    )


@router.get("/billing/payments")
def payments(session: DB, user_id: CurrentUser) -> PaymentsView:
    rows = session.scalars(
        select(BillingPayment)
        .where(
            BillingPayment.user_id == user_id,
            BillingPayment.status.in_(("pending", "paid", "failed")),
        )
        .order_by(BillingPayment.created_at.desc())
        .limit(24)
    ).all()
    return PaymentsView(
        payments=[
            PaymentView(
                id=row.id,
                kind=row.kind,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                amount_minor=row.amount_minor,
                mode=row.mode,
                autopay=row.mandate_registered or row.kind == "renewal",
                covers_from=row.covers_from,
                covers_to=row.covers_to,
                created_at=row.created_at,
            )
            for row in rows
        ]
    )


@router.post("/billing/autopay/cancel")
def cancel_autopay(request: Request, session: DB, user_id: CurrentUser) -> PlanView:
    settings = _settings(request)
    mandates.turn_off(session, settings, user_id)
    return _plan(session, settings, user_id)


class EventSubscription(BaseModel):
    id: str = Field(pattern=razorpay.SUB_ID)
    plan_id: str = Field(pattern=razorpay.PLAN_ID)


class EventEntity(BaseModel):
    entity: EventSubscription


class EventPayload(BaseModel):
    subscription: EventEntity


class EventEnvelope(BaseModel):
    account_id: str
    event: str


async def _signed_webhook(request: Request) -> tuple[str, EventSubscription] | None:
    settings = _settings(request)
    if not settings.razorpay_account_id or settings.razorpay_webhook_secret is None:
        raise HTTPException(503)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 65_536:
            raise HTTPException(413)
        body.extend(chunk)
    if not razorpay.valid_signature(
        settings.razorpay_webhook_secret.get_secret_value(),
        bytes(body),
        request.headers.get("X-Razorpay-Signature", ""),
    ):
        raise HTTPException(401)
    try:
        event = EventEnvelope.model_validate_json(body)
    except ValidationError:
        raise HTTPException(400) from None
    if event.account_id != settings.razorpay_account_id:
        raise HTTPException(401)
    if event.event not in checkout.WEBHOOK_EVENTS:
        return None
    event_id = request.headers.get("X-Razorpay-Event-Id", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", event_id):
        raise HTTPException(400)
    try:
        return event_id, SubscriptionEnvelope.model_validate_json(body).payload.subscription.entity
    except ValidationError:
        raise HTTPException(400) from None


class SubscriptionEnvelope(BaseModel):
    payload: EventPayload


@router.post("/razorpay/webhook")
def webhook(
    session: DB,
    event: Annotated[tuple[str, EventSubscription] | None, Depends(_signed_webhook)],
) -> dict[str, bool]:
    queued = bool(event and checkout.queue_event(session, event[0], event[1].id, event[1].plan_id))
    logger.info(
        "billing.webhook",
        extra={"outcome": "queued" if queued else "ignored", "provider": "razorpay"},
    )
    return {"ok": True}
