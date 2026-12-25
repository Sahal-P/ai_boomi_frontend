"""The Home Fund's page (docs/home-fund-round/contract.md).

Every answer is `views.look`, the view the chat and Ask use, so what the payer may see is decided
in one place and nothing private reaches the browser. Joining stays in WhatsApp, from the link one
person forwards to the other. Everything here is 404 while HOME_FUND_ENABLED is off.
"""

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from finboy.api.deps import CurrentUser
from finboy.core.clock import IST, today_ist
from finboy.core.config import Settings
from finboy.core.errors import AccessError
from finboy.core.languages import Language
from finboy.db.models.funds import CURRENCIES
from finboy.db.session import get_session
from finboy.services.billing import mandates
from finboy.services.funds import entries, export, members, topups, views
from finboy.services.funds.members import FundError, Role, Seat
from finboy.services.money.http import MoneyRoute
from finboy.services.money.models import PeriodQuery

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/fund", tags=["home fund"], route_class=MoneyRoute)
DB = Annotated[Session, Depends(get_session)]
# How long the page says that the other person ended the fund.
ENDED_SHOWN = timedelta(days=30)


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    if not settings.home_fund_enabled:
        raise HTTPException(404)
    return settings


On = Annotated[Settings, Depends(_settings)]


class Ended(BaseModel):
    on: date
    by_payer: bool
    by_finboy: bool = False  # support closed it, so neither person did


class FundPage(BaseModel):
    """`fund` is null for someone who isn't in one; `ended` says that the other person closed it."""

    fund: views.FundView | None
    ended: Ended | None = None
    can_invite: bool  # FinBoy's WhatsApp number is set up, so an invitation has somewhere to go


class StartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role
    name: str = Field(min_length=1, max_length=60)


class InviteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Language


class Invitation(BaseModel):
    url: str  # opens WhatsApp's own contact list with the message ready
    message: str
    expires_on: date


class NameInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)


class TopupInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_minor: int = Field(gt=0, le=topups.MAX_MINOR, strict=True)
    day: date
    foreign_amount: Decimal | None = Field(default=None, gt=0, le=10**9, decimal_places=2)
    foreign_currency: str | None = None

    @model_validator(mode="after")
    def _makes_sense(self) -> TopupInput:
        today = today_ist()
        if not today - timedelta(days=366) <= self.day <= today:
            raise ValueError("day")
        if (self.foreign_amount is None) != (self.foreign_currency is None):
            raise ValueError("foreign")
        return self

    @field_validator("foreign_currency")
    @classmethod
    def _known(cls, value: str | None) -> str | None:
        if value is not None and value not in CURRENCIES:
            raise ValueError("currency")
        return value


class Twin(BaseModel):
    """The other person already added the same rupees around then."""

    day: date
    amount_minor: int


class TopupAdded(BaseModel):
    topup_id: UUID
    same_as: Twin | None  # it waits until the person says whether this is the same money
    page: FundPage


class TopupChange(BaseModel):
    """One thing at a time: the right rupees, taking it out or putting it back, or the answer to
    "is this the same money?"."""

    model_config = ConfigDict(extra="forbid")
    amount_minor: int | None = Field(default=None, gt=0, le=topups.MAX_MINOR, strict=True)
    action: Literal["remove", "restore", "same", "both"] | None = None

    @model_validator(mode="after")
    def _one(self) -> TopupChange:
        if (self.amount_minor is None) == (self.action is None):
            raise ValueError("one change")
        return self


class SettingsInput(BaseModel):
    """The payer's messages and limit, or what the home shares; each only for its own side."""

    model_config = ConfigDict(extra="forbid")
    low_alerts: bool | None = None
    weekly: bool | None = None
    low_minor: int | None = Field(default=None, ge=100, le=topups.MAX_MINOR, strict=True)
    low_automatic: bool = False
    shares_categories: bool | None = None
    shares_entries: bool | None = None


class Left(BaseModel):
    page: FundPage
    # What happened to the payer's AutoPay; null at home, who hears nothing about paying.
    autopay: Literal["off", "stopping"] | None = None


class PrivateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    private: bool


class EntryShown(BaseModel):
    home_fund: Literal["paid", "private"]


def _seat(session: Session, settings: Settings, user_id: UUID) -> Seat:
    seat = members.seat_for(session, settings, user_id)
    if seat is None:
        raise AccessError("fund_closed")
    return seat


def _page(
    session: Session, settings: Settings, user_id: UUID, query: PeriodQuery | None = None
) -> FundPage:
    ready = settings.whatsapp_public_number is not None
    seat = members.seat_for(session, settings, user_id)
    if seat is not None:
        spec = query.to_period() if query else None
        return FundPage(fund=views.look(session, settings, seat, spec), can_invite=ready)
    closed = members.last_closed(session, user_id, ENDED_SHOWN)
    ended = (
        Ended(
            on=closed.closed_at.astimezone(IST).date(),
            by_payer=closed.closed_by == "payer",
            by_finboy=closed.closed_by == "admin",
        )
        if closed is not None and closed.closed_at is not None
        else None
    )
    return FundPage(fund=None, ended=ended, can_invite=ready)


@router.get("")
def page(
    settings: On, session: DB, user_id: CurrentUser, query: Annotated[PeriodQuery, Query()]
) -> FundPage:
    return _page(session, settings, user_id, query)


@router.post("")
def start(body: StartInput, settings: On, session: DB, user_id: CurrentUser) -> FundPage:
    name = members.clean_name(body.name)
    if name is None:
        raise AccessError("fund_name")
    try:
        members.rename(members.start(session, user_id, body.role, "page"), name)
    except FundError:
        raise AccessError("in_a_fund") from None
    session.commit()
    logger.info("fund.started", extra={"stage": body.role, "outcome": "page"})
    return _page(session, settings, user_id)


@router.post("/invite")
def invite(body: InviteInput, settings: On, session: DB, user_id: CurrentUser) -> Invitation:
    """A new one-time link. The code is in this answer and nowhere else: only its digest is kept."""
    from finboy.services.whatsapp import fund

    seat = _seat(session, settings, user_id)
    if settings.whatsapp_public_number is None:
        raise AccessError("sign_in_unavailable")
    try:
        made = members.invite(session, settings, seat, body.language)
    except FundError:
        raise AccessError("fund_full") from None
    session.commit()
    logger.info("fund.invited", extra={"stage": seat.role, "outcome": body.language})
    link = fund.join_link(settings.whatsapp_public_number, made.code)
    return Invitation(
        url=fund.share_link(settings.whatsapp_public_number, body.language, made.code),
        message=fund.WORDS[body.language].invitation(link),
        expires_on=made.expires_at.astimezone(IST).date(),
    )


@router.post("/invite/cancel")
def cancel_invites(settings: On, session: DB, user_id: CurrentUser) -> FundPage:
    members.cancel_invites(session, _seat(session, settings, user_id).fund.id)
    session.commit()
    return _page(session, settings, user_id)


@router.patch("/name")
def rename(body: NameInput, settings: On, session: DB, user_id: CurrentUser) -> FundPage:
    name = members.clean_name(body.name)
    if name is None:
        raise AccessError("fund_name")
    members.rename(_seat(session, settings, user_id), name)
    session.commit()
    return _page(session, settings, user_id)


@router.post("/topups")
def add_money(body: TopupInput, settings: On, session: DB, user_id: CurrentUser) -> TopupAdded:
    seat = _seat(session, settings, user_id)
    foreign = (
        topups.Foreign(body.foreign_amount, body.foreign_currency)
        if body.foreign_amount is not None and body.foreign_currency is not None
        else None
    )
    added = topups.add(session, seat, body.amount_minor, body.day, foreign=foreign)
    topup_id = added.topup.id
    same = Twin(day=added.twin.day, amount_minor=added.twin.amount_minor) if added.twin else None
    session.commit()
    logger.info("fund.topup", extra={"stage": seat.role, "outcome": "asked" if same else "page"})
    return TopupAdded(topup_id=topup_id, same_as=same, page=_page(session, settings, user_id))


