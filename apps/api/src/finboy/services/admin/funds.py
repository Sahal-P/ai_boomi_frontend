"""Home Funds as an admin sees them (docs/home-fund-round/contract.md): who is in one, how each
person came, the invitations and whether the payer's side is open.

Enough to answer "why can't they see our fund?", and nothing about the money: no amount, balance,
category or entry is read here, except to count whether a home still adds any.
"""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, aliased

from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.db.models.billing import BillingPayment, Subscription
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundInvite, FundMember
from finboy.db.models.ledger import Transaction
from finboy.db.models.visits import SignupVisit
from finboy.services.admin.views import (
    FundInviteRow,
    FundPerson,
    FundState,
    FundSummary,
    GrowthFunds,
)
from finboy.services.billing.plans import PRODUCTS
from finboy.services.funds import access, members

INVITES = 5
FOUR_WEEKS = timedelta(days=28)
PAGES = ("/home-fund", "/ml/home-fund")


def summary(
    session: Session, settings: Settings, user_id: UUID, now: datetime
) -> FundSummary | None:
    """This household's open fund, or the last one it was in."""
    row = session.execute(
        select(Fund, FundMember)
        .join(FundMember, FundMember.fund_id == Fund.id)
        .where(FundMember.user_id == user_id)
        .order_by(FundMember.left_at.is_not(None), Fund.created_at.desc())
        .limit(1)
    ).first()
    if row is None:
        return None
    fund, me = row
    people = session.execute(
        select(FundMember, User.display_name)
        .join(User, User.id == FundMember.user_id)
        .where(FundMember.fund_id == fund.id)
        .order_by(FundMember.joined_at)
    ).all()
    home = next((person for person, _ in people if person.role == "home"), None)
    invites = session.scalars(
        select(FundInvite)
        .where(FundInvite.fund_id == fund.id)
        .order_by(FundInvite.created_at.desc())
        .limit(INVITES)
    )
    return FundSummary(
        role=me.role,  # type: ignore[arg-type]
        state=_state(session, settings, fund, now),
        source=fund.source,  # type: ignore[arg-type]
        started_at=fund.created_at,
        closed_at=fund.closed_at,
        closed_by=fund.closed_by,  # type: ignore[arg-type]
        free=fund.free,
        people=[
            FundPerson(
                household_id=person.user_id,
                short_id=person.user_id.hex[:8],
                name=name,
                role=person.role,  # type: ignore[arg-type]
                joined_at=person.joined_at,
                left_at=person.left_at,
            )
            for person, name in people
        ],
        invites=[
            FundInviteRow(
                state=_invite_state(item, now), created_at=item.created_at, until=item.expires_at
            )
            for item in invites
        ],
        shares_categories=home.shares_categories if home else None,
        shares_entries=home.shares_entries if home else None,
        low_messages=fund.low_alerts,
        weekly_messages=fund.weekly,
        last_weekly_at=fund.week_told_at,
    )


def _state(session: Session, settings: Settings, fund: Fund, now: datetime) -> FundState:
    if fund.closed_at is not None:
        return "closed"
    payer = session.scalar(
        select(FundMember.user_id).where(
            FundMember.fund_id == fund.id,
            FundMember.role == "payer",
            FundMember.left_at.is_(None),
        )
    )
    seat = members.seat(session, payer) if payer is not None else None
    if seat is None or seat.other is None:
        return "waiting"
    return access.for_payer(session, settings, seat, now).state


def _invite_state(invite: FundInvite, now: datetime):
    if invite.used_at is not None:
        return "used"
    if invite.cancelled_at is not None:
        return "cancelled"
    return "open" if invite.expires_at > now else "expired"


def growth(session: Session, since: datetime, now: datetime) -> GrowthFunds:
    """Funds started since then, and how far each has come by now. The owner's own don't count."""
    payer, home = aliased(FundMember), aliased(FundMember)
    owners = select(FundMember.fund_id).where(FundMember.user_id == LOCAL_USER_ID)
    # Still used after four weeks: the home added something from the 22nd day on.
    later = (
        exists()
        .where(
            Transaction.fund_id == Fund.id,
            Transaction.created_at
            >= func.greatest(payer.joined_at, home.joined_at) + timedelta(days=21),
        )
        .correlate(Fund, payer, home)
    )
    paid = (
        exists()
        .where(
            BillingPayment.user_id == payer.user_id,
            BillingPayment.status == "paid",
            BillingPayment.amount_minor.in_(
                [item.price_minor for name, item in PRODUCTS.items() if name != "premium"]
            ),
            BillingPayment.created_at >= Fund.created_at,
        )
        .correlate(Fund, payer)
    )
    invited = (
        exists()
        .where(FundInvite.fund_id == Fund.id, FundInvite.used_by == payer.user_id)
        .correlate(Fund, payer)
    )
    rows = session.execute(
        select(
            Fund.source,
            payer.user_id,
            func.greatest(payer.joined_at, home.joined_at),
            home.user_id,
            later,
            paid,
            invited,
            Subscription.fund_free_until.is_not(None) | (Subscription.product == "home_fund"),
        )
        .outerjoin(payer, (payer.fund_id == Fund.id) & (payer.role == "payer"))
        .outerjoin(home, (home.fund_id == Fund.id) & (home.role == "home"))
        .outerjoin(Subscription, Subscription.user_id == payer.user_id)
        .where(Fund.created_at >= since, Fund.id.not_in(owners))
    ).all()
    both = [row for row in rows if row[1] is not None and row[3] is not None]
    old = [row for row in both if row[2] <= now - FOUR_WEEKS]
    came = {"page": 0, "chat": 0, "offer": 0, "invitation": 0}
    for source, payer_id, _, _, _, _, by_invitation, _ in rows:
        if payer_id is not None:
            came["invitation" if by_invitation else source] += 1
    opened, tapped = session.execute(
        select(func.count(), func.count(SignupVisit.tapped_at)).where(
            SignupVisit.landing.in_(PAGES), SignupVisit.created_at >= since
        )
    ).one()
    return GrowthFunds(
        page_opened=opened,
        page_tapped=tapped,
        started=len(rows),
        joined=len(both),
        four_weeks_over=len(old),
        still_logging=sum(1 for row in old if row[4]),
        set_up=sum(1 for row in rows if row[7]),
        paid=sum(1 for row in rows if row[5]),
        payers_from=came,
    )
