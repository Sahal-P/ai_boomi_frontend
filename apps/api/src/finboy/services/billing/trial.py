"""Pin the first payment date the customer saw before opening Razorpay: for the ₹99 trial, and
for a Home Fund, whose 30 free days come once per payer (docs/home-fund-round/contract.md)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel

from finboy.core.access import session_key
from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import RazorpayEnrollment
from finboy.services.billing.plans import PRODUCTS, TRIAL, Plan, covered_until

OFFER_WINDOW = timedelta(hours=2)
PREFIX = "finboy:trial:v1"
FUND_PREFIX = "finboy:fund:v1"


class TrialOffer(BaseModel):
    token: str
    expires_at: datetime
    first_charge_at: datetime


def issue(
    settings: Settings, user_id: UUID, now: datetime, enrollment: RazorpayEnrollment | None
) -> TrialOffer:
    # Keep the date already shown for an open offer, including across tabs.
    if enrollment and enrollment.starts_trial and enrollment.expires_at > now:
        expires_at = enrollment.expires_at
    else:
        expires_at = datetime.fromtimestamp(ceil((now + OFFER_WINDOW).timestamp()), UTC)
    payload = f"{PREFIX}|{user_id}|{int(expires_at.timestamp())}".encode()
    return TrialOffer(
        token=Fernet(session_key(settings)).encrypt(payload).decode(),
        expires_at=expires_at,
        first_charge_at=expires_at + TRIAL,
    )


def read(settings: Settings, user_id: UUID, token: str, now: datetime) -> datetime:
    try:
        if not token or len(token) > 512:
            raise ValueError
        payload = Fernet(session_key(settings)).decrypt(token.encode("ascii")).decode("ascii")
        prefix, subject, expires = payload.split("|")
        end = datetime.fromtimestamp(int(expires), UTC)
        if (
            prefix != PREFIX
            or UUID(subject) != user_id
            or not now < end <= now + OFFER_WINDOW + timedelta(seconds=1)
        ):
            raise ValueError
        return end
    except InvalidToken, ValueError, OverflowError, UnicodeError:
        raise AccessError("trial_offer_expired") from None


class FundOffer(BaseModel):
    """What the payer of a Home Fund is shown before Razorpay's window opens."""

    token: str
    expires_at: datetime
    free_month: bool
    first_charge_at: datetime | None  # None: the first payment is taken at once
    month_minor: int = PRODUCTS["fund_month"].price_minor
    year_minor: int = PRODUCTS["fund_year"].price_minor


@dataclass(frozen=True)
class FundQuote:
    expires_at: datetime
    free_month: bool
    first_charge_at: datetime | None


def fund_quote(plan: Plan, now: datetime, enrollment: RazorpayEnrollment | None) -> FundQuote:
    """30 free days once per payer, then the price; never a payment inside time they already
    have. The date already shown for an open offer stays, including across tabs."""
    free = plan.fund_free_until is None
    if (
        enrollment is not None
        and enrollment.status == "created"
        and enrollment.expires_at > now
        and enrollment.starts_trial == free
    ):
        return FundQuote(enrollment.expires_at, free, enrollment.first_charge_at)
    expires = datetime.fromtimestamp(ceil((now + OFFER_WINDOW).timestamp()), UTC)
    first = expires + TRIAL if free else None
    covered = covered_until(plan, now)
    if covered is not None:
        end = datetime.fromtimestamp(ceil(covered.timestamp()), UTC)
        # Time that runs out while the page is open: the payment waits for the offer to end.
        first = max(first or expires, end)
    return FundQuote(expires, free, first)


def issue_fund(
    settings: Settings,
    user_id: UUID,
    plan: Plan,
    now: datetime,
    enrollment: RazorpayEnrollment | None,
) -> FundOffer:
    quote = fund_quote(plan, now, enrollment)
    first = int(quote.first_charge_at.timestamp()) if quote.first_charge_at else 0
    expires = int(quote.expires_at.timestamp())
    payload = f"{FUND_PREFIX}|{user_id}|{expires}|{int(quote.free_month)}|{first}".encode()
    return FundOffer(
        token=Fernet(session_key(settings)).encrypt(payload).decode(),
        expires_at=quote.expires_at,
        free_month=quote.free_month,
        first_charge_at=quote.first_charge_at,
    )


def read_fund(settings: Settings, user_id: UUID, token: str, now: datetime) -> FundQuote:
    try:
        if not token or len(token) > 512:
            raise ValueError
        payload = Fernet(session_key(settings)).decrypt(token.encode("ascii")).decode("ascii")
        prefix, subject, expires, free, first = payload.split("|")
        end = datetime.fromtimestamp(int(expires), UTC)
        if (
            prefix != FUND_PREFIX
            or UUID(subject) != user_id
            or not now < end <= now + OFFER_WINDOW + timedelta(seconds=1)
        ):
            raise ValueError
        charge = datetime.fromtimestamp(int(first), UTC) if int(first) else None
        return FundQuote(end, free == "1", charge)
    except InvalidToken, ValueError, OverflowError, UnicodeError:
        raise AccessError("trial_offer_expired") from None