@router.patch("/topups/{topup_id}")
def change_money(
    topup_id: UUID, body: TopupChange, settings: On, session: DB, user_id: CurrentUser
) -> FundPage:
    """Only money this person added; the other person's stays theirs to fix."""
    seat = _seat(session, settings, user_id)
    topup = topups.get(session, seat.fund.id, topup_id)
    if topup is None or topup.added_by != seat.role:
        raise AccessError("not_found")
    waiting = topup.status == "asked"
    if body.amount_minor is not None and topup.status == "counted":
        topups.amend(session, topup, body.amount_minor)
    elif body.action == "remove" and topup.status == "counted":
        topups.undo(session, seat, topup)
    elif body.action == "restore" and topup.status == "removed":
        topups.restore(session, seat, topup)
    elif body.action == "same" and waiting:
        topups.same_money(session, seat, topup)
    elif body.action == "both" and waiting:
        topups.keep_both(session, seat, topup)
    else:
        raise AccessError("fund_changed")  # another tab or the chat was first
    session.commit()
    return _page(session, settings, user_id)


@router.patch("/settings")
def change_settings(
    body: SettingsInput, settings: On, session: DB, user_id: CurrentUser
) -> FundPage:
    seat = _seat(session, settings, user_id)
    chosen = body.model_dump(exclude_unset=True)
    home_only = {"shares_categories", "shares_entries"}
    if not chosen or (seat.role == "home") != (set(chosen) <= home_only):
        raise AccessError("not_found")
    fund, me = seat.fund, seat.me
    if body.low_alerts is not None:
        fund.low_alerts = body.low_alerts
    if body.weekly is not None:
        fund.weekly = body.weekly
    if body.low_minor is not None or body.low_automatic:
        fund.low_minor = None if body.low_automatic else body.low_minor
        fund.low_told_at = None  # a new limit is worth a message of its own
    if body.shares_categories is not None:
        me.shares_categories = body.shares_categories
    if body.shares_entries is not None:
        me.shares_entries = body.shares_entries
    session.commit()
    return _page(session, settings, user_id)


@router.post("/leave")
def leave(settings: On, session: DB, user_id: CurrentUser) -> Left:
    """Ends the fund for both. Its AutoPay ends too, whoever leaves; only the payer is told."""
    seat = _seat(session, settings, user_id)
    role, payer_id = seat.role, seat.payer.user_id if seat.payer else None
    members.close(session, seat.fund.id, role)
    session.commit()
    logger.info("fund.closed", extra={"stage": role, "outcome": "page"})
    autopay: Literal["off", "stopping"] | None = None
    if payer_id is not None:
        try:
            stopped = mandates.stop_fund(session, settings, payer_id)
            autopay = "off" if stopped else None
        except AccessError:
            session.rollback()
            autopay = "stopping"  # the billing job keeps trying
    return Left(
        page=_page(session, settings, user_id), autopay=autopay if role == "payer" else None
    )


@router.patch("/entries/{transaction_id}")
def set_private(
    transaction_id: UUID, body: PrivateInput, settings: On, session: DB, user_id: CurrentUser
) -> EntryShown:
    """Whether one of the home's own entries is paid from the fund, or private."""
    seat = _seat(session, settings, user_id)
    row = entries.mine(session, seat, transaction_id)
    if row is None or row.status != "confirmed" or not entries.counts(row):
        raise AccessError("not_found")
    entries.set_private(session, seat, row, body.private)
    session.commit()
    return EntryShown(home_fund="private" if body.private else "paid")


@router.get("/export", response_class=Response)
def download(
    settings: On, session: DB, user_id: CurrentUser, query: Annotated[PeriodQuery, Query()]
) -> Response:
    """The month as an Excel file, with the page's own totals. Nothing is stored."""
    seat = _seat(session, settings, user_id)
    view = views.look(session, settings, seat, query.to_period())
    if view.paused or view.period is None:
        raise AccessError("premium_required")
    logger.info("fund.exported", extra={"stage": seat.role})
    return Response(
        content=export.make(view),
        media_type=export.MEDIA_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{export.filename(view)}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
