"""Household money settings: monthly budgets, the categories it chose for payees and the
categories it named itself.

docs/money-manager-round/contract.md. Both are set by the household itself; neither stores message
text. Erasure removes them with the household's records (services/accounts/households.py).
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from finboy.db.base import Base

# The spending categories of the closed list (services/ingestion/types.py) plus "total" for all
# spending. Income categories have no budget.
BUDGET_CATEGORIES = (
    "'total','rent','food_dining','groceries','transport','shopping','utilities',"
    "'subscriptions','travel','health','education','investments','loan_emi','fees','farming',"
    "'livestock','phone_recharge','family_events','work','friends','remittance','other'"
)
CATEGORIES = (
    "'salary','other_income','rent','food_dining','groceries','transport','shopping','utilities',"
    "'subscriptions','travel','health','education','investments','loan_emi','fees','transfer',"
    "'farming','livestock','phone_recharge','family_events','work','friends','remittance','wages',"
    "'farm_sales','govt_benefit','other'"
)


class Budget(Base):
    """A monthly spending limit for one category, or for all spending ("total")."""

    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint(f"category IN ({BUDGET_CATEGORIES})", name="category"),
        CheckConstraint("limit_minor > 0 AND limit_minor <= 1000000000", name="limit_minor"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    category: Mapped[str] = mapped_column(Text, primary_key=True)
    limit_minor: Mapped[int] = mapped_column(BigInteger)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MerchantCategory(Base):
    """What a household chose for a payee, applied to that payee's next entries: its category,
    and since the advisor edits round the name it goes by (either may be unset)."""

    __tablename__ = "merchant_categories"
    __table_args__ = (
        CheckConstraint(f"category IN ({CATEGORIES})", name="category"),
        CheckConstraint(
            "category IS NOT NULL OR display_name IS NOT NULL", name="remembers_something"
        ),
        CheckConstraint("length(display_name) BETWEEN 1 AND 60", name="display_name"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # services/money/merchants.py: case-folded, spaces collapsed, at most 80 characters.
    merchant_key: Mapped[str] = mapped_column(Text, primary_key=True)
    category: Mapped[str | None] = mapped_column(Text)
    display_name: Mapped[str | None] = mapped_column(Text)
    # The household's own name for this payee's entries; `category` is then that name's group.
    personal_category_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("personal_categories.id", ondelete="SET NULL"), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PersonalCategory(Base):
    """A category a household named itself ("kuri"), counted under one main category, its group.

    docs/personal-categories/contract.md: created on WhatsApp, renamed, regrouped or removed on the
    website, at most ten per household. Removing one leaves its records under their group.
    """

    __tablename__ = "personal_categories"
    __table_args__ = (
        CheckConstraint(f"category IN ({CATEGORIES})", name="category"),
        CheckConstraint("number BETWEEN 1 AND 10", name="number"),
        CheckConstraint("length(name) BETWEEN 1 AND 24", name="name"),
        CheckConstraint("length(name_key) BETWEEN 1 AND 48", name="name_key"),
        UniqueConstraint("user_id", "number", name="uq_personal_categories_user_number"),
        UniqueConstraint("user_id", "name_key", name="uq_personal_categories_user_name"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # 1-10, stable while the name exists: WhatsApp list rows carry it as `own_<number>`.
    number: Mapped[int] = mapped_column(SmallInteger)
    name: Mapped[str] = mapped_column(Text)
    # services/money/personal_categories.key: NFC, atomic chillus, case-folded.
    name_key: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
