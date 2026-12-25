"""Everything the admin panel can show (docs/admin-round/contract.md): who each household is,
fixed codes, dates and counts.

These models are the boundary. Since the names and search round (docs/names-search-round), an
admin sees a household's name, phone number and email. Since the conversation round
(docs/conversation-round/contract.md), `MessageRow` and `MessagePage` carry the kept messages of
households that agreed: what they and FinBoy said, transcripts, and whether a voice note or photo
can be opened. No other model has a field for an amount of a household's records, a payee,
category, label, message, chat, memory, hash or key. FinBoy's own payment records (₹299 sales)
are the only money shown.
"""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from finboy.services.billing.plans import Renewal, State
from finboy.services.billing.setups import Failure, Reason

Kind = Literal["owner", "pilot", "self_serve", "pending", "former_pilot"]
Status = Literal["active", "suspended", "deleted"]
Action = Literal[
    "sign_out",
    "suspend",
    "restore",
    "erase",
    "premium",
    "autopay_cancel",
    "pay_link",
    # The household's Home Fund (docs/home-fund-round/contract.md).
    "fund_invites_cancel",
    "fund_member_remove",
    "fund_close",
    "fund_include",
    "fund_exclude",
]
# "waiting": one place is empty. The rest is the payer's side, as billing sees it.
FundState = Literal[
    "waiting", "preview", "trial", "active", "grace", "paused", "included", "closed"
]


class HouseholdRow(BaseModel):
    id: UUID
    short_id: str
    name: str | None
    phone: str | None  # the WhatsApp number's digits, like "919876543210"
    kind: Kind
    status: Status
    whatsapp: bool
    google: bool
    joined_at: datetime
    agreed_at: datetime | None
    last_active_at: datetime | None
    plan: State
    language: str | None


class HouseholdPage(BaseModel):
    items: list[HouseholdRow]
    total: int
    offset: int
    next_offset: int | None


class PlanSummary(BaseModel):
    state: State
    product: Literal["premium", "home_fund"] = "premium"
    at_home: bool = False  # in a Home Fund someone else pays for
    trial_ends_at: datetime | None
    paid_through: datetime | None
    renewal: Renewal | None
    next_charge_on: date | None
    grace_until: datetime | None


class PaymentRow(BaseModel):
    id: UUID
    household_id: UUID
    short_id: str
    household_name: str | None
    created_at: datetime
    amount_minor: int
    status: str
    kind: str
    mode: str | None
    txnid: str
    provider_reference: str | None
    error_code: str | None
    covers_to: datetime | None


class PaymentPage(BaseModel):
    items: list[PaymentRow]
    total: int
    offset: int
    next_offset: int | None


class Usage(BaseModel):
    ai: int
    voice: int
    ai_limit: int
    voice_limit: int


class ImportRow(BaseModel):
    mode: str
    status: str
    error_code: str | None
    started_at: datetime | None
    finished_at: datetime | None


class StatementRow(BaseModel):
    period_start: date
    period_end: date
    pages: int
    rows_total: int
    reconciled: bool
    removed: bool


class GmailState(BaseModel):
    status: str
    connected_at: datetime
    last_synced_at: datetime | None
    revoked: bool


class WhatsAppState(BaseModel):
    replies_on: bool  # False after the person sent STOP
    agreed_at: datetime | None
    reminders: bool
    checkins: bool
    language: str | None
    last_message_at: datetime | None


class MessageState(BaseModel):
    kept_from: datetime | None  # when FinBoy started keeping its messages (it agreed)
    declined_at: datetime | None  # it answered "No thanks"
    count: int


class FundPerson(BaseModel):
    """One of the two households in a Home Fund."""

    household_id: UUID
    short_id: str
    name: str | None
    role: Literal["payer", "home"]
    joined_at: datetime
    left_at: datetime | None


class FundInviteRow(BaseModel):
    state: Literal["open", "used", "expired", "cancelled"]
    created_at: datetime
    until: datetime


class FundSummary(BaseModel):
    """A household's Home Fund: who, when and in what state. It has no field for an amount, a
    balance, a category or an entry (docs/home-fund-round/contract.md)."""

    role: Literal["payer", "home"]  # this household's
    state: FundState
    source: Literal["chat", "page", "offer"]
    started_at: datetime
    closed_at: datetime | None
    closed_by: Literal["payer", "home", "admin"] | None
    free: bool  # an admin included it
    people: list[FundPerson]
    invites: list[FundInviteRow]  # newest first
    shares_categories: bool | None  # None before anyone at home has joined
    shares_entries: bool | None
    low_messages: bool
    weekly_messages: bool
    last_weekly_at: datetime | None


