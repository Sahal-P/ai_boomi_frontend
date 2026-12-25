"""Two households on the disposable local database, with every row they make removed afterwards.
Synthetic people, amounts and numbers only."""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from accounts.support import Meta, settings_for
from finboy.core.clock import IST, today_ist
from finboy.core.config import Settings
from finboy.core.errors import ProviderUnavailable
from finboy.db.models.core import User
from finboy.db.models.funds import Fund, FundMember
from finboy.db.models.ledger import Transaction
from finboy.db.models.mail import AuditEvent
from finboy.db.session import build_engine
from finboy.services.accounts import households
from finboy.services.funds import members
from finboy.services.ingestion.hindi_numbers import parse_amount
from finboy.services.whatsapp import pilot, processor
from finboy.services.whatsapp.statement import JOINS, Statement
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


class FundMeta(Meta):
    """The recording fake, with approved templates."""

    def send_template(self, recipient, *, name, language, parameters, quick_replies) -> str:
        self._check(recipient)
        self.log.append(
            {
                "to": recipient,
                "text": None,
                "template": name,
                "language": language,
                "values": list(parameters),
                "buttons": [(key, "") for key in quick_replies],
            }
        )
        return "wamid.out." + uuid4().hex


@pytest.fixture
def chats(monkeypatch) -> Iterator[World]:
    """People on WhatsApp, made by the messages they send; removed afterwards."""
    settings = settings_for(home_fund_enabled=True)
    engine = build_engine(settings)
    world = World(settings, sessionmaker(engine, expire_on_commit=False))
    Meta.log = []
    monkeypatch.setattr(processor, "MetaClient", FundMeta)
    monkeypatch.setenv("FINBOY_EXTRACTION_MODE", "rules")
    monkeypatch.setattr(pilot.statement, "read_statements", by_rules)

    def silent(**_kwargs):
        raise ProviderUnavailable("synthetic")

    monkeypatch.setattr(pilot.speech, "synthesize_speech", silent)
    started = datetime.now(UTC)
    try:
        yield world
    finally:
        with world.pg() as session:
            made = session.scalars(
                select(User.id).where(User.joined_via.is_not(None), User.created_at >= started)
            ).all()
            session.execute(delete(Fund).where(Fund.created_at >= started))
            for user_id in made:
                households.remove_household_data(session, user_id)
                households.remove_sign_in(session, user_id)
                session.execute(delete(AuditEvent).where(AuditEvent.user_id == user_id))
                session.execute(delete(User).where(User.id == user_id))
            session.commit()
        engine.dispose()


# What the two readers, OpenAI's and production's DeepSeek, made of these on 25 December 2026.
# They don't agree on which way the money went, so the Home Fund doesn't go by them.
ONLY_A_NAME = {
    "Arjun 12000": ("spent", None, "other"),
    "അർജുൻ 12000": ("unclear", None, "other"),
    "अर्जुन 12000": ("spent", "अर्जुन", "other"),
    "Arjun 60000": ("spent", "Arjun", "other"),
    "Arjun 12000 പഴച്ചു": ("spent", None, "other"),  # a voice note lost the word for "sent"
    "Amma 46000": ("received", "Amma", "remittance"),
    "home 46000": ("spent", None, "rent"),
    "wife 46000": ("spent", "wife", "remittance"),
}


def by_rules(text: str, _settings: Settings, today: date) -> list[Statement]:
    """What production's reader answers for these short entries, without a model."""
    parts = [part.strip() for part in JOINS.split(text) if part.strip()]
    found = []
    for part in parts:
        amount = parse_amount(part, entry=True)
        got = re.search(r"\bgot\b|കിട്ടി|मिले", part)
        name = re.sub(r"[\d,.]+|\bgot\b", "", part).strip() or None
        if part in ONLY_A_NAME:
            kind, payee, category = ONLY_A_NAME[part]
            found.append(Statement(kind, amount, payee, "unknown", today, category))  # type: ignore[arg-type]
            continue
        category = (
            "health"
            if "medicine" in part
            else "other_income"
            if got
            else "remittance"
            if "uncle" in part
            else "groceries"
        )
        found.append(
            Statement(
                "received" if got else "spent" if amount else "unclear",
                amount,
                name if amount and not got else None,
                "unknown",
                today,
                category,  # type: ignore[arg-type]
            )
        )
    return found
