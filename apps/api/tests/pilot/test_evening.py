"""The evening check-in (docs/evening-round/contract.md, Jira SCRUM-18/61/62/65)."""

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from finboy.core.clock import today_ist
from finboy.db.models.advisor import AdvisorNudge
from finboy.db.models.ledger import Transaction
from finboy.db.models.whatsapp import WhatsAppEveningSend, WhatsAppPrompt
from finboy.services.whatsapp import coach, evening, hindi, pilot
from finboy.services.whatsapp.capture import Capture
from finboy.services.whatsapp.statement import Statement
from sqlalchemy import select

from .conftest import Household

IST = evening.reminders.IST
NOTHING = {"sent": 0, "failed": 0, "unknown": 0, "skipped": 0}
NUMBER = "919000000002"


def on(household: Household) -> None:
    household.settings = household.settings.model_copy(update={"evening_checkin_enabled": True})


def saves(household: Household, monkeypatch, amount: int = 2000) -> None:
    """The next message reads as one payment, and the pipeline saves it as a new record. The
    household is past its first entry, which no offer follows (test_first_evening.py)."""
    household.started()
    reading = Statement("spent", amount, None, "unknown", today_ist(), "groceries")  # type: ignore[arg-type]
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: [reading])
    record = household.record(amount=amount)
    monkeypatch.setattr(
        pilot.capture, "record_voice", lambda *_args, **_kwargs: Capture("saved", 0, None, record)
    )


def offers(household: Household) -> list[dict]:
    return [item for item in household.sent if item.get("offer")]


def test_the_check_in_is_offered_once_after_a_saved_entry(household, monkeypatch) -> None:
    on(household)
    saves(household, monkeypatch)
    assert household.say("चाय 20") is None
    (offer,) = offers(household)
    assert offer["text"] == hindi.EVENING_ASK
    assert [title for _, title in offer["buttons"]] == [hindi.EVENING_YES, hindi.EVENING_NO]
    assert household.binding.evening_offered_at is not None
    saves(household, monkeypatch, 3000)
    household.say("ऑटो 30")
    assert len(offers(household)) == 1, "never offered twice"


def test_no_offer_while_the_check_in_is_off_or_nothing_was_saved(household, monkeypatch) -> None:
    saves(household, monkeypatch)
    household.say("चाय 20")
    assert offers(household) == []  # the flag is off
    on(household)
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: [Statement("unclear")])
    household.say("नमस्ते जी")
    assert offers(household) == [] and household.binding.evening_offered_at is None


def test_yes_opts_in_and_no_only_declines(household, monkeypatch) -> None:
    on(household)
    saves(household, monkeypatch)
    household.say("चाय 20")
    yes, no = (key for key, _ in offers(household)[0]["buttons"])
    assert household.tap("evening", button=yes) is None
    assert household.binding.evening_opt_in_at is not None
    assert household.texts()[-1] == hindi.EVENING_ON
    assert household.tap("noevening", button=no) is not None  # that card is answered


def test_no_keeps_the_household_out_and_evening_on_brings_it_in(household, monkeypatch) -> None:
    on(household)
    saves(household, monkeypatch)
    household.say("चाय 20")
    no = offers(household)[0]["buttons"][1][0]
    assert household.tap("noevening", button=no) is None
    assert household.binding.evening_opt_in_at is None
    assert household.texts()[-1] == hindi.EVENING_DECLINED
    assert household.say("शाम रिमाइंडर चालू") is None
    assert household.binding.evening_opt_in_at is not None
    assert household.say("evening off") is None
    assert household.binding.evening_opt_in_at is None
    assert household.texts()[-1] == hindi.EVENING_OFF


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("evening on", True),
        ("Evening off.", False),
        ("शाम रिमाइंडर चालू", True),
        ("शाम का रिमाइंडर बंद करो", False),
        ("ഓർമ്മപ്പെടുത്തൽ ഓൺ", True),
        ("ഓർമ്മപ്പെടുത്തൽ ഓഫ്", False),
        ("evening tea 20", None),
    ],
)
def test_evening_on_and_off_in_three_languages(text: str, value: bool | None) -> None:
    found = evening.command(text)
    assert (found is not None) == (value is not None)


# The sender. The week of `today_ist()` is used, so records saved "today" fall inside it.
def this_week(weekday: int) -> date:
    today = today_ist()
    return today - timedelta(days=today.weekday()) + timedelta(days=weekday)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), IST)


def opted_in(household: Household, config, *, last: datetime) -> None:
    household.binding.sender_hash = config.digest("sender", NUMBER)
    household.binding.evening_opt_in_at = datetime.now(UTC)
    household.binding.last_inbound_at = last.astimezone(UTC)
    household.session.commit()


def confirmed(household: Household, amount: int) -> None:
    row = household.session.get(Transaction, household.record(amount=amount))
    row.status = "confirmed"
    household.session.commit()


