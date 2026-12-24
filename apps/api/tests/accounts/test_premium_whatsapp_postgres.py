"""FinBoy Premium on WhatsApp through real PostgreSQL and the real processor.

docs/subscription-round/contract.md. Meta is a recording fake; no message reaches a phone, and no
audio or photo is downloaded on the Free plan. Synthetic numbers only.
"""

import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from finboy.core.access import session_key
from finboy.db.models.billing import (
    BillingPayment,
    BillingProfile,
    RazorpayEnrollment,
    Subscription,
)
from finboy.db.models.core import User
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppReceipt
from finboy.main import create_app
from finboy.services.billing import checkout, cli, links, plans, razorpay
from finboy.services.speech.models import Transcript
from finboy.services.whatsapp import english, hindi, malayalam, pilot
from finboy.services.whatsapp.events import InboundQuestion
from finboy.services.whatsapp.meta import DownloadedMedia
from sqlalchemy import delete, func, select

from .support import FIRST, SECOND, Meta, Phone, sign_in_with_whatsapp

pytestmark = pytest.mark.integration


def trial_signup(settings, **changes):
    """Direct WhatsApp signups start their trial through Razorpay (docs/whatsapp.md)."""
    return billing(settings).model_copy(
        update={
            "billing_checkout_enabled": True,
            "whatsapp_trial_setup_required": True,
            **changes,
        }
    )


def billing(settings):
    return settings.model_copy(
        update={
            "billing_enabled": True,
            "billing_launch_date": None,
            "web_app_url": "http://127.0.0.1:3071",
            "cors_origins": [*settings.cors_origins, "http://127.0.0.1:3071"],
        }
    )


def joined(pg, settings, config, number: str, *, days_ago: int) -> Phone:
    """A household that signed up on WhatsApp `days_ago` days ago."""
    phone = Phone(pg, settings, config, number)
    phone.say("Hi FinBoy")
    with pg() as session:
        user = session.get(User, phone.household())
        user.consented_at = datetime.now(UTC) - timedelta(days=days_ago)
        session.commit()
    return phone


def media(phone: Phone, kind: str) -> list[dict]:
    return phone.send(
        InboundQuestion(
            "wamid." + uuid4().hex,
            phone.number,
            datetime.now(UTC),
            kind,
            media_id="1234567890",
            mime_type={"audio": "audio/ogg", "image": "image/jpeg", "document": "application/pdf"}[
                kind
            ],
        )
    )


@pytest.fixture
def cleanup(world):
    yield world
    _settings, pg, _config = world
    with pg() as session:
        for number in (FIRST, SECOND):
            user_id = Phone(pg, _settings, _config, number).household()
            if user_id is not None:
                session.execute(delete(BillingPayment).where(BillingPayment.user_id == user_id))
                session.execute(
                    delete(RazorpayEnrollment).where(RazorpayEnrollment.user_id == user_id)
                )
                session.execute(delete(BillingProfile).where(BillingProfile.user_id == user_id))
                session.execute(delete(Subscription).where(Subscription.user_id == user_id))
        session.commit()


def test_the_free_plan_explains_premium_instead_of_a_dead_end(cleanup) -> None:
    settings, pg, config = cleanup
    settings = billing(settings)
    phone = joined(pg, settings, config, FIRST, days_ago=40)
    (voice,) = media(phone, "audio")
    assert voice["text"].startswith(english.PREMIUM_VOICE.split("{link}")[0])
    token = voice["text"].rsplit("/pay#", 1)[1]
    with pg() as session:
        assert links.read(session, settings, token).user_id == phone.household()
        errors = session.scalars(
            select(WhatsAppReceipt.error_code).order_by(WhatsAppReceipt.received_at.desc())
        ).first()
        assert errors == "premium_required"
    (photo,) = media(phone, "image")
    assert photo["text"].startswith(english.PREMIUM_PHOTO.split("{link}")[0])
    # A category's total is a free check-up now; advice is what needs Premium.
    (question,) = phone.say("Can I afford a new phone?")
    assert question["text"].startswith(english.PREMIUM_ASK.split("{link}")[0])
    # Typed entries and check-ups stay free.
    saved = phone.say("milk 200")
    assert saved and "Premium" not in saved[0]["text"]
    today = phone.say("today")
    assert today and "Premium" not in today[0]["text"]


