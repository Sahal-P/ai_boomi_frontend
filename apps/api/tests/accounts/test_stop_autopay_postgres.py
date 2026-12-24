"""Stopping AutoPay from WhatsApp through real PostgreSQL and the real processor (SCRUM-87,
docs/safety-net-round/contract.md). Meta and Razorpay are stand-ins; synthetic numbers only."""

from datetime import UTC, datetime, timedelta

import pytest
from finboy.core.clock import IST
from finboy.db.models.billing import RazorpayEnrollment, Subscription
from finboy.db.models.core import User
from finboy.db.models.whatsapp import WhatsAppBinding, WhatsAppReceipt
from finboy.services.billing import plans, razorpay
from finboy.services.whatsapp import english, hindi, malayalam, pilot
from sqlalchemy import func, select

from .support import FIRST, Phone
from .test_premium_whatsapp_postgres import cleanup, trial_signup  # noqa: F401

pytestmark = pytest.mark.integration
NAMES = {"en": english, "hi": hindi, "ml": malayalam}


class Razorpay:
    """Razorpay's side of one subscription."""

    status = "authenticated"
    down = False
    cancelled = 0
    first_charge: datetime

    def __init__(self, _settings) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_) -> None:
        pass

    def subscription(self, sub_id: str) -> razorpay.SubscriptionState:
        if Razorpay.down:
            raise razorpay.Unavailable
        charge = int(Razorpay.first_charge.timestamp())
        return razorpay.SubscriptionState(
            id=sub_id,
            status=Razorpay.status,
            plan_id="plan_SyntheticPlan01",
            quantity=1,
            start_at=charge,
            expire_by=charge,
            charge_at=charge,
        )

    def invoices(self, _sub_id: str) -> list:
        return []

    def cancel(self, sub_id: str) -> razorpay.SubscriptionState:
        Razorpay.status = "cancelled"
        Razorpay.cancelled += 1
        return self.subscription(sub_id)


@pytest.fixture
def subscriber(cleanup, monkeypatch):  # noqa: F811
    """A household that set AutoPay up from WhatsApp, 12 days into its free month."""
    settings, pg, config = cleanup
    monkeypatch.setattr(razorpay, "Client", Razorpay)
    Razorpay.status, Razorpay.down, Razorpay.cancelled = "authenticated", False, 0
    Razorpay.first_charge = (datetime.now(UTC) + timedelta(days=18)).replace(microsecond=0)
    on = trial_signup(settings)
    phone = Phone(pg, on, config, FIRST)
    assert phone.say("Hi FinBoy")
    with pg() as session:
        user = session.get(User, phone.household())
        user.activated_trial_ends_at = Razorpay.first_charge
        session.add(
            RazorpayEnrollment(
                user_id=user.id,
                subscription_id="sub_SyntheticSub01",
                plan_id="plan_SyntheticPlan01",
                status="authenticated",
                started_via="link",
                expires_at=datetime.now(UTC),
                first_charge_at=Razorpay.first_charge,
                starts_trial=True,
            )
        )
        session.add(
            Subscription(
                user_id=user.id,
                renewal="autopay",
                razorpay_subscription_id="sub_SyntheticSub01",
                next_charge_on=Razorpay.first_charge.astimezone(IST).date(),
            )
        )
        session.commit()

    def plan() -> plans.Plan:
        with pg() as session:
            return plans.plan_for(session, on, phone.household())

    phone.plan, phone.pg = plan, pg
    return phone


def until(words) -> str:
    return words.date_label(Razorpay.first_charge.astimezone(IST).date())


@pytest.mark.parametrize(
    ("language", "asks"),
    [("en", "cancel my subscription"), ("hi", "autopay बंद करो"), ("ml", "autopay നിർത്തൂ")],
)
def test_one_tap_stops_it_and_premium_lasts_to_the_day_shown(subscriber, language, asks) -> None:
    words = NAMES[language]
    with subscriber.pg() as session:
        binding = session.scalars(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == subscriber.household())
        ).one()
        binding.language = language
        session.commit()
    (card,) = subscriber.say(asks)
    assert card["text"] == words.AUTOPAY_STOP_TRIAL.format(date=until(words))
    assert [title for _, title in card["buttons"]] == [
        words.AUTOPAY_STOP_YES,
        words.AUTOPAY_STOP_NO,
    ]
    assert Razorpay.cancelled == 0 and subscriber.plan().renewal == "autopay"
    # Nothing follows the answer: no trial line, no reminder card.
    (done,) = subscriber.tap([card], "stopautopay")
    assert done["text"] == words.AUTOPAY_STOPPED and "buttons" not in done
    after = subscriber.plan()
    assert Razorpay.cancelled == 1
    assert (after.renewal, after.next_charge_on, after.state) == ("off", None, "trial")
    (again,) = subscriber.say(asks)
    assert again["text"] == words.AUTOPAY_NOT_ON and Razorpay.cancelled == 1


