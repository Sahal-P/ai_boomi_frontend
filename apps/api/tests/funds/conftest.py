"""Two households on the disposable local database, with every row they make removed afterwards.
Synthetic people, amounts and numbers only."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from accounts.support import settings_for
from finboy.core.clock import IST, today_ist
from finboy.core.config import Settings
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundMember
from finboy.db.models.ledger import Transaction
from finboy.db.models.mail import AuditEvent
from finboy.db.session import build_engine
from finboy.services.accounts import households
from finboy.services.funds import members
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker


@dataclass
class World:
    settings: Settings
    pg: sessionmaker
    made: list[UUID] = field(default_factory=list)

    def person(self, name: str | None = None, *, days_ago: int = 0) -> UUID:
        with self.pg() as session:
            joined = datetime.now(UTC) - timedelta(days=days_ago)
            user = User(id=uuid4(), display_name=name, joined_via="whatsapp", consented_at=joined)
            session.add(user)
            session.commit()
            self.made.append(user.id)
            return user.id

    def fund(self, payer: UUID, home: UUID) -> UUID:
        """A fund both have joined, as the chat would leave it."""
        with self.pg() as session:
            seat = members.start(session, payer, "payer", "chat")
            found = members.invite(session, self.settings, seat, "en")
            members.join(session, found.id, home)
            session.commit()
            return seat.fund.id

    def spend(
        self,
        user: UUID,
        rupees: int,
        *,
        fund: UUID | None,
        category: str = "groceries",
        day: date | None = None,
        status: str = "confirmed",
        direction: str = "out",
        kind: str = "purchase",
        merchant: str = "Corner shop",
    ) -> UUID:
        with self.pg() as session:
            row = Transaction(
                id=uuid4(),
                user_id=user,
                direction=direction,
                kind=kind,
                amount_minor=rupees * 100,
                merchant=merchant,
                category=category,
                occurred_at=datetime.combine(day or today_ist(), time(12), IST),
                confidence=Decimal("1.000"),
                confidence_factors={},
                status=status,
                fingerprint=uuid4().hex,
                fund_id=fund,
            )
            session.add(row)
            session.commit()
            return row.id


@pytest.fixture
def world() -> Iterator[World]:
    settings = settings_for(home_fund_enabled=True)
    engine = build_engine(settings)
    world = World(settings, sessionmaker(engine, expire_on_commit=False))
    try:
        yield world
    finally:
        with world.pg() as session:
            funds = session.scalars(
                select(FundMember.fund_id).where(FundMember.user_id.in_(world.made))
            ).all()
            for user_id in world.made:
                households.remove_household_data(session, user_id)
                households.remove_sign_in(session, user_id)
                session.execute(delete(AuditEvent).where(AuditEvent.user_id == user_id))
            session.execute(delete(Fund).where(Fund.id.in_(funds)))
            for user_id in world.made:
                session.execute(delete(User).where(User.id == user_id))
            session.commit()
        engine.dispose()