def test_the_trial_nudge_comes_once_in_the_persons_language(cleanup) -> None:
    settings, pg, config = cleanup
    settings = billing(settings)
    phone = joined(pg, settings, config, SECOND, days_ago=28)
    phone.say("hindi")
    first = phone.say("दूध 200")
    nudges = [reply for reply in first if reply["text"].startswith("⭐")]
    assert len(nudges) == 1
    assert nudges[0]["text"].startswith(hindi.TRIAL_ENDING.split("{days}")[0])
    # Premium features still work in the trial, and the nudge is not repeated.
    second = phone.say("चाय 20")
    assert not [reply for reply in second if reply["text"].startswith("⭐")]
    with pg() as session:
        profile = session.get(BillingProfile, phone.household())
        assert profile is not None and profile.last_nudge == "trial_3d"


def test_nothing_changes_while_billing_is_off(cleanup) -> None:
    settings, pg, config = cleanup
    settings = settings.model_copy(update={"billing_enabled": False})
    phone = joined(pg, settings, config, FIRST, days_ago=400)
    replies = phone.say("How much did I spend on food?")
    assert replies and all("Premium" not in reply["text"] for reply in replies)


def test_premium_command_offers_the_household_checkout(cleanup) -> None:
    settings, pg, config = cleanup
    settings = billing(settings).model_copy(update={"billing_checkout_enabled": True})
    phone = joined(pg, settings, config, FIRST, days_ago=2)
    assert english.AUTOPAY_HINT in phone.say("milk 200")[0]["text"]
    assert english.AUTOPAY_HINT not in phone.say("tea 20")[0]["text"]
    (offer,) = phone.say("Premium")
    title, url = offer["url_button"]
    assert title == "Pay and Continue"
    assert offer["text"] == "FinBoy Premium is ₹99/month."
    with pg() as session:
        assert links.read(session, settings, url.split("#", 1)[1]).user_id == phone.household()


def test_expiry_gate_covers_diary_but_keeps_account_access(cleanup) -> None:
    settings, pg, config = cleanup
    settings = billing(settings).model_copy(update={"billing_checkout_enabled": True})
    phone = joined(pg, settings, config, FIRST, days_ago=2)
    other = joined(pg, settings, config, SECOND, days_ago=45)
    saved = phone.say("milk 200")
    user_id = phone.household()
    settings = settings.model_copy(
        update={
            "whatsapp_trial_gate": "tester",
            "whatsapp_trial_gate_household_id": user_id,
        }
    )
    phone.settings = other.settings = settings
    with pg() as session:
        user = session.get(User, user_id)
        original_consent = user.consented_at
        cli.set_trial_end(session, user_id, restore=False)
        plan = plans.plan_for(session, settings, user_id)
        assert plan.state == "free"
        assert plan.paid_through is None
        assert session.get(User, user_id).consented_at == original_consent

    for replies in (
        phone.say("coffee 35"),
        phone.say("today"),
        phone.tap(saved, "undo"),
        media(phone, "audio"),
        media(phone, "image"),
        media(phone, "document"),
    ):
        (offer,) = replies
        assert offer["text"] == (
            "Your free trial has ended 💛\n\n"
            "Keep tracking your expenses and managing your money, right here on WhatsApp.\n\n"
            "*FinBoy Premium — ₹99/month*"
        )
        label, url = offer["url_button"]
        assert label == "Unlock Premium"
        with pg() as session:
            assert links.read(session, settings, url.split("#", 1)[1]).user_id == user_id
    with pg() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(Transaction)
                .where(Transaction.user_id == user_id, Transaction.status == "confirmed")
            )
            == 1
        )
    assert other.say("tea 40")[0]["text"].startswith("✅ Saved")
    assert phone.say("stop")[0]["text"] == english.STOP_REPLY
    assert phone.say("start") and phone.say("hindi")
    (offer,) = phone.say("दूध 200")
    assert offer["text"].startswith(hindi.AUTOPAY_TRIAL_ENDED)
    assert offer["url_button"][0] == hindi.TRIAL_CHECKOUT_BUTTON
    assert phone.say("ml")
    (offer,) = phone.say("ചായ 20")
    assert offer["text"].startswith(malayalam.AUTOPAY_TRIAL_ENDED)
    assert offer["url_button"][0] == malayalam.TRIAL_CHECKOUT_BUTTON

    with TestClient(create_app(settings)) as browser:
        sign_in_with_whatsapp(browser, phone)
        assert browser.post("/api/v1/auth/whatsapp/complete").status_code == 200
        assert browser.get("/api/v1/auth/session").json()["plan"]["state"] == "free"
        assert browser.get("/api/v1/money/summary").status_code == 200
    with pg() as session:
        cli.set_trial_end(session, user_id, restore=True)
        assert plans.plan_for(session, settings, user_id).state == "trial"


