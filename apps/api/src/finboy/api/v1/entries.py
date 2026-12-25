"""Quick add: enter details directly or preview a typed or spoken sentence.

docs/signup-round/contract.md. The sentence is read once and never stored. Save is the explicit
confirmation, it goes through the same pipeline and versioned decision as everything else, and it
can be undone.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update

from finboy.api.deps import DB, CurrentUser
from finboy.core.clock import now_ist, today_ist
from finboy.core.errors import error_response
from finboy.db.models.core import User
from finboy.db.models.ledger import Commitment, Transaction
from finboy.services.accounts import usage
from finboy.services.funds import members, said
from finboy.services.ingestion.types import Category
from finboy.services.money import merchants, personal_categories
from finboy.services.money.models import Correction
from finboy.services.ux.decisions import DecisionRequest, decide
from finboy.services.ux.state import data_version
from finboy.services.whatsapp import capture, statement

router = APIRouter(prefix="/entries", tags=["entries"])


class EntryText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=500)


class SentHome(BaseModel):
    """ "sent 2000 AED home (46000)" by someone in a Home Fund: money for the fund, not an entry."""

    amount_minor: int | None  # None: only the amount abroad was said
    day: date
    foreign_amount: Decimal | None = None
    foreign_currency: str | None = None


class EntryPreview(BaseModel):
    # home_fund and cash only for someone in a Home Fund (docs/home-fund-round/contract.md).
    kind: Literal["spent", "received", "due", "question", "unclear", "home_fund", "cash"]
    amount_minor: int | None = None
    counterparty: str | None = None
    category: Category = "other"
    day: date | None = None
    due_date: date | None = None
    label: str | None = None
    private: bool = False  # they said "personal"
    sent_home: SentHome | None = None


class EntrySave(BaseModel):
    """The details the person chose to save, with or without a preview."""

    model_config = ConfigDict(extra="forbid")
    kind: Literal["spent", "received", "due"]
    amount_minor: int = Field(gt=0, le=10**9, strict=True)  # at most ₹1 crore
    counterparty: str | None = Field(default=None, min_length=1, max_length=60)
    category: Category = "other"
    day: date | None = None
    due_date: date | None = None
    label: str | None = Field(default=None, min_length=1, max_length=60)
    # At home in a Home Fund: not paid from it, and the other person never sees it.
    private: bool = False

    @model_validator(mode="after")
    def dates_make_sense(self) -> EntrySave:
        today = today_ist()
        for text in (self.counterparty, self.label):
            if text is not None and (not text.strip() or any(ord(c) < 32 for c in text)):
                raise ValueError("Names must be plain text")
        if self.kind == "due":
            if self.due_date is None or not today <= self.due_date <= today + timedelta(days=366):
                raise ValueError("A due needs a date within the next year")
        elif self.day is None or not today - timedelta(days=366) <= self.day <= today:
            raise ValueError("Money moved on a day within the last year")
        return self


class EntrySaved(BaseModel):
    kind: Literal["record", "due"]
    transaction_id: UUID | None = None
    decision_id: UUID | None = None
    obligation_id: UUID | None = None
    data_version: str


@router.post("/preview")
def preview(body: EntryText, request: Request, session: DB, user_id: CurrentUser) -> EntryPreview:
    settings = request.app.state.settings
    text, private = body.text, False
    seat = members.seat_for(session, settings, user_id)
    if seat is not None:
        # By the rules the chat uses, before the reader: none of this is an entry.
        name = members.shown_name(session, seat.other) if seat.other else None
        found = said.sent(text, today_ist(), role=seat.role, names=(name,) if name else ())
        if found is not None:
            return EntryPreview(
                kind="home_fund",
                sent_home=SentHome(
                    amount_minor=found.amount_minor,
                    day=found.day,
                    foreign_amount=found.foreign.amount if found.foreign else None,
                    foreign_currency=found.foreign.currency if found.foreign else None,
                ),
            )
        if seat.role == "home":
            if said.cash_out(text, today_ist()):
                return EntryPreview(kind="cash")
            rest = said.private(text)
            text, private = rest or text, rest is not None
    usage.use(session, settings, user_id, "ai")
    reading = statement.read_statement(text, settings, today_ist())
    if reading.kind in {"budget", "goal", "holding"}:
        # Budgets and the savings goal are set on the Overview, not through quick add, and money
        # in hand is never an entry.
        reading = statement.Statement("unclear")
    # The category this household last chose for the payee comes first (merchant memory), and
    # the name it gave the payee (docs/advisor-edits-round/contract.md).
    remembered = merchants.remembered(session, user_id, reading.counterparty)
    name = merchants.remembered_name(session, user_id, reading.counterparty)
    return EntryPreview(
        kind=reading.kind,  # type: ignore[arg-type]
        amount_minor=reading.amount_minor,
        counterparty=name if name and reading.kind != "due" else reading.counterparty,
        category=remembered if remembered and reading.kind != "due" else reading.category,
        day=reading.day,
        due_date=reading.due_date,
        label=reading.label,
        private=private,
    )


@router.post("", response_model=EntrySaved)
def save(
    body: EntrySave, request: Request, session: DB, user_id: CurrentUser
) -> EntrySaved | JSONResponse:
    if body.kind == "due":
        row = Commitment(
            id=uuid4(),
            user_id=user_id,
            kind="loan",
            label=(body.label or body.counterparty or "Payment").strip(),
            amount_minor=body.amount_minor,
            due_date=body.due_date,
            status="upcoming",
            confidence=Decimal("1.000"),
            user_resolved=False,
        )
        session.add(row)
        session.execute(
            update(User).where(User.id == user_id).values(data_version=User.data_version + 1)
        )
        session.commit()
        return EntrySaved(
            kind="due", obligation_id=row.id, data_version=data_version(session, user_id)
        )
    session.rollback()  # the import pipeline commits through its own sessions
    now = now_ist()
    result = capture.record_entry(
        request.app.state.engine,
        request.app.state.settings,
        user_id=user_id,
        entry_id="entry:" + uuid4().hex,
        entry=statement.Statement(
            body.kind,
            body.amount_minor,
            body.counterparty,
            day=body.day,
            category=body.category,
        ),
        received_at=now,
        private=body.private,
    )
    if result.outcome == "busy":
        return error_response(
            request, 409, "entry_busy", "FinBoy is still saving your last entry. Try again."
        )
    row = (
        session.scalar(
            select(Transaction).where(
                Transaction.id == result.transaction_id, Transaction.user_id == user_id
            )
        )
        if result.transaction_id
        else None
    )
    if row is None or row.status != "needs_review":
        return error_response(
            request, 503, "entry_unavailable", "This entry couldn't be saved. Nothing was added."
        )
    # Save is the person's confirmation; keep their category if the pipeline chose another, with
    # the household's own name for the payee when it is in that group (personal categories).
    personal_id = merchants.remembered_personal(session, user_id, row.merchant)
    personal = personal_categories.get(session, user_id, personal_id) if personal_id else None
    if personal is not None and personal.category == body.category:
        correction: Correction | None = Correction(personal_category_id=personal.id)
    else:
        correction = Correction(category=body.category) if row.category != body.category else None
    decided = decide(
        session,
        user_id=user_id,
        transaction_id=row.id,
        request=DecisionRequest(
            action="confirm",
            correction=correction,
            expected_version=data_version(session, user_id),
        ),
    )
    return EntrySaved(
        kind="record",
        transaction_id=row.id,
        decision_id=decided.decision_id,
        data_version=decided.data_version,
    )
