"""The one message on a new household's first evening (docs/day-two-round/contract.md): who gets
it, once only, both texts, its three buttons, and the offer's card holding back meanwhile."""

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.advisor import AdvisorNudge
from finboy.db.models.core import User
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppEveningSend, WhatsAppPrompt
from finboy.services.whatsapp import english, evening, hindi, malayalam, pilot
from finboy.services.whatsapp.meta import MetaUnavailable, SendUnknown
from sqlalchemy import select

from .conftest import Household
from .test_evening import IST, NOTHING, NUMBER, saves

SENT = {**NOTHING, "sent": 1}


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), IST)


def joined(household: Household, *, when: datetime, wrote: datetime) -> None:
    """The household joined by itself at `when` and last wrote at `wrote`."""
    user = household.session.get(User, household.user_id)
    user.pilot, user.joined_via = False, "whatsapp"
    user.consented_at = when.astimezone(UTC)
    household.binding.consented_at = when.astimezone(UTC)
    household.binding.last_inbound_at = wrote.astimezone(UTC)
    household.session.commit()


def spent(household: Household, *amounts: int) -> None:
    for amount in amounts:
        household.session.get(Transaction, household.record(amount=amount)).status = "confirmed"
    household.session.commit()


@pytest.fixture
def job(household, pilot_factory, settings, channel):
    """Runs the evening job with the first evening on, for a household that joined this morning."""
    config = replace(channel, allowlist={**channel.allowlist, NUMBER: household.user_id})
    household.binding.sender_hash = config.digest("sender", NUMBER)
    client = MagicMock()
    client.send_buttons.return_value = "wamid.first"
    on = settings.model_copy(
        update={"evening_checkin_enabled": True, "evening_first_enabled": True}
    )
    household.settings = on
    joined(household, when=at(today_ist(), 10), wrote=at(today_ist(), 10, 5))

    def run(when: datetime, **changes) -> dict[str, int]:
        counts = evening.send_evenings(
            pilot_factory, on.model_copy(update=changes), config, client, when
        )
        household.session.expire_all()
        return counts

    run.client = client
    return run


def test_a_new_household_hears_once_what_it_spent_today(household, job) -> None:
    today = today_ist()
    spent(household, 2000, 3000)
    assert job(at(today, 20)) == SENT
    call = job.client.send_buttons.call_args
    assert call.args == (NUMBER,) and call.kwargs["text"] == hindi.first_evening(5000, 2)
    titles = [title for _, title in call.kwargs["buttons"]]
    assert titles == [hindi.EVENING_ADD, hindi.EVENING_DAILY, hindi.EVENING_NO]
    row = household.session.scalars(select(WhatsAppEveningSend)).one()
    assert (row.kind, row.via, row.state, row.day) == ("first", "message", "sent", today)
    # Once ever: not at 20:30, not tomorrow, and no offer card later.
    assert household.binding.evening_offered_at is not None
    assert job(at(today, 20, 30)) == NOTHING
    joined(household, when=at(today, 10), wrote=at(today + timedelta(days=1), 9))
    assert job(at(today + timedelta(days=1), 20)) == NOTHING


def test_one_that_saved_nothing_is_asked_what_it_spent(household, job) -> None:
    assert job(at(today_ist(), 20)) == SENT
    assert job.client.send_buttons.call_args.kwargs["text"] == hindi.FIRST_EVENING_ASK


