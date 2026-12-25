"""The Home Fund (docs/home-fund-round/contract.md): one balance shared by someone who sends money
home (the `payer`) and the person at home who spends it (the `home`).

The fund sits beside the home's own diary: its entries stay the home's records and only point here
(`transactions.fund_id`). Money sent is never an entry, so it can't be counted as spending. An open
membership is one without `left_at`; closing a fund ends both. Invitation codes are kept only as a
keyed digest. FinBoy records what was sent and spent; it never holds or moves money.
"""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from finboy.db.base import Base

ROLES = "'payer','home'"
OPEN = "left_at IS NULL"
# The currencies someone abroad may name beside the rupees; rupees alone are ever counted.
CURRENCIES = (
    "AED",
    "SAR",
    "QAR",
    "KWD",
    "BHD",
    "OMR",
    "USD",
    "GBP",
    "EUR",
    "CAD",
    "AUD",
    "NZD",
    "SGD",
    "MYR",
)


class Fund(Base):
    __tablename__ = "funds"
    __table_args__ = (
        CheckConstraint("source IN ('chat','page','offer')", name="source"),
        CheckConstraint("low_minor > 0 AND low_minor <= 1000000000", name="low_minor"),
        CheckConstraint("closed_by IN ('payer','home','admin')", name="closed_by"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # How it began: typed in the chat, from the public page, or after FinBoy mentioned it once.
    source: Mapped[str] = mapped_column(Text)
    # The payer's own "running low" limit; NULL is the automatic one (services/funds/totals.py).
    low_minor: Mapped[int | None] = mapped_column(BigInteger)
    low_alerts: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    weekly: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    # Included for free by an admin.
    free: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # When the running-low message went out; money added clears it, so it comes once per top-up.
    low_told_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the payer's first weekly summary went out: their free look lasts until then.
    week_told_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the payer was first shown the card that starts the free month.
    start_told_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[str | None] = mapped_column(Text)


class FundMember(Base):
    """Who is in a fund, what the other person calls them, and what the home shares."""

    __tablename__ = "fund_members"
    __table_args__ = (
        CheckConstraint(f"role IN ({ROLES})", name="role"),
        CheckConstraint("length(name) BETWEEN 1 AND 24", name="name"),
        # One open fund per person, and one payer and one home per fund.
        Index(
            "uq_fund_members_open_user",
            "user_id",
            unique=True,
            postgresql_where=text(OPEN),
            sqlite_where=text(OPEN),
        ),
        Index(
            "uq_fund_members_open_role",
            "fund_id",
            "role",
            unique=True,
            postgresql_where=text(OPEN),
            sqlite_where=text(OPEN),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    fund_id: Mapped[UUID] = mapped_column(ForeignKey("funds.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(Text)
    # The name the other person sees, as this person typed it.
    name: Mapped[str | None] = mapped_column(Text)
    # Only the home's row uses these: what the payer may see besides added, spent and left.
    shares_categories: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    shares_entries: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When this person was told, once, that someone else ended the fund.
    ended_told_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FundInvite(Base):
    """A one-time invitation the inviter forwards themselves. Only a keyed digest of its code is
    kept, so a lost one can't be read back: a new one is made instead."""

    __tablename__ = "fund_invites"
    __table_args__ = (
        CheckConstraint(f"role IN ({ROLES})", name="role"),
        CheckConstraint("language IN ('en','hi','ml')", name="language"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    fund_id: Mapped[UUID] = mapped_column(ForeignKey("funds.id", ondelete="CASCADE"), index=True)
    # The role the invited person takes, and the language their invitation is written in.
    role: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    code_digest: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    used_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FundTopup(Base):
    """Money sent home. `asked` waits for "is this the same money?" and counts nowhere."""

    __tablename__ = "fund_topups"
    __table_args__ = (
        CheckConstraint(f"added_by IN ({ROLES})", name="added_by"),
        CheckConstraint("status IN ('counted','asked','removed')", name="status"),
        CheckConstraint("amount_minor > 0 AND amount_minor <= 1000000000", name="amount_minor"),
        CheckConstraint(
            "foreign_currency IN (" + ",".join(f"'{code}'" for code in CURRENCIES) + ")",
            name="foreign_currency",
        ),
        CheckConstraint(
            "(foreign_amount IS NULL) = (foreign_currency IS NULL)", name="foreign_pair"
        ),
        Index("ix_fund_topups_fund_id_day", "fund_id", "day"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    fund_id: Mapped[UUID] = mapped_column(ForeignKey("funds.id", ondelete="CASCADE"))
    added_by: Mapped[str] = mapped_column(Text)
    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    day: Mapped[date] = mapped_column(Date)
    # What was sent abroad ("2000 AED"), kept as a note beside the rupees.
    foreign_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    foreign_currency: Mapped[str | None] = mapped_column(Text)
    # Each person's own entry for the same money (a screenshot, a statement row), which is marked
    # as a transfer so it counts neither as the payer's spending nor as the home's income.
    sent_entry_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"), index=True
    )
    received_entry_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(Text, server_default="counted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