def test_expired_diary_resumes_after_a_captured_invoice(cleanup) -> None:
    settings, pg, config = cleanup
    settings = billing(settings).model_copy(
        update={
            "billing_checkout_enabled": True,
            "whatsapp_trial_gate": "all",
        }
    )
    phone = joined(pg, settings, config, FIRST, days_ago=40)
    user_id = phone.household()
    now = datetime.now(UTC)
    sub_id = "sub_" + uuid4().hex
    inv_id, pay_id = "inv_" + uuid4().hex, "pay_" + uuid4().hex
    with pg() as session:
        enrollment = RazorpayEnrollment(
            user_id=user_id,
            subscription_id=sub_id,
            plan_id="plan_Fake",
            status="authenticated",
            started_via="link",
            expires_at=now + timedelta(hours=2),
        )
        session.add(enrollment)
        session.commit()
        with pytest.raises(ValueError, match="open checkout"):
            cli.set_trial_end(session, user_id, restore=False)

    (pending,) = phone.say("milk 200")
    assert pending["text"].startswith(english.AUTOPAY_TRIAL_ENDED)
    assert english.AUTOPAY_ON in pending["text"] and "url_button" not in pending
    with pg() as session:
        enrollment = checkout.open_enrollment(session, user_id)
        assert enrollment is not None
        invoice = razorpay.Invoice(
            id=inv_id,
            payment_id=pay_id,
            status="paid",
            currency="INR",
            amount=9900,
            amount_paid=9900,
            billing_start=int(now.timestamp()),
            billing_end=int((now + timedelta(days=30)).timestamp()),
        )
        provider = SimpleNamespace(
            payment=lambda _: razorpay.Payment(
                id=pay_id,
                invoice_id=inv_id,
                status="captured",
                currency="INR",
                amount=9900,
                method="upi",
            )
        )
        assert checkout.apply_invoice(session, provider, enrollment, invoice, now)
        session.commit()
    (saved,) = phone.say("milk 200")
    assert saved["text"].startswith("✅ Saved")


def test_a_pay_link_gives_razorpay_the_households_number(cleanup, monkeypatch, caplog) -> None:
    """The link goes only to the household's own chat, so its holder needn't sign in or type the
    number; an old link, "sign out everywhere" and STOP all end that (trial set-up round)."""
    caplog.set_level("DEBUG")
    settings, pg, config = cleanup
    settings = billing(settings).model_copy(
        update={
            "billing_checkout_enabled": True,
            "razorpay_key_id": "rzp_test_checkout",
        }
    )
    phone = joined(pg, settings, config, FIRST, days_ago=2)
    with pg() as session:
        user = session.get(User, phone.household())
        user_id, epoch = user.id, user.session_epoch
        pay_token = links.token(settings, user_id, epoch, "en")
    week_old = Fernet(session_key(settings)).encrypt_at_time(
        f"{links.PREFIX}{user_id}:{epoch}:en".encode(), int(time.time()) - links.SECONDS - 60
    )
    checkout_view = {
        "id": uuid4(),
        "subscription_id": "sub_checkout",
        "first_charge_at": None,
    }
    monkeypatch.setattr(checkout, "start", lambda *args, **kwargs: SimpleNamespace(**checkout_view))
    url = "/api/v1/billing/link"
    start = {"token": pay_token, "provider": "razorpay", "prefill_whatsapp": True}
    with TestClient(create_app(settings)) as holder:
        view = holder.post(url, json={"token": pay_token})
        # The page says the number will be passed on; it is never in the page's own data.
        assert view.json()["can_prefill_whatsapp"] is True and FIRST not in view.text
        result = holder.post(url + "/checkout", json=start)
        assert result.json()["prefill_contact"] == "+" + FIRST
        assert "no-store" in result.headers["Cache-Control"]
        without = holder.post(url + "/checkout", json={**start, "prefill_whatsapp": False})
        assert without.json()["prefill_contact"] is None
        for token in (week_old.decode(), pay_token[:-4] + "AAAA"):
            refused = holder.post(url + "/checkout", json={**start, "token": token})
            assert refused.status_code == 410 and FIRST not in refused.text
        phone.say("stop")
        assert holder.post(url, json={"token": pay_token}).json()["can_prefill_whatsapp"] is False
        assert holder.post(url + "/checkout", json=start).json()["prefill_contact"] is None
        phone.say("start")
        with pg() as session:
            session.get(User, user_id).session_epoch += 1
            session.commit()
        assert holder.post(url + "/checkout", json=start).status_code == 410
    assert FIRST not in caplog.text and pay_token not in caplog.text