@pytest.fixture
def sender(household, settings, channel):
    """Settings with the check-in on and both templates, the household's number, a fake client."""
    config = replace(channel, allowlist={**channel.allowlist, NUMBER: household.user_id})
    client = MagicMock()
    client.send_buttons.return_value = "wamid.evening"
    client.send_template.return_value = "wamid.template"
    templated = settings.model_copy(
        update={
            "evening_checkin_enabled": True,
            "whatsapp_evening_template": "finboy_evening_checkin",
            "whatsapp_weekly_template": "finboy_weekly_summary",
        }
    )
    return templated, config, client


def test_inside_the_window_a_message_goes_once_in_the_evening(
    household, pilot_factory, sender
) -> None:
    settings, config, client = sender
    saturday = this_week(5)
    opted_in(household, config, last=at(saturday - timedelta(days=1), 21))
    run = lambda when: evening.send_evenings(pilot_factory, settings, config, client, when)  # noqa: E731
    assert run(at(saturday, 18, 59)) == NOTHING
    assert run(at(saturday, 21)) == NOTHING
    off = settings.model_copy(update={"evening_checkin_enabled": False})
    assert evening.send_evenings(pilot_factory, off, config, client, at(saturday, 20)) == NOTHING
    assert run(at(saturday, 20)) == {**NOTHING, "sent": 1}
    assert run(at(saturday, 20, 30)) == NOTHING, "one a day"
    call = client.send_buttons.call_args
    assert call.args == (NUMBER,) and call.kwargs["text"].startswith("नमस्ते 👋")
    titles = [title for _, title in call.kwargs["buttons"]]
    assert titles == [hindi.EVENING_ADD, hindi.EVENING_NOTHING, hindi.EVENING_STOP]
    client.send_template.assert_not_called()
    household.session.expire_all()
    row = household.session.scalars(select(WhatsAppEveningSend)).one()
    assert (row.kind, row.via, row.state, row.day) == ("evening", "message", "sent", saturday)


def test_outside_the_window_the_template_goes_with_its_quick_replies(
    household, pilot_factory, sender
) -> None:
    settings, config, client = sender
    saturday = this_week(5)
    opted_in(household, config, last=at(saturday - timedelta(days=3), 21))
    no_template = settings.model_copy(update={"whatsapp_evening_template": None})
    counts = evening.send_evenings(pilot_factory, no_template, config, client, at(saturday, 20))
    assert counts == {**NOTHING, "skipped": 1}, "no template: only inside the window"
    assert evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20)) == {
        **NOTHING,
        "sent": 1,
    }
    call = client.send_template.call_args
    assert call.args == (NUMBER,) and call.kwargs["name"] == "finboy_evening_checkin"
    assert call.kwargs["language"] == "hi" and call.kwargs["parameters"][0].startswith("₹")
    assert len(call.kwargs["quick_replies"]) == 3
    assert all(key.startswith("fb1:") for key in call.kwargs["quick_replies"])


def test_no_check_in_on_a_day_they_wrote_or_after_stop(household, pilot_factory, sender) -> None:
    settings, config, client = sender
    saturday = this_week(5)
    opted_in(household, config, last=at(saturday, 10))  # they wrote this morning
    assert evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20)) == (
        NOTHING
    )
    opted_in(household, config, last=at(saturday - timedelta(days=1), 21))
    household.binding.enabled = False  # STOP
    household.session.commit()
    assert evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20)) == (
        NOTHING
    )
    client.send_buttons.assert_not_called()


def test_one_unasked_message_a_day_counting_the_coach(household, pilot_factory, sender) -> None:
    settings, config, client = sender
    saturday = this_week(5)
    opted_in(household, config, last=at(saturday - timedelta(days=1), 21))
    household.session.add(
        AdvisorNudge(
            id=uuid4(),
            binding_id=household.binding.id,
            user_id=household.user_id,
            kind="weekly_recap",
            period_key="k",
            day=saturday,
            via="message",
            state="sent",
        )
    )
    household.session.commit()
    assert evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20)) == (
        NOTHING
    )
    # And the coach skips a household that already had its evening check-in.
    household.session.query(AdvisorNudge).delete()
    household.session.commit()
    evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20))
    with pilot_factory() as session:
        assert coach.due(session, saturday) == []


def test_seven_unanswered_check_ins_pause_until_they_write(
    household, pilot_factory, sender
) -> None:
    settings, config, client = sender
    saturday = this_week(5)
    last = at(saturday - timedelta(days=9), 21).astimezone(UTC)
    opted_in(household, config, last=last)
    for number in range(7):
        household.session.add(
            WhatsAppEveningSend(
                id=uuid4(),
                binding_id=household.binding.id,
                day=saturday - timedelta(days=8 - number),
                kind="evening",
                via="template",
                state="sent",
                created_at=last + timedelta(days=1 + number),
            )
        )
    household.session.commit()
    assert evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20)) == (
        NOTHING
    )
    opted_in(household, config, last=at(saturday - timedelta(days=1), 21))  # they wrote again
    assert evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20)) == {
        **NOTHING,
        "sent": 1,
    }