@pytest.mark.parametrize(
    "reason",
    ["off", "wrote_just_now", "stopped", "answered_an_offer", "switched_on", "pilot"]
    + ["joined_long_ago", "outside_the_window", "nudged_today", "paused"],
)
def test_who_never_gets_it(household, job, monkeypatch, reason: str) -> None:
    today, changes, expected = today_ist(), {}, NOTHING
    binding, session = household.binding, household.session
    if reason == "off":
        changes = {"evening_first_enabled": False}
    elif reason == "wrote_just_now":
        joined(household, when=at(today, 10), wrote=at(today, 19, 30))
    elif reason == "stopped":
        binding.enabled = False
    elif reason == "answered_an_offer":
        binding.evening_offered_at = datetime.now(UTC)
    elif reason == "switched_on":  # it gets the usual check-in, on days it hasn't written
        binding.evening_opt_in_at = datetime.now(UTC)
    elif reason == "pilot":
        session.get(User, household.user_id).joined_via = None
    elif reason == "joined_long_ago":
        joined(household, when=at(today - timedelta(days=3), 10), wrote=at(today, 10))
    elif reason == "outside_the_window":
        early = at(today - timedelta(days=1), 19)
        joined(household, when=early, wrote=early)
    elif reason == "nudged_today":
        nudge = {"kind": "weekly_recap", "period_key": "k", "via": "message", "state": "sent"}
        ids = {"id": uuid4(), "binding_id": binding.id, "user_id": household.user_id}
        session.add(AdvisorNudge(**ids, **nudge, day=today))
    else:
        monkeypatch.setattr(evening.premium, "diary_paused", lambda *_args: True)
        expected = {**NOTHING, "skipped": 1}
    session.commit()
    assert job(at(today, 20), **changes) == expected
    job.client.send_buttons.assert_not_called()
    job.client.send_template.assert_not_called()


def test_the_seven_oclock_run_is_only_for_last_nights_late_joiners(household, job) -> None:
    today = today_ist()
    assert job(at(today, 19)) == NOTHING, "it joined this morning, so it hears at 8"
    late = at(today - timedelta(days=1), 20, 10)
    joined(household, when=late, wrote=late + timedelta(minutes=50))
    assert job(at(today, 19)) == SENT
    # The usual check-in never comes that early.
    household.session.query(WhatsAppEveningSend).delete()
    household.binding.evening_opt_in_at = datetime.now(UTC)
    household.session.commit()
    assert job(at(today, 19)) == NOTHING
    assert job(at(today, 20)) == SENT
    assert household.session.scalars(select(WhatsAppEveningSend.kind)).one() == "evening"


def test_its_buttons_add_switch_on_or_decline(household, job) -> None:
    job(at(today_ist(), 20))
    keys = [key for key, _ in job.client.send_buttons.call_args.kwargs["buttons"]]
    assert household.tap("addnow", button=keys[0]) is None
    assert household.texts()[-1] == hindi.EVENING_ADD_REPLY
    # "Add now" leaves the card open, so the household can still ask for a daily one.
    assert household.tap("evening", button=keys[1]) is None
    assert household.binding.evening_opt_in_at is not None
    assert household.texts()[-1] == hindi.EVENING_ON


def test_no_thanks_switches_nothing_on(household, job) -> None:
    job(at(today_ist(), 20))
    keys = [key for key, _ in job.client.send_buttons.call_args.kwargs["buttons"]]
    assert household.tap("noevening", button=keys[2]) is None
    assert household.binding.evening_opt_in_at is None
    assert household.texts()[-1] == hindi.EVENING_DECLINED


@pytest.mark.parametrize(
    ("error", "state", "offered"),
    [(MetaUnavailable, "failed", False), (SendUnknown, "unknown", True)],
)
def test_a_send_that_failed_leaves_the_offer_for_later(
    household, job, error, state: str, offered: bool
) -> None:
    job.client.send_buttons.side_effect = error
    assert job(at(today_ist(), 20)) == {**NOTHING, state: 1}
    assert (household.binding.evening_offered_at is not None) == offered


def offered(household: Household) -> bool:
    return any(item.get("text") == hindi.EVENING_ASK for item in household.sent)


def test_the_offers_card_waits_until_the_first_evening_has_passed(
    household, job, monkeypatch
) -> None:
    household.self_serve = True
    now = datetime.now(UTC)
    joined(household, when=now - timedelta(hours=3), wrote=now)
    saves(household, monkeypatch)
    assert household.say("चाय 20") is None
    assert not offered(household)
    joined(household, when=now - timedelta(days=2, minutes=1), wrote=now)
    saves(household, monkeypatch, 3000)
    household.say("ऑटो 30")
    assert offered(household), "its first evening passed without a message"