class HouseholdDetail(HouseholdRow):
    suspended_at: datetime | None
    deleted_at: datetime | None
    last_message_at: datetime | None
    last_record_at: datetime | None
    # The full email once the household signs in with Google again; until then the masked one.
    google_email: str | None
    # What the household typed for PayU receipts, when it differs from the above.
    payer_email: str | None
    payer_phone: str | None
    plan_detail: PlanSummary
    payments: list[PaymentRow]
    usage: Usage
    records: dict[str, int]
    dues: dict[str, int]
    budgets: int
    goal_set: bool
    imports: list[ImportRow]
    statements: list[StatementRow]
    gmail: GmailState | None
    whatsapp_state: WhatsAppState | None
    messages: MessageState
    # Self-serve households only; the owner and pilots were added by hand.
    journey: Journey | None = None
    home_fund_on: bool = False  # so "not in one" can be told from "switched off"
    fund: FundSummary | None = None  # its Home Fund, or the last one it was in
    actions: list[Action]


class MessageRow(BaseModel):
    """One kept message: the household's (`in`) or FinBoy's (`out`), on WhatsApp or the web."""

    id: UUID
    at: datetime
    channel: Literal["whatsapp", "web"]
    direction: Literal["in", "out"]
    kind: str  # text, voice, photo, document, tap, command, buttons, list, voice_reply, template
    text: str | None
    transcript: str | None
    language: str | None
    choices: list[str]  # titles FinBoy offered, or the choice a tap made
    media: Literal["audio", "image"] | None  # a voice note or photo that can be opened
    media_bytes: int | None
    status: str | None  # FinBoy's sends: sent, delivered, read, failed, unknown
    outcome: str | None  # the household's messages: a fixed code when FinBoy couldn't help


class MessagePage(BaseModel):
    kept_from: datetime | None
    declined_at: datetime | None
    items: list[MessageRow]  # newest first
    next_before: str | None  # "<time>|<id>" of the oldest one shown, to pass back as `before`


class SourceRow(BaseModel):
    """Visits from one campaign and what came of them (docs/ad-journey-round/contract.md);
    `direct` is the sign-ups that came with no page visit. Counts and times only."""

    source: str | None
    medium: str | None
    campaign: str | None
    direct: bool
    opened: int
    tapped: int
    signed_up: int
    agreed: int
    first_record: int
    minutes_to_tap: float | None  # medians
    minutes_to_sign_up: float | None
    minutes_to_record: float | None


class SignupCounts(BaseModel):
    enabled: bool
    open: bool
    agreed: int
    pending: int
    limit: int
    waitlist: int
    waitlist_languages: dict[str, int]
    oldest_waiting_since: datetime | None
    stale_pending: int
    # Where sign-ups came from, over `sources_days`; empty on the overview.
    sources: list[SourceRow] = []
    sources_days: int | None = None


class Journey(BaseModel):
    """How a self-serve household came in and when it took each step (ad-journey round)."""

    source: str | None
    medium: str | None
    campaign: str | None
    content: str | None
    landing: str | None
    browser: str | None
    platform: str | None
    opened: datetime | None
    tapped: datetime | None
    first_message: datetime | None
    agreed: datetime | None
    whatsapp_linked: datetime | None
    first_record: datetime | None


GrowthPeriod = Literal["30d", "12w", "12m"]
GrowthUnit = Literal["day", "week", "month"]


class GrowthPoint(BaseModel):
    """One IST day, week (from Monday) or month of self-serve households (docs/admin-growth)."""

    start: date
    end: date
    partial: bool  # the running one, counted so far
    joined: int  # agreed
    left: int  # deleted their account or were erased
    households: int  # with FinBoy at its end, or now
    active: int  # sent a WhatsApp message or saved a record
    records: int  # records saved, confirmed or waiting for a check
    recording: int  # households that saved one


class GrowthSummary(BaseModel):
    joined: int
    joined_before: int  # in the same length of time just before
    left: int
    households: int
    active_week: int  # active in the last 7 days, today included
    activated: int  # of `joined`, the households that have made a first record
    minutes_to_record: float | None  # their median, from sign-up to the first record
    # Of `activated`, those whose first day is over, and how many of them saved another entry in
    # it (docs/day-two-round/contract.md). A list in one message is one entry.
    first_day_over: int
    came_back: int


class GrowthFunnel(BaseModel):
    """Page visits in the period and what came of them; `direct_*` came with no visit."""

    opened: int
    tapped: int
    signed_up: int
    agreed: int
    first_record: int
    direct_signed_up: int
    direct_agreed: int
    direct_first_record: int


class GrowthTrialSetup(BaseModel):
    """Households whose Start My Free Trial card first went out in the period, and how far they got
    with it (docs/trial-setup-round/contract.md). `tried` is anyone Razorpay took a payment attempt
    from; `in_app` opened the page in an app's own browser."""

    sent: int
    opened: int
    started: int
    tried: int
    finished: int
    in_app: int
    reasons: dict[Reason, int]
    failures: dict[Failure, int]