def test_sunday_brings_the_week_in_place_of_the_ask(household, pilot_factory, sender) -> None:
    settings, config, client = sender
    sunday = this_week(6)
    confirmed(household, 30000)
    opted_in(household, config, last=at(sunday - timedelta(days=4), 21))
    assert evening.send_evenings(pilot_factory, settings, config, client, at(sunday, 20)) == {
        **NOTHING,
        "sent": 1,
    }
    call = client.send_template.call_args
    assert call.kwargs["name"] == "finboy_weekly_summary"
    assert call.kwargs["parameters"] == ["₹300", "राशन-किराना", "₹300", "₹300 ज़्यादा"]
    household.session.expire_all()
    assert household.session.scalars(select(WhatsAppEveningSend.kind)).one() == "weekly"


def test_without_the_weekly_template_sunday_gets_the_usual_check_in(
    household, pilot_factory, sender
) -> None:
    settings, config, client = sender
    sunday = this_week(6)
    confirmed(household, 30000)
    opted_in(household, config, last=at(sunday - timedelta(days=4), 21))
    plain = settings.model_copy(update={"whatsapp_weekly_template": None})
    evening.send_evenings(pilot_factory, plain, config, client, at(sunday, 20))
    assert client.send_template.call_args.kwargs["name"] == "finboy_evening_checkin"


def test_stop_under_a_check_in_still_works_after_nothing_today(
    household, pilot_factory, sender, monkeypatch
) -> None:
    settings, config, client = sender
    on(household)
    saturday = this_week(5)
    opted_in(household, config, last=at(saturday - timedelta(days=1), 21))
    evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20))
    keys = [key for key, _ in client.send_buttons.call_args.kwargs["buttons"]]
    household.session.expire_all()
    assert household.tap("nothing", button=keys[1]) is None
    assert household.texts()[-1] == hindi.EVENING_NOTHING_REPLY
    assert household.tap("stopevening", button=keys[2]) is None
    assert household.binding.evening_opt_in_at is None
    assert household.texts()[-1] == hindi.EVENING_OFF
    prompt = household.session.scalars(
        select(WhatsAppPrompt).where(WhatsAppPrompt.purpose == "evening")
    ).one()
    assert prompt.state == "answered"


# docs/first-day-round/contract.md: a household waiting to start its trial is offered the check-in
# too, after Start My Free Trial, in the reply's follow-up slot.
def test_after_start_my_free_trial_the_offer_takes_the_follow_up_slot(
    household, monkeypatch
) -> None:
    on(household)
    saves(household, monkeypatch)
    invited: list[bool] = []

    def invite(_conversation) -> bool:
        invited.append(True)
        return True  # Start My Free Trial took the offer slot

    monkeypatch.setattr(pilot.premium, "invite", invite)
    assert household.say("चाय 20") is None
    (ask,) = [item for item in household.sent if item.get("text") == hindi.EVENING_ASK]
    assert ask["reminder"] is True and ask["offer"] is False
    assert invited == [True] and household.binding.evening_offered_at is not None


def test_without_an_invitation_the_offer_keeps_its_own_slot(household, monkeypatch) -> None:
    on(household)
    saves(household, monkeypatch)
    monkeypatch.setattr(pilot.premium, "invite", lambda _conversation: False)
    household.say("चाय 20")
    (offer,) = offers(household)
    assert offer["text"] == hindi.EVENING_ASK and offer["reminder"] is False


def test_no_offer_once_the_entries_wait_for_the_trial(household, monkeypatch) -> None:
    on(household)
    saves(household, monkeypatch)
    household.self_serve = True
    monkeypatch.setattr(pilot.premium, "invite", lambda _conversation: False)
    monkeypatch.setattr(evening.premium, "diary_paused", lambda *_args: True)
    household.say("चाय 20")
    assert [item for item in household.sent if item.get("text") == hindi.EVENING_ASK] == []
    assert household.binding.evening_offered_at is None, "offered once the trial starts"


def test_the_check_in_skips_a_household_whose_entries_wait_for_the_trial(
    household, pilot_factory, sender, monkeypatch
) -> None:
    settings, config, client = sender
    saturday = this_week(5)
    opted_in(household, config, last=at(saturday - timedelta(days=1), 21))
    monkeypatch.setattr(evening, "due", lambda _session, _today: [(household.binding, True)])
    monkeypatch.setattr(evening.premium, "diary_paused", lambda *_args: True)
    counts = evening.send_evenings(pilot_factory, settings, config, client, at(saturday, 20))
    assert counts == {**NOTHING, "skipped": 1}
    client.send_buttons.assert_not_called()
    client.send_template.assert_not_called()