def test_the_offers_card_never_follows_the_first_entry(household, monkeypatch) -> None:
    household.settings = household.settings.model_copy(update={"evening_checkin_enabled": True})
    saves(household, monkeypatch)
    household.session.query(evening.prompts.WhatsAppPrompt).delete()  # so this is the first
    household.session.commit()
    household.say("चाय 20")
    assert household.texts() and not offered(household)
    saves(household, monkeypatch, 3000)
    household.say("ऑटो 30")
    assert offered(household)


@pytest.mark.parametrize("words", [english, hindi, malayalam])
def test_the_words_fit_in_every_language(words) -> None:
    for title in (words.EVENING_ADD, words.EVENING_DAILY, words.EVENING_NO):
        assert len(title.encode("utf-16-le")) // 2 <= 20
    one, two = words.first_evening(2000, 1), words.first_evening(5000, 2)
    assert "₹20" in one and "₹50" in two and one.startswith("🌙")
    assert "20*" in words.FIRST_EVENING_ASK


# A typed yes or no counts as the button when the question is the last thing FinBoy sent.
@pytest.mark.parametrize(
    ("text", "switched_on", "reply"),
    [
        ("yes", False, hindi.EVENING_ADD_REPLY),  # "Anything else today?" — yes, there is more
        ("ok", False, hindi.EVENING_ADD_REPLY),
        ("nothing", False, hindi.EVENING_DECLINED),
        ("कुछ नहीं", False, hindi.EVENING_DECLINED),
        ("ഒന്നുമില്ല", False, malayalam.EVENING_DECLINED),
    ],
)
def test_a_typed_answer_to_the_first_evenings_question(
    household, job, text, switched_on, reply
) -> None:
    if reply == malayalam.EVENING_DECLINED:
        household.binding.language = "ml"
        household.session.commit()
    assert job(at(today_ist(), 20)) == SENT
    assert household.say(text) is None
    assert household.texts()[-1] == reply
    assert (household.binding.evening_opt_in_at is not None) == switched_on


@pytest.mark.parametrize(("text", "on"), [("हाँ", True), ("ok", True), ("नहीं", False)])
def test_a_typed_answer_to_the_offers_card(household, monkeypatch, text: str, on: bool) -> None:
    household.settings = household.settings.model_copy(update={"evening_checkin_enabled": True})
    saves(household, monkeypatch)
    household.say("चाय 20")
    assert offered(household)
    assert household.say(text) is None
    assert household.texts()[-1] == (hindi.EVENING_ON if on else hindi.EVENING_DECLINED)
    assert (household.binding.evening_opt_in_at is not None) == on


def test_yes_after_another_card_is_not_for_the_offer(household, monkeypatch) -> None:
    household.settings = household.settings.model_copy(update={"evening_checkin_enabled": True})
    monkeypatch.setattr(pilot.premium, "entries_made", lambda _conversation: 2)
    saves(household, monkeypatch)
    household.say("चाय 20")
    saves(household, monkeypatch, 3000)
    household.say("ऑटो 30")  # its card is newer than the offer's
    assert household.say("yes") is None
    assert household.texts()[-1] == f"👍 {hindi.NEXT_SPEND}"
    assert household.binding.evening_opt_in_at is None


def test_yes_long_after_the_offer_switches_nothing_on(household, monkeypatch) -> None:
    household.settings = household.settings.model_copy(update={"evening_checkin_enabled": True})
    monkeypatch.setattr(pilot.premium, "entries_made", lambda _conversation: 2)
    saves(household, monkeypatch)
    household.say("चाय 20")
    card = household.session.scalars(
        select(WhatsAppPrompt).where(WhatsAppPrompt.purpose == "evening_opt_in")
    ).one()
    for prompt in household.session.scalars(select(WhatsAppPrompt)):
        prompt.created_at = card.created_at - timedelta(minutes=31, seconds=prompt is not card)
    household.session.commit()
    household.say("yes")
    assert household.binding.evening_opt_in_at is None