def test_keeping_it_changes_nothing_and_typed_answers_count(subscriber) -> None:
    (card,) = subscriber.say("stop autopay")
    (kept,) = subscriber.tap([card], "keepautopay")
    assert kept["text"] == english.AUTOPAY_KEPT and subscriber.plan().renewal == "autopay"
    subscriber.say("stop autopay")
    (kept,) = subscriber.say("no")
    assert kept["text"] == english.AUTOPAY_KEPT
    subscriber.say("stop autopay")
    (done,) = subscriber.say("yes")
    assert done["text"] == english.AUTOPAY_STOPPED and Razorpay.cancelled == 1


def test_when_razorpay_is_down_it_is_never_called_stopped(subscriber) -> None:
    (card,) = subscriber.say("stop autopay")
    Razorpay.down = True
    (failed,) = subscriber.tap([card], "stopautopay")
    assert failed["text"] == english.AUTOPAY_NOT_STOPPED
    assert subscriber.plan().renewal == "autopay" and Razorpay.cancelled == 0
    Razorpay.down = False
    (done,) = subscriber.tap([card], "stopautopay")  # the same card still works
    assert done["text"] == english.AUTOPAY_STOPPED and subscriber.plan().renewal == "off"


def test_stop_says_autopay_is_still_on_and_the_words_then_stop_it(subscriber) -> None:
    (off,) = subscriber.say("stop")
    assert off["text"] == f"{english.STOP_REPLY}\n{english.AUTOPAY_AFTER_STOP}"
    assert subscriber.say("milk 50") == []  # replies are off
    (done,) = subscriber.say("stop autopay")
    assert done["text"] == english.AUTOPAY_STOPPED and Razorpay.cancelled == 1
    with subscriber.pg() as session:
        binding = session.scalars(
            select(WhatsAppBinding).where(WhatsAppBinding.user_id == subscriber.household())
        ).one()
        assert binding.enabled is False  # it answered that once; replies stay off
    assert subscriber.say("milk 50") == []
    subscriber.say("start")
    (off,) = subscriber.say("stop")
    assert off["text"] == english.STOP_REPLY


def test_a_paused_diary_can_still_stop_it(subscriber) -> None:
    """The free month is over and the payment failed: entries wait, stopping doesn't."""
    past = datetime.now(UTC) - timedelta(days=5)
    with subscriber.pg() as session:
        session.get(User, subscriber.household()).activated_trial_ends_at = past
        session.scalars(select(RazorpayEnrollment)).one().status = "halted"
        session.commit()
    Razorpay.status = "halted"
    assert subscriber.plan().state == "free"
    (card,) = subscriber.say("stop autopay")
    assert card["text"] == english.AUTOPAY_STOP_NOW
    (done,) = subscriber.tap([card], "stopautopay")
    assert done["text"] == english.AUTOPAY_STOPPED and Razorpay.cancelled == 1


def test_a_spoken_request_brings_the_same_card(subscriber, monkeypatch) -> None:
    monkeypatch.setattr(pilot, "_heard", lambda _conversation: "autopay നിർത്തണം")
    monkeypatch.setattr(pilot, "_greeting", lambda _question: False)
    monkeypatch.setattr(pilot.Conversation, "speak", lambda *_args, **_kwargs: None)
    (card,) = subscriber.say("a voice note, as heard")
    assert len(card["buttons"]) == 2 and Razorpay.cancelled == 0


def test_without_autopay_nothing_is_charged_and_stop_says_no_more(cleanup, monkeypatch) -> None:  # noqa: F811
    settings, pg, config = cleanup
    monkeypatch.setattr(razorpay, "Client", lambda _s: pytest.fail("Razorpay was asked"))
    phone = Phone(pg, trial_signup(settings), config, FIRST)
    phone.say("Hi FinBoy")
    (reply,) = phone.say("cancel premium")
    assert reply["text"] == english.AUTOPAY_NOT_ON
    (off,) = phone.say("stop")
    assert off["text"] == english.STOP_REPLY
    with pg() as session:
        failed = session.scalar(
            select(func.count())
            .select_from(WhatsAppReceipt)
            .join(WhatsAppBinding, WhatsAppBinding.id == WhatsAppReceipt.binding_id)
            .where(WhatsAppBinding.user_id == phone.household(), WhatsAppReceipt.state == "failed")
        )
    assert failed == 0
