"""What the watch job last found (docs/safety-net-round/contract.md): one row per check, holding
states, counts and times only."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from finboy.db.base import Base


class WatchCheck(Base):
    __tablename__ = "watch_checks"
    __table_args__ = (
        CheckConstraint(
            "name IN ('replies','token','evening','fund','backup','voice','entries','places')",
            name="name",
        ),
        CheckConstraint("state IN ('ok','soon','urgent','failing')", name="state"),
        CheckConstraint("told IN ('soon','urgent','failing')", name="told"),
    )

    name: Mapped[str] = mapped_column(Text, primary_key=True)
    state: Mapped[str] = mapped_column(Text)
    # When this state began, and when it was last looked at.
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The last message that got through, evening run or off-server copy.
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The token's end, and how many messages in a row got no reply.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failures: Mapped[int | None] = mapped_column(Integer)
    # The problem the owner was last emailed about, until it is over.
    told: Mapped[str | None] = mapped_column(Text)
    told_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