class GrowthFunds(BaseModel):
    """Home Funds started in the period and how far they have come (docs/home-fund-round)."""

    page_opened: int  # visits to the Home Fund's public pages, and WhatsApp taps there
    page_tapped: int
    started: int
    joined: int  # both people are in
    four_weeks_over: int  # of `joined`, those that were together four weeks ago
    still_logging: int  # of those, the homes that added something after the third week
    set_up: int  # the payer set up AutoPay
    paid: int  # at least one payment was taken
    # Where the payers came from: the website page, the chat, FinBoy's offer or an invitation.
    payers_from: dict[Literal["page", "chat", "offer", "invitation"], int]


class GrowthCohort(BaseModel):
    """Households that agreed in one week or month, and how many were active in each week or
    month from then; the last is the running one, so far."""

    start: date
    households: int
    active: list[int]


class Growth(BaseModel):
    period: GrowthPeriod
    unit: GrowthUnit
    cohort_unit: Literal["week", "month"]
    today: date
    summary: GrowthSummary
    points: list[GrowthPoint]
    funnel: GrowthFunnel
    trial_setup: GrowthTrialSetup | None = None
    funds: GrowthFunds | None = None  # while the Home Fund is switched on
    cohorts: list[GrowthCohort]


class Overview(BaseModel):
    billing_enabled: bool
    households: dict[str, int]
    signups: SignupCounts
    active: dict[str, int]
    plans: dict[str, int]
    paid_this_month: int
    received_this_month_minor: int
    open_payments: int
    usage_today: dict[str, int]
    deliveries_week: dict[str, int]
    imports_week: dict[str, int]
    # Household reports still marked New (docs/feedback-round/contract.md).
    feedback_new: int = 0


class HealthRow(BaseModel):
    """What the watch job last found (docs/safety-net-round/contract.md); "off" before its first
    look, or while that part of FinBoy is switched off."""

    name: Literal["replies", "token", "evening", "fund", "backup", "voice", "entries", "places"]
    state: Literal["ok", "soon", "urgent", "failing", "off"]
    since: datetime | None = None
    checked_at: datetime | None = None
    last_ok_at: datetime | None = None
    expires_at: datetime | None = None
    failures: int | None = None
    left: int | None = None  # places for new households


class SystemStatus(BaseModel):
    environment: str
    release: str | None
    database: Literal["connected", "unavailable"]
    schema_status: Literal["current", "behind", "unavailable"]
    schema_head: str
    flags: dict[str, bool]
    limits: dict[str, int]
    providers: dict[str, str]
    razorpay_mode: str
    active_imports: int | None
    open_payments: int | None
    health: list[HealthRow]
    # Whether the watch job itself looked in the last half hour, and whether it can email.
    watch_running: bool
    warnings_by_email: bool


class AdminRow(BaseModel):
    id: UUID
    email: str
    active: bool
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime
    you: bool


class SessionRow(BaseModel):
    id: UUID
    device: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    current: bool


class AuditRow(BaseModel):
    id: UUID
    created_at: datetime
    action: str
    admin_email: str | None
    household_id: UUID | None
    short_id: str | None
    household_name: str | None
    detail: dict[str, str | int]


class AuditPage(BaseModel):
    items: list[AuditRow]
    total: int
    offset: int
    next_offset: int | None


class AdminSession(BaseModel):
    email: str
    must_change_password: bool


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class PasswordInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    current: str = Field(min_length=1, max_length=256)
    new: str = Field(min_length=1, max_length=256)


class NewAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)


class CreatedAdmin(BaseModel):
    email: str
    temporary_password: str  # shown once; the new admin must change it at first sign-in


class EraseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: str = Field(min_length=8, max_length=8)  # the household's short ID, typed back


class PremiumInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: int = Field(ge=1, le=366)


class PayLink(BaseModel):
    url: str  # anyone holding it can pay for this household for 7 days


class Done(BaseModel):
    done: Literal[True] = True


# Household feedback (docs/feedback-round/contract.md): the list carries no words; the detail
# does, and only its route returns it.
class FeedbackRow(BaseModel):
    id: UUID
    household_id: UUID
    short_id: str
    household_name: str | None
    kind: Literal["problem", "idea", "other"]
    status: Literal["new", "planned", "done"]
    has_screenshot: bool
    created_at: datetime


class FeedbackPage(BaseModel):
    items: list[FeedbackRow]
    total: int
    offset: int
    next_offset: int | None
    new: int


class FeedbackDetail(FeedbackRow):
    message: str
    page: str
    status_changed_at: datetime | None