@pytest.mark.parametrize(
    ("command", "words", "language"),
    [("english", english, "en"), ("hindi", hindi, "hi"), ("ml", malayalam, "ml")],
)
def test_direct_whatsapp_signup_without_free_entries_waits_for_trial_setup(
    cleanup, command, words, language
):
    settings, pg, config = cleanup
    settings = trial_signup(settings, whatsapp_trial_free_entries=0)
    phone = Phone(pg, settings, config, FIRST)
    (welcome,) = phone.say("Hi FinBoy")
    assert welcome["url_button"][0] == english.START_TRIAL_BUTTON
    assert phone.say(command)
    for replies in (phone.say("today"), *(media(phone, k) for k in ("audio", "image", "document"))):
        (offer,) = replies
        label, url = offer["url_button"]
        assert label == words.START_TRIAL_BUTTON and len(label) <= 20
        with pg() as session:
            holder = links.read(session, settings, url.split("#", 1)[1])
            assert holder.user_id == phone.household()
            assert holder.language == language
    with TestClient(create_app(settings)) as browser:
        sign_in_with_whatsapp(browser, phone)
        assert browser.post("/api/v1/auth/whatsapp/complete").status_code == 200
        plan = browser.get("/api/v1/auth/session").json()["plan"]
        assert plan["state"] == "free" and plan["awaiting_trial"]
        assert browser.get("/api/v1/money/summary").status_code == 200
    assert phone.say("stop")
    assert phone.say("start")
    with pg() as session:
        now = datetime.now(UTC)
        end = now.replace(microsecond=0) + timedelta(days=30)
        enrollment = RazorpayEnrollment(
            user_id=phone.household(),
            subscription_id="sub_" + uuid4().hex,
            plan_id="plan_Fake",
            status="created",
            started_via="link",
            expires_at=now + timedelta(hours=2),
            first_charge_at=end,
            starts_trial=True,
        )
        session.add(enrollment)
        checkout.apply_snapshot(
            session,
            enrollment,
            razorpay.SubscriptionState(
                id=enrollment.subscription_id,
                plan_id=enrollment.plan_id,
                status="authenticated",
                quantity=1,
                start_at=int(end.timestamp()),
            ),
            now,
        )
        session.commit()
    assert phone.say("english")
    assert phone.say("milk 50")[0]["text"].startswith("✅ Saved")


def test_web_whatsapp_signup_keeps_the_existing_trial(cleanup):
    settings, pg, config = cleanup
    settings = billing(settings).model_copy(
        update={"billing_checkout_enabled": True, "whatsapp_trial_setup_required": True}
    )
    phone = Phone(pg, settings, config, SECOND)
    with TestClient(create_app(settings)) as browser:
        sign_in_with_whatsapp(browser, phone)
        assert browser.post("/api/v1/auth/whatsapp/complete").status_code == 200
    assert phone.say("milk 200")[0]["text"].startswith("✅ Saved")
    with pg() as session:
        user = session.get(User, phone.household())
        assert not user.trial_requires_setup
        assert plans.plan_for(session, settings, user.id).state == "trial"


def test_fresh_handset_rollout_only_changes_the_selected_signup(cleanup):
    settings, pg, config = cleanup
    settings = billing(settings).model_copy(
        update={
            "billing_checkout_enabled": True,
            "whatsapp_trial_setup_required": True,
            "whatsapp_trial_setup_tester_hash": config.digest("sender", FIRST),
        }
    )
    tester = Phone(pg, settings, config, FIRST)
    other = Phone(pg, settings, config, SECOND)
    assert tester.say("Hi FinBoy")[0]["text"] == english.WELCOME_BEFORE_TRIAL
    (welcome,) = other.say("Hi FinBoy")
    assert welcome["text"] == english.WELCOME and "url_button" not in welcome
    replies = other.say("milk 30")
    assert replies[0]["text"].startswith("✅ Saved")
    assert not any("url_button" in reply for reply in replies)  # no trial invitation
    with pg() as session:
        assert session.get(User, tester.household()).trial_requires_setup
        assert not session.get(User, other.household()).trial_requires_setup


