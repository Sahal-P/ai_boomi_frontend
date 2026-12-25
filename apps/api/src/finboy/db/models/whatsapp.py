"""Consent and transport metadata only. Never add message/answer/audio/image columns: what a
household and FinBoy said lives in `conversation_messages` (docs/conversation-round/contract.md),
only for a household that agreed."""

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from finboy.db.base import Base


class WhatsAppBinding(Base):
    __tablename__ = "whatsapp_bindings"
    __table_args__ = (
        CheckConstraint("language IN ('en','hi','ml')", name="language"),
        CheckConstraint("last_language IN ('en','hi','ml')", name="last_language"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    sender_hash: Mapped[str] = mapped_column(Text, unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    # A language the person chose with a command; NULL means replies follow each message.
    language: Mapped[str | None] = mapped_column(Text)
    # The language FinBoy last replied in, for a message that shows none (a tap, a login code).
    last_language: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_inbound_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Pilot households only: the consent card was accepted / reminders were opted into.
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminders_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Self-serve households only: Fernet copy of the number for opted-in reminder templates.
    encrypted_sender: Mapped[bytes | None] = mapped_column(LargeBinary)
    # The monthly check-in message was opted into (docs/money-manager-round/contract.md).
    checkin_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The coach's nudges were opted into (docs/advisor-round/contract.md, phase 3).
    coach_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The evening check-in (docs/evening-round/contract.md): when it was offered, once ever, and
    # when the household said yes; NULL again after Stop or "evening off".
    evening_offered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evening_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When FinBoy mentioned the Home Fund, once ever (docs/home-fund-round/contract.md).
    fund_offered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WhatsAppReceipt(Base):
    __tablename__ = "whatsapp_receipts"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('text','audio','image','command','button','document')", name="kind"
        ),
        CheckConstraint("language IN ('en','hi','ml')", name="language"),
        CheckConstraint(
            "state IN ('admitted','processing','completed','failed','interrupted','ignored')",
            name="state",
        ),
        CheckConstraint(
            "error_code IN ('provider_unavailable','invalid_audio','assistant_unavailable',"
            "'processing_failed','window_expired','interrupted','disabled','stale_message',"
            "'invalid_image','capture_unavailable','capture_busy','prompt_expired',"
            "'record_changed','amount_unclear','statement_unavailable','signup_full',"
            "'login_expired','usage_limit','web_not_available','invalid_document',"
            "'document_unavailable','premium_required','date_unclear','reply_unclear',"
            "'prompt_answered','prompt_replaced','speech_unavailable','invite_expired')",
            name="error_code",
        ),
        Index("ix_whatsapp_receipts_state_received_at", "state", "received_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    binding_id: Mapped[UUID] = mapped_column(ForeignKey("whatsapp_bindings.id", ondelete="CASCADE"))
    inbound_message_id: Mapped[str] = mapped_column(Text, unique=True)
    content_hash: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(Text)
    provider_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WhatsAppDelivery(Base):
    __tablename__ = "whatsapp_deliveries"
    __table_args__ = (
        UniqueConstraint("receipt_id", "kind"),
        CheckConstraint("kind IN ('text','audio','interactive','reminder','offer')", name="kind"),
        CheckConstraint("state IN ('pending','sending','sent','failed','unknown')", name="state"),
        CheckConstraint("provider_status IN ('sent','delivered','read','failed')", name="status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    receipt_id: Mapped[UUID] = mapped_column(ForeignKey("whatsapp_receipts.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    outbound_message_id: Mapped[str | None] = mapped_column(Text, unique=True)
    provider_status: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WhatsAppPrompt(Base):
    """A button choice FinBoy is waiting for: record IDs and a keyed fingerprint, never text."""

    __tablename__ = "whatsapp_prompts"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('consent','confirm','change_amount','undo','due_paid','due_repeat',"
            "'reminder_opt_in','web_login','link','saved','pick_item','pick_category',"
            "'checkin_opt_in','coach_opt_in','advisor_changes','advisor_undo',"
            "'evening_opt_in','evening','pick_group','drop_personal','clear_day',"
            "'first_evening','stop_autopay','fund_start','fund_name','fund_language','fund_join',"
            "'fund_topup','fund_same','fund_entry','fund_amount','fund_menu','fund_limit',"
            "'fund_leave','fund_entries')",
            name="purpose",
        ),
        CheckConstraint("state IN ('open','answered','expired','superseded')", name="state"),
        Index("ix_whatsapp_prompts_binding_id_state", "binding_id", "state"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    binding_id: Mapped[UUID] = mapped_column(ForeignKey("whatsapp_bindings.id", ondelete="CASCADE"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(Text)
    transaction_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    commitment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("commitments.id", ondelete="CASCADE"), index=True
    )
    decision_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("review_decisions.id", ondelete="CASCADE"), index=True
    )
    login_request_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("login_requests.id", ondelete="CASCADE"), index=True
    )
    # The advisor's proposed or applied changes this card applies or undoes
    # (docs/advisor-edits-round/contract.md).
    change_set_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("record_change_sets.id", ondelete="CASCADE"), index=True
    )
    # The Home Fund, invitation or money added a card is about (docs/home-fund-round).
    fund_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("funds.id", ondelete="CASCADE"), index=True
    )
    fund_invite_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("fund_invites.id", ondelete="CASCADE"), index=True
    )
    fund_topup_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("fund_topups.id", ondelete="CASCADE"), index=True
    )
    # The message of several saved items this item's card belongs to (its "Undo all").
    group_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("whatsapp_prompts.id", ondelete="CASCADE"), index=True
    )
    fingerprint: Mapped[str | None] = mapped_column(Text)
    # The WhatsApp message that carried this card, so a swipe-reply to it finds it.
    outbound_message_id: Mapped[str | None] = mapped_column(Text, index=True)
    state: Mapped[str] = mapped_column(Text, server_default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WhatsAppReminder(Base):
    """One opted-in due reminder send; unique per due and kind so it is never sent twice."""

    __tablename__ = "whatsapp_reminders"
    __table_args__ = (
        UniqueConstraint("commitment_id", "kind"),
        CheckConstraint("kind IN ('two_days','due_day')", name="kind"),
        CheckConstraint("state IN ('sending','sent','failed','unknown')", name="state"),
        CheckConstraint("provider_status IN ('sent','delivered','read','failed')", name="status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    binding_id: Mapped[UUID] = mapped_column(ForeignKey("whatsapp_bindings.id", ondelete="CASCADE"))
    commitment_id: Mapped[UUID] = mapped_column(ForeignKey("commitments.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    outbound_message_id: Mapped[str | None] = mapped_column(Text, unique=True)
    provider_status: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WhatsAppCheckin(Base):
    """One opted-in monthly check-in send; unique per household number and month."""

    __tablename__ = "whatsapp_checkins"
    __table_args__ = (
        UniqueConstraint("binding_id", "month"),
        CheckConstraint("state IN ('sending','sent','failed','unknown')", name="state"),
        CheckConstraint("provider_status IN ('sent','delivered','read','failed')", name="status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    binding_id: Mapped[UUID] = mapped_column(ForeignKey("whatsapp_bindings.id", ondelete="CASCADE"))
    # The first day of the month the check-in summarised.
    month: Mapped[date] = mapped_column(Date)
    state: Mapped[str] = mapped_column(Text)
    outbound_message_id: Mapped[str | None] = mapped_column(Text, unique=True)
    provider_status: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WhatsAppEveningSend(Base):
    """One message FinBoy sends by itself: an evening check-in, Sunday's week summary in its place
    (docs/evening-round), a new household's first evening (docs/day-two-round), or the Home Fund's
    running-low and weekly messages to its payer (docs/home-fund-round). Unique per household
    number and day, written before the send, so nobody gets two a day."""

    __tablename__ = "whatsapp_evening_sends"
    __table_args__ = (
        UniqueConstraint("binding_id", "day"),
        CheckConstraint(
            "kind IN ('evening','weekly','first','fund_joined','fund_low','fund_week')",
            name="kind",
        ),
        CheckConstraint("via IN ('message','template')", name="via"),
        CheckConstraint("state IN ('sending','sent','failed','unknown')", name="state"),
        CheckConstraint("provider_status IN ('sent','delivered','read','failed')", name="status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    binding_id: Mapped[UUID] = mapped_column(ForeignKey("whatsapp_bindings.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(Text)
    via: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    outbound_message_id: Mapped[str | None] = mapped_column(Text, unique=True)
    provider_status: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
