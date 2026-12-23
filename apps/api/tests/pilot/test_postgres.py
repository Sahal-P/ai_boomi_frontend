"""A pilot household's whole conversation on PostgreSQL: real admission, processor, decisions,
import pipeline, obligations and engine. Only Meta, speech and the statement model are faked."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from finboy.core.clock import now_ist, today_ist
from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.core.errors import ProviderUnavailable
from finboy.db.models import User
from finboy.db.models.changes import RecordChangeSet
from finboy.db.models.ledger import (
    Commitment,
    EmailSource,
    ReviewDecision,
    SourceEvent,
    Transaction,
)
from finboy.db.models.mail import ImportRun
from finboy.db.models.money import Budget, MerchantCategory
from finboy.db.models.whatsapp import (
    WhatsAppBinding,
    WhatsAppDelivery,
    WhatsAppPrompt,
    WhatsAppReceipt,
    WhatsAppReminder,
)
from finboy.db.session import build_engine
from finboy.services.advisor import changes as record_changes
from finboy.services.advisor.changes import Change
from finboy.services.money.engine import PeriodSpec, money_summary
from finboy.services.pilot import households, report
from finboy.services.whatsapp import hindi, pilot, processor, prompts
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.events import InboundQuestion, Status
from finboy.services.whatsapp.receipts import admit
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

pytestmark = pytest.mark.integration
NUMBER = "919000000077"  # synthetic; never a real recipient
LABEL = "समूह की किस्त"


@pytest.fixture
def pg() -> Iterator[sessionmaker[Session]]:
    settings = Settings()
    url = make_url(settings.database_url.get_secret_value())
    if (
        settings.environment == "production"
        or url.host not in {"127.0.0.1", "localhost"}
        or url.database
        not in {
            "finboy_pilot",
            "finboy_signup",
            "finboy_billing",
            "finboy_admin",
            "finboy_advisor",
            "finboy_test",
        }
    ):
        pytest.fail("Pilot integration tests require the disposable local finboy_pilot database")
    engine = build_engine(settings)
    try:
        yield sessionmaker(engine, expire_on_commit=False)
    finally:
        engine.dispose()


class Meta:
    """Records what would reach WhatsApp; never sends."""

    log: list[dict] = []

    def __init__(self, *_args, **_kwargs) -> None:
        pass

    def send(self, recipient: str, *, text=None, media_id=None) -> str:
        self.log.append({"to": recipient, "text": text, "media_id": media_id})
        return "wamid.out." + uuid4().hex

    def send_buttons(self, recipient: str, *, text: str, buttons) -> str:
        self.log.append({"to": recipient, "text": text, "buttons": list(buttons)})
        return "wamid.out." + uuid4().hex

    def send_list(self, recipient: str, *, text: str, button: str, section: str, rows) -> str:
        self.log.append({"to": recipient, "text": text, "rows": list(rows)})
        return "wamid.out." + uuid4().hex

    def allow(self, recipient: str) -> None:
        raise AssertionError("pilot numbers are on the private allowlist")

    def close(self) -> None:
        pass


class Phone:
    def __init__(self, pg, settings: Settings, config: ChannelConfig, user_id: UUID) -> None:
        self.pg, self.settings, self.config, self.user_id = pg, settings, config, user_id

    def send(self, question: InboundQuestion) -> list[dict]:
        before = len(Meta.log)
        with self.pg() as session:
            admitted = admit(session, self.config, [question], [])
        assert len(admitted) == 1
        processor.process_question(
            self.pg, self.settings, self.config, admitted[0].receipt_id, admitted[0].question
        )
        return Meta.log[before:]

    def say(self, text: str) -> list[dict]:
        return self.send(
            InboundQuestion("wamid." + uuid4().hex, NUMBER, datetime.now(UTC), "text", text)
        )

    def tap(self, replies: list[dict], choice: str) -> list[dict]:
        button = next(
            key
            for reply in reversed(replies)
            for key, _ in reply.get("buttons", []) + reply.get("rows", [])
            if key.endswith(":" + choice)
        )
        return self.send(
            InboundQuestion(
                "wamid." + uuid4().hex, NUMBER, datetime.now(UTC), "button", button_id=button
            )
        )

    def receipt_errors(self) -> list[str | None]:
        with self.pg() as session:
            return list(
                session.scalars(
                    select(WhatsAppReceipt.error_code)
                    .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppReceipt.binding_id)
                    .where(WhatsAppBinding.user_id == self.user_id)
                    .order_by(WhatsAppReceipt.received_at)
                )
            )


@pytest.fixture
def phone(pg, channel: ChannelConfig, monkeypatch) -> Iterator[Phone]:
    settings = Settings()
    with pg() as session:
        user_id = households.enroll(session).id
    Meta.log = []
    monkeypatch.setattr(processor, "MetaClient", Meta)

    def silent(**_kwargs):
        raise ProviderUnavailable("synthetic")

    monkeypatch.setattr(pilot.speech, "synthesize_speech", silent)
    today = today_ist()
    said = {
        "दूधवाले को 500 नकद दिए": Statement("spent", 50000, "दूधवाले", "cash", today, "groceries"),
        "समूह की किस्त 1200, हर महीने": Statement(
            "due", 120000, category="loan_emi", due_date=today, label=LABEL
        ),
        "खाने का बजट 1000": Statement("budget", 100000, category="food_dining"),
    }
    monkeypatch.setattr(pilot.statement, "read_statements", lambda text, *_args: [said[text]])
    try:
        yield Phone(pg, settings, replace(channel, allowlist={NUMBER: user_id}), user_id)
    finally:
        with pg() as session:
            households.erase(session, user_id)


def test_a_pilot_household_end_to_end(pg, phone: Phone) -> None:
    (welcome,) = phone.say("नमस्ते")
    assert welcome["text"] == hindi.WELCOME and welcome["to"] == NUMBER

    # Spoken money goes through the real pipeline and is saved at once by a versioned decision.
    (saved,) = phone.say("दूधवाले को 500 नकद दिए")
    assert saved["text"].startswith("✅ जोड़ दिया: ₹500 दिए") and "👤 दूधवाले" in saved["text"]
    with pg() as session:
        first = session.scalars(
            select(Transaction).where(Transaction.user_id == phone.user_id)
        ).one()
        source = session.scalars(
            select(EmailSource).where(EmailSource.user_id == phone.user_id)
        ).one()
    assert (first.status, first.category, first.direction) == ("confirmed", "groceries", "out")
    assert source.source == "whatsapp_voice"

    # The first card ever offers to add one more. Put back after an undo, it has Category.
    assert [title for _, title in saved["buttons"]][-1] == hindi.ADD_MORE
    (removed,) = phone.tap([saved], "undo")
    (saved,) = phone.tap([removed], "putback")

    # Category: a list of likely ones; the choice is remembered for this payee.
    (menu,) = phone.tap([saved], "category")
    assert menu["text"] == hindi.CATEGORY_ASK and len(menu["rows"]) == 10
    (changed,) = phone.tap([menu], "food_dining")
    assert changed["text"].startswith(hindi.category_changed("food_dining", "दूधवाले"))
    with pg() as session:
        remembered = session.scalars(
            select(MerchantCategory).where(MerchantCategory.user_id == phone.user_id)
        ).one()
        assert (remembered.merchant_key, remembered.category) == ("दूधवाले", "food_dining")

    # The same purchase again is a second record, never merged into the first, and lands in
    # the remembered category. Undo takes it out; Put it back saves it again.
    (again,) = phone.say("दूधवाले को 500 नकद दिए")
    assert hindi.CATEGORY["food_dining"] in again["text"]
    (removed,) = phone.tap([again], "undo")
    assert removed["text"].startswith("↩️ हटा दिया: ₹500 दिए")
    (back,) = phone.tap([removed], "putback")
    assert back["text"].startswith(hindi.PUT_BACK_DONE)
    phone.tap([back], "undo")
    with pg() as session:
        rows = session.scalars(
            select(Transaction).where(Transaction.user_id == phone.user_id)
        ).all()
        assert sorted(row.status for row in rows) == ["confirmed", "rejected"]
        assert all(row.merged_into_id is None for row in rows)
        assert {row.category for row in rows} == {"food_dining"}
        actions = session.scalars(
            select(ReviewDecision.action)
            .where(ReviewDecision.user_id == phone.user_id)
            .order_by(ReviewDecision.created_at)
        ).all()
        put_back = ["reject", "reopen", "confirm"]
        assert actions == ["confirm", *put_back, "correct", "confirm", *put_back, "reject"]

    # A budget set by message shows on the month summary.
    (budget,) = phone.say("खाने का बजट 1000")
    assert budget["text"].startswith("🎯 बजट रख दिया: खाना-पीना ₹1,000")
    (month,) = phone.say("इस महीने")
    assert "🟡 खाना-पीना: ₹500 / ₹1,000" not in month["text"]  # 50%: still green
    assert "🟢 खाना-पीना: ₹500 / ₹1,000" in month["text"]

    # A spoken due waits as pending, then counts after हाँ; reminders are opted into.
    (due_card,) = phone.say("समूह की किस्त 1200, हर महीने")
    with pg() as session:
        due = session.scalars(select(Commitment).where(Commitment.user_id == phone.user_id)).one()
        assert (due.status, due.kind) == ("pending", "loan")
        summary = money_summary(
            session,
            user_id=phone.user_id,
            period=PeriodSpec(kind="range", start_date=today_ist(), end_date=today_ist()),
        )
        assert summary.upcoming_commitments_minor == 0, "pending dues never count"
    (saved,) = phone.tap([due_card], "yes")
    assert hindi.REMIND_ASK in saved["text"]
    opted = phone.tap([saved], "remind")
    assert opted[0]["text"] == hindi.REMINDERS_ON
    # Without a template, the due today follows the very next reply as its own card, once.
    reminder = opted[-1]
    assert reminder["text"].startswith("📌 याद दिलाना") and "📅 आज, " in reminder["text"]
    assert [title for _, title in reminder["buttons"]] == [hindi.PAID, hindi.LATER]
    (week,) = phone.say("हिसाब")
    assert week["text"].startswith("📒 इस हफ़्ते का हिसाब") and "💸 गए: ₹500" in week["text"]
    assert "📌 आगे देना है: ₹1,200" in week["text"]

    # भर दिया records the instalment, confirms it and links it to the due.
    (paid,) = phone.tap([reminder], "paid")
    assert paid["text"] == hindi.paid_done(120000, LABEL) + "\n\n" + hindi.REPEAT_ASK
    with pg() as session:
        session.expire_all()
        due = session.get(Commitment, due.id)
        payment = session.get(Transaction, due.paid_transaction_id)
        assert (due.status, payment.status, payment.amount_minor) == ("paid", "confirmed", 120000)
        assert payment.category == "loan_emi"
        summary = money_summary(
            session,
            user_id=phone.user_id,
            period=PeriodSpec(kind="range", start_date=today_ist(), end_date=today_ist()),
        )
        assert summary.confirmed_outflows_minor == 170000
        assert summary.overdue_commitments_minor == summary.upcoming_commitments_minor == 0
    (following,) = phone.tap([paid], "again")
    assert following["text"].startswith("📌 याद रख लिया: ₹1,200")
    assert phone.tap([reminder], "paid")[0]["text"] == hindi.TAP_SAVED  # already paid

    with pg() as session:
        kinds = session.scalars(
            select(WhatsAppDelivery.kind)
            .join(WhatsAppReceipt, WhatsAppReceipt.id == WhatsAppDelivery.receipt_id)
            .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppReceipt.binding_id)
            .where(WhatsAppBinding.user_id == phone.user_id)
        ).all()
        assert {"text", "interactive", "reminder"} <= set(kinds)
        (row,) = [
            row
            for row in report.weekly(session, today=today_ist(), weeks=1)
            if row["household"].startswith("Pilot household")
            and row["dues"]["paid"] == 1
            and row["records"]["voice_or_text"] == 3
        ]
        assert row["records"]["voice_or_text"] == 3 and row["messages"]["button"] >= 8
    assert phone.receipt_errors()[-1] == "prompt_answered"


def test_numbers_of_households_that_are_not_enrolled_are_ignored(
    pg, channel: ChannelConfig
) -> None:
    stranger = uuid4()
    unknown = replace(channel, allowlist={NUMBER: stranger})
    message = InboundQuestion("wamid." + uuid4().hex, NUMBER, datetime.now(UTC), "text", "500")
    with pg() as session:
        assert admit(session, unknown, [message], []) == []
        session.add(User(id=stranger, display_name="Not enrolled", pilot=False))
        session.commit()
        try:
            assert admit(session, unknown, [message], []) == []
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(WhatsAppBinding)
                    .where(WhatsAppBinding.user_id == stranger)
                )
                == 0
            )
        finally:
            session.delete(session.get(User, stranger))
            session.commit()


def test_template_statuses_reach_only_the_matching_households_reminder(
    pg, phone: Phone, channel: ChannelConfig
) -> None:
    phone.say("नमस्ते")
    with pg() as session:
        binding = session.scalars(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == phone.user_id)
        ).one()
        due = Commitment(
            id=uuid4(),
            user_id=phone.user_id,
            kind="loan",
            label=LABEL,
            amount_minor=120000,
            due_date=today_ist(),
            status="upcoming",
            confidence=1,
            user_resolved=False,
        )
        session.add(due)
        session.flush()
        session.add(
            WhatsAppReminder(
                binding_id=binding.id,
                commitment_id=due.id,
                kind="due_day",
                state="sent",
                outbound_message_id="wamid.reminder.synthetic",
            )
        )
        session.commit()
        status = Status(id="wamid.reminder.synthetic", status="delivered", recipient_id=NUMBER)
        admit(
            session, phone.config, [], [status.model_copy(update={"recipient_id": "919000000099"})]
        )
        assert session.scalar(select(WhatsAppReminder.provider_status)) is None
        admit(session, phone.config, [], [status])
        admit(session, phone.config, [], [status.model_copy(update={"status": "sent"})])
        session.expire_all()
        assert session.scalar(select(WhatsAppReminder.provider_status)) == "delivered"
        prompts_open = session.scalar(
            select(func.count())
            .select_from(WhatsAppPrompt)
            .where(WhatsAppPrompt.user_id == phone.user_id, WhatsAppPrompt.state == "open")
        )
        assert prompts_open == 0


def test_erasure_leaves_nothing_of_the_household_and_never_touches_the_owner(
    pg, phone: Phone
) -> None:
    phone.say("नमस्ते")
    phone.say("दूधवाले को 500 नकद दिए")
    with pg() as session:
        owner_records = session.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(Transaction.user_id == LOCAL_USER_ID)
        )
        households.erase(session, phone.user_id)
        for model in (Transaction, Commitment, EmailSource, ReviewDecision, WhatsAppBinding):
            assert (
                session.scalar(
                    select(func.count()).select_from(model).where(model.user_id == phone.user_id)
                )
                == 0
            )
        assert session.get(User, phone.user_id).pilot is False
        assert (
            session.scalar(
                select(func.count())
                .select_from(Transaction)
                .where(Transaction.user_id == LOCAL_USER_ID)
            )
            == owner_records
        )


def test_advisor_changes_apply_on_a_tap_reach_the_next_entry_and_undo(pg, phone: Phone) -> None:
    """docs/advisor-edits-round/contract.md: a proposal changes nothing until Apply; the next
    entry for the renamed payee arrives under its new name; one Undo puts the rest back."""
    (saved,) = phone.say("दूधवाले को 500 नकद दिए")
    phone.settings = phone.settings.model_copy(update={"advisor_edits_enabled": True})
    proposed = [
        Change(type="rename_payee", payee="दूधवाले", new_name="Ramesh milkman"),
        Change(type="budget", category="groceries", amount_minor=200000),
    ]
    with pg() as session:
        first = session.scalars(
            select(Transaction).where(Transaction.user_id == phone.user_id)
        ).one()
        found = record_changes.plan(record_changes.load(session, phone.user_id), proposed)
        row = record_changes.propose(
            session,
            user_id=phone.user_id,
            channel="whatsapp",
            message_id=None,
            proposal=record_changes.Proposal(proposed, found),
        )
        binding = session.scalars(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == phone.user_id)
        ).one()
        prompt = prompts.open_prompt(session, binding, "advisor_changes", change_set_id=row.id)
        card = {"buttons": [(prompts.button(prompt, "apply"), "Apply")]}
        change_set_id = row.id
        session.commit()
        assert session.get(Transaction, first.id).merchant == "दूधवाले"  # nothing before Apply

    (done,) = phone.tap([card], "apply")
    assert done["text"] == hindi.changes_applied(2, True)
    assert [title for _, title in done["buttons"]] == [hindi.UNDO]
    with pg() as session:
        assert session.get(Transaction, first.id).merchant == "Ramesh milkman"
        limit = session.scalar(
            select(Budget.limit_minor).where(
                Budget.user_id == phone.user_id, Budget.category == "groceries"
            )
        )
        assert limit == 200000

    phone.say("दूधवाले को 500 नकद दिए")
    with pg() as session:
        second = session.scalars(
            select(Transaction).where(
                Transaction.user_id == phone.user_id, Transaction.id != first.id
            )
        ).one()
        assert (second.merchant, second.status) == ("Ramesh milkman", "confirmed")

    (undone,) = phone.tap([done], "undo")
    assert undone["text"] == hindi.CHANGES_UNDONE
    with pg() as session:
        assert session.get(Transaction, first.id).merchant == "दूधवाले"
        assert session.get(Transaction, second.id).merchant == "Ramesh milkman"  # made since
        assert session.get(RecordChangeSet, change_set_id).state == "undone"
        assert (
            session.scalar(
                select(func.count()).select_from(Budget).where(Budget.user_id == phone.user_id)
            )
            == 0
        )
    # A second tap on the spent card changes nothing and says so.
    (again,) = phone.tap([card], "apply")
    assert again["text"] == hindi.TAP_ANSWERED
    assert phone.receipt_errors()[-1] == "prompt_answered"


def imported(pg, user_id: UUID) -> UUID:
    """A payment dated today that only Gmail told FinBoy about."""
    with pg() as session:
        run = ImportRun(id=uuid4(), user_id=user_id, mode="gmail", status="completed")
        session.add(run)
        session.flush()
        source = EmailSource(
            id=uuid4(),
            user_id=user_id,
            import_run_id=run.id,
            source="gmail",
            provider_message_id=uuid4().hex,
            content_sha256="a" * 64,
            sender_domain="bank.invalid",
            subject_sha256="b" * 64,
            received_at=now_ist(),
            classification="unknown",
            processing_status="extracted",
        )
        row = Transaction(
            id=uuid4(),
            user_id=user_id,
            direction="out",
            kind="purchase",
            amount_minor=77700,
            merchant="Imported shop",
            category="shopping",
            occurred_at=now_ist(),
            confidence=Decimal("0.950"),
            confidence_factors={},
            status="confirmed",
            fingerprint=uuid4().hex,
        )
        session.add_all([source, row])
        session.flush()
        session.add(
            SourceEvent(
                id=uuid4(),
                user_id=user_id,
                email_source_id=source.id,
                transaction_id=row.id,
                event_type="debit",
                amount_minor=77700,
                currency="INR",
                extraction_method="rule",
                extractor_id="test",
                evidence={},
                field_confidence={},
            )
        )
        session.commit()
        return row.id


def test_clear_today_takes_the_days_entries_out_and_puts_them_back(
    pg, phone: Phone, monkeypatch
) -> None:
    """SCRUM-34, docs/day-two-round/contract.md: nothing is deleted, and an import stays."""
    today = today_ist()
    said = {
        "ऑटो 50": Statement("spent", 5000, "ऑटो", "cash", today, "transport"),
        "चाय 20": Statement("spent", 2000, "चायवाला", "cash", today, "food_dining"),
        "टीवी 60000": Statement("spent", 6_000_000, "दुकान", "cash", today, "shopping"),
    }
    monkeypatch.setattr(pilot.statement, "read_statements", lambda text, *_args: [said[text]])

    def statuses() -> dict[int, str]:
        with pg() as session:
            rows = select(Transaction).where(Transaction.user_id == phone.user_id)
            return {row.amount_minor: row.status for row in session.scalars(rows)}

    assert phone.say("नमस्ते")
    assert phone.say("ऑटो 50") and phone.say("टीवी 60000")  # the second waits for a check
    imported(pg, phone.user_id)
    before = {5000: "confirmed", 6_000_000: "needs_review", 77700: "confirmed"}
    assert statuses() == before

    (card,) = phone.say("आज की एंट्री हटाओ")
    assert card["text"] == hindi.clear_ask(2, 6_005_000)
    assert [title for _, title in card["buttons"]] == [hindi.CLEAR_YES, hindi.CLEAR_NO]
    (kept,) = phone.tap([card], "keepday")
    assert kept["text"] == hindi.CHANGES_DECLINED and statuses() == before

    # An entry added after the card was sent: the tap removes nothing.
    (card,) = phone.say("आज की एंट्री हटाओ")
    assert phone.say("चाय 20")
    (stale,) = phone.tap([card], "clearday")
    before[2000] = "confirmed"
    assert stale["text"] == hindi.CLEAR_CHANGED and statuses() == before

    # Typing yes to the card is the same as tapping it.
    assert phone.say("आज की एंट्री हटाओ")
    (removed,) = phone.say("हाँ")
    assert removed["text"] == hindi.removed_many(3, 6_007_000)
    out = dict.fromkeys(before, "rejected") | {77700: "confirmed"}
    assert statuses() == out
    with pg() as session:
        actions = session.scalars(
            select(ReviewDecision.action).where(ReviewDecision.user_id == phone.user_id)
        ).all()
        assert actions.count("reject") == 3, "each one is recorded"

    # Everything comes back as it was, the one waiting for a check too.
    (back,) = phone.tap([removed], "putback")
    assert back["text"] == hindi.put_back_many(3, 6_007_000)
    assert statuses() == before
    (again,) = phone.tap([removed], "putback")
    assert again["text"] == hindi.TAP_ANSWERED and statuses() == before


def test_clear_today_leaves_an_entry_changed_since_out(pg, phone: Phone) -> None:
    """Put back restores only what is still as the tap left it."""
    assert phone.say("नमस्ते")
    (saved,) = phone.say("दूधवाले को 500 नकद दिए")
    (card,) = phone.say("आज की एंट्री हटाओ")
    (removed,) = phone.tap([card], "clearday")
    (old,) = phone.tap([saved], "undo")  # the first card's Undo has nothing left to do
    assert old["text"] == hindi.TAP_REPLACED
    with pg() as session:
        row = session.scalars(select(Transaction).where(Transaction.user_id == phone.user_id)).one()
        assert row.status == "rejected"
        row.amount_minor = 45000  # changed on the website meanwhile
        session.commit()
    (nothing,) = phone.tap([removed], "putback")
    assert nothing["text"] == hindi.NOTHING_TO_FIX
    (empty,) = phone.say("आज की एंट्री हटाओ")
    assert empty["text"] == hindi.TODAY_EMPTY