@pytest.mark.parametrize(
    ("command", "words"), [("english", english), ("hindi", hindi), ("ml", malayalam)]
)
def test_direct_whatsapp_signup_saves_five_free_entries_before_the_trial(cleanup, command, words):
    settings, pg, config = cleanup
    settings = trial_signup(settings)
    phone = Phone(pg, settings, config, FIRST)
    (welcome,) = phone.say("Hi FinBoy")
    assert welcome["text"] == english.WELCOME_BEFORE_TRIAL and "url_button" not in welcome
    assert phone.say(command)
    # Photos and statements wait for the trial; a photo's reply says to type or say it instead.
    (photo,) = media(phone, "image")
    assert photo["text"] == words.FREE_ENTRIES_PHOTO + "\n\n" + words.START_TRIAL_MESSAGE
    assert photo["url_button"][0] == words.START_TRIAL_BUTTON
    (statement,) = media(phone, "document")
    assert statement["text"] == words.START_TRIAL_MESSAGE
    # The first entry is saved and only asks for one more.
    (card,) = phone.say("milk 50")
    assert card["buttons"] and words.FIRST_SAVED in card["text"]
    assert words.AUTOPAY_HINT not in card["text"]
    (second,) = phone.say("bread 30")
    assert second["buttons"] and words.FIRST_SAVED not in second["text"]
    # Start My Free Trial follows the third one's card, once.
    third, invite = phone.say("rice 90")
    assert third["buttons"] and invite["text"] == words.START_TRIAL_MESSAGE
    label, url = invite["url_button"]
    assert label == words.START_TRIAL_BUTTON
    with pg() as session:
        assert links.read(session, settings, url.split("#", 1)[1]).user_id == phone.household()
    # Correcting the third entry, or putting it back, isn't a new one: no second card.
    assert phone.tap([third], "amount")
    (fixed,) = phone.say("95")
    (undone,) = phone.tap([fixed], "undo")
    (back,) = phone.tap([undone], "putback")
    assert back["buttons"] and "url_button" not in back
    for free in ("soap 40", "tea 10"):
        (saved,) = phone.say(free)
        assert saved["buttons"] and "url_button" not in saved
    # The sixth waits for the trial, and says so.
    (paused,) = phone.say("eggs 60")
    assert paused["text"] == words.FREE_ENTRIES_USED + "\n\n" + words.START_TRIAL_MESSAGE
    assert paused["url_button"][0] == words.START_TRIAL_BUTTON
    with pg() as session:
        household = phone.household()
        made = select(func.count()).select_from(Transaction).where(Transaction.user_id == household)
        assert session.scalar(made) == 5
        assert plans.plan_for(session, settings, household).awaiting_trial


def test_cards_still_take_fixes_after_the_free_entries(cleanup):
    settings, pg, config = cleanup
    phone = Phone(pg, trial_signup(settings, whatsapp_trial_free_entries=2), config, FIRST)
    assert phone.say("Hi FinBoy")
    (first,) = phone.say("milk 50")
    second, _invite = phone.say("bread 30")  # with two free entries, the last one brings it
    (checkup,) = phone.say("this month")
    assert checkup["text"].startswith(english.FREE_ENTRIES_USED)
    (ask,) = phone.tap([second], "amount")
    assert ask["text"] == english.CHANGE_ASK.format(amount="₹30")
    (fixed,) = phone.say("40")
    assert "url_button" not in fixed and "40" in fixed["text"]
    (undone,) = phone.tap([first], "undo")
    assert "url_button" not in undone
    # Undo keeps the record (rejected), so it doesn't hand a free entry back.
    (still,) = phone.say("eggs 60")
    assert still["text"].startswith(english.FREE_ENTRIES_USED)


def test_a_voice_note_is_a_free_entry_before_the_trial(cleanup, monkeypatch):
    settings, pg, config = cleanup
    downloads: list[str] = []

    def download(_client, media_id: str, _mime_type: str) -> DownloadedMedia:
        downloads.append(media_id)
        return DownloadedMedia(b"synthetic audio", "audio/ogg")

    monkeypatch.setattr(Meta, "download_audio", download, raising=False)
    monkeypatch.setattr(
        pilot.speech,
        "transcribe_audio",
        lambda **_kwargs: Transcript(transcript="petrol 500", detected_language="en"),
    )
    phone = Phone(pg, trial_signup(settings, whatsapp_trial_free_entries=1), config, FIRST)
    assert phone.say("Hi FinBoy")
    card, invite = media(phone, "audio")
    assert card["text"].startswith("✅ Saved")
    assert invite["url_button"][0] == english.START_TRIAL_BUTTON
    # Once the free entries are used a voice note waits, before anything is downloaded.
    (paused,) = media(phone, "audio")
    assert paused["text"].startswith(english.FREE_ENTRIES_USED)
    assert len(downloads) == 1
