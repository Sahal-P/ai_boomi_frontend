"""Pin the first payment date the customer saw before opening Razorpay."""

from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel

from finboy.core.access import session_key
from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.db.models.billing import RazorpayEnrollment
from finboy.services.billing.plans import TRIAL

OFFER_WINDOW = timedelta(hours=2)
PREFIX = "finboy:trial:v1"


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
