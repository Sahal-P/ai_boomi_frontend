"""The watch job (docs/safety-net-round/contract.md): the outage of 23 December 2026 replayed, the
WhatsApp token running out, a missing evening run or backup copy, and who is told how often."""

import json
import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
from finboy.core.clock import IST
from finboy.core.logging import JsonFormatter
from finboy.db.models.watch import WatchCheck
from finboy.db.models.whatsapp import WhatsAppEveningSend, WhatsAppReceipt
from finboy.services import watch
from finboy.services.outbound_email.resend import EmailUnavailable
from finboy.services.pilot import cli
from finboy.services.watch import Finding
from pydantic import SecretStr
from sqlalchemy import select

OWNER = "owner@example.com"
FINE = Finding("ok", expires_at=datetime(2027, 2, 21, tzinfo=UTC))
REFUSED = Finding("failing", expires_at=datetime(2026, 12, 23, 6, 37, tzinfo=UTC))


def ist(day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, second, tzinfo=IST).astimezone(UTC)


@pytest.fixture
def desk(household, settings):
    """The watch job against one household's messages, with a note of every email."""

    class Desk:
        session = household.session
        settings_ = settings.model_copy(
            update={
                "warning_email": OWNER,
                "resend_api_key": SecretStr("synthetic"),
                "web_app_url": "https://finboy.test",
            }
        )
        token = FINE
        asked = 0
        broken = False
        emails: list = []

        def message(self, at: datetime, state: str = "completed", code: str | None = None) -> None:
            self.session.add(
                WhatsAppReceipt(
                    id=uuid4(),
                    binding_id=household.binding.id,
                    inbound_message_id=uuid4().hex,
                    content_hash=uuid4().hex,
                    kind="text",
                    language="en",
                    state=state,
                    error_code=code,
                    provider_at=at,
                    received_at=at,
                )
            )
            self.session.commit()

        def lost(self, at: datetime) -> None:
            self.message(at, "failed", "provider_unavailable")

        def evening(self, at: datetime, state: str) -> None:
            self.session.add(
                WhatsAppEveningSend(
                    binding_id=household.binding.id,
                    day=at.astimezone(IST).date(),
                    kind="evening",
                    via="template",
                    state=state,
                    created_at=at,
                )
            )
            self.session.commit()

        def look(self, at: datetime, **changes) -> list[str]:
            """One run. Returns the subjects of the emails it sent."""
            before = len(self.emails)

            def ask(_settings, _now):
                self.asked += 1
                return self.token

            def send(_settings, to, message, _request_id):
                if self.broken:
                    raise EmailUnavailable
                assert to == OWNER
                self.emails.append(message)

            watch.run(
                self.session, self.settings_.model_copy(update=changes), at, ask=ask, send=send
            )
            return [message.subject for message in self.emails[before:]]

        def row(self, name: str) -> WatchCheck | None:
            return self.session.get(WatchCheck, name)

    desk = Desk()
    desk.emails = []
    return desk


ANSWERS = "FinBoy isn't answering on WhatsApp"
AGAIN = "FinBoy is answering on WhatsApp again"
TOKEN = "FinBoy's WhatsApp token has stopped working"
TOKEN_AGAIN = "FinBoy's WhatsApp token is fine again"


def test_the_outage_of_23_december_is_told_within_ten_minutes_then_daily_then_over(desk) -> None:
    desk.message(ist(22, 20, 39))
    assert desk.look(ist(23, 11, 4)) == []
    desk.token = REFUSED  # it ran out at 12:07, between two looks at the token
    assert desk.look(ist(23, 16, 1)) == []
    desk.lost(ist(23, 16, 2, 16))
    desk.lost(ist(23, 16, 2, 28))
    # One email for the one problem, with the reason in it.
    assert desk.look(ist(23, 16, 4)) == [ANSWERS]
    said = desk.emails[-1].text
    assert "The last 2 messages got no reply, since 4:02 pm on 23 December." in said
    assert "Meta refuses the WhatsApp token" in said and "/admin/system" in said
    for minutes in range(10, 400, 10):
        assert desk.look(ist(23, 16, 4) + timedelta(minutes=minutes)) == []
    desk.lost(ist(23, 22, 55, 54))
    assert desk.look(ist(24, 1, 4)) == []
    assert desk.look(ist(24, 16, 4)) == [ANSWERS]  # a day on, still down
    assert "The last 3 messages got no reply, since 4:02 pm on 23 December." in desk.emails[-1].text
    desk.token = FINE
    assert desk.look(ist(24, 17, 4)) == [TOKEN_AGAIN]
    assert "until 21 February" in desk.emails[-1].text
    assert desk.look(ist(24, 17, 14)) == []  # nobody has written yet, so it isn't over
    desk.message(ist(24, 17, 20))
    assert desk.look(ist(24, 17, 24)) == [AGAIN]
    assert "5:20 pm on 24 December" in desk.emails[-1].text
    assert desk.look(ist(24, 17, 34)) == []


def test_an_expired_token_is_told_before_anyone_writes(desk) -> None:
    desk.message(ist(22, 20, 39))
    assert desk.look(ist(23, 8, 4)) == [] and desk.asked == 1
    desk.token = REFUSED
    assert desk.look(ist(23, 13, 54)) == [] and desk.asked == 1  # asked every 6 hours
    assert desk.look(ist(23, 14, 4)) == [TOKEN] and desk.asked == 2
    # Then people write: that is new, and the token is asked at every run until it is fixed.
    desk.lost(ist(23, 16, 2))
    desk.lost(ist(23, 16, 3))
    assert desk.look(ist(23, 16, 4)) == [ANSWERS] and desk.asked == 3


def test_one_lost_message_is_a_hiccup(desk) -> None:
    desk.message(ist(23, 9))
    desk.lost(ist(23, 10))
    assert desk.look(ist(23, 10, 4)) == []
    desk.message(ist(23, 11))
    desk.lost(ist(23, 12))
    assert desk.look(ist(23, 12, 4)) == []
    assert desk.row("replies").state == "ok"


@pytest.mark.parametrize("code", ["amount_unclear", "premium_required", "prompt_expired"])
def test_a_question_back_is_a_reply(desk, code: str) -> None:
    for minute in range(5):
        desk.message(ist(23, 10, minute), "failed", code)
    assert desk.look(ist(23, 10, 14)) == []


def test_messages_stuck_or_cut_off_count_as_lost(desk) -> None:
    desk.message(ist(23, 9))
    desk.message(ist(23, 10, 0), "interrupted", "interrupted")
    desk.message(ist(23, 10, 1), "processing")
    assert desk.look(ist(23, 10, 4)) == []  # it may still be answered
    assert desk.look(ist(23, 10, 14)) == [ANSWERS]
    assert "The WhatsApp token isn't the cause" in desk.emails[-1].text


def test_evening_messages_that_fail_count_too(desk) -> None:
    desk.message(ist(23, 9))
    desk.evening(ist(22, 20), "failed")
    desk.evening(ist(23, 20), "failed")
    desk.lost(ist(23, 20, 1))
    assert desk.look(ist(23, 20, 4)) == [ANSWERS]
    desk.evening(ist(24, 20), "sent")
    assert desk.look(ist(24, 20, 4)) == [AGAIN]


def test_the_token_running_out_is_told_at_two_weeks_three_days_and_the_end(desk) -> None:
    ends = datetime(2027, 2, 21, 5, tzinfo=UTC)

    def look(before: timedelta) -> list[str]:
        now = ends - before
        left = "ok" if before > watch.SOON else "soon" if before > watch.URGENT else "urgent"
        desk.token = Finding(left if before > timedelta() else "failing", expires_at=ends)
        return desk.look(now)

    assert look(timedelta(days=20)) == []
    assert look(timedelta(days=13)) == ["FinBoy's WhatsApp token expires in 13 days"]
    assert "10:30 am on 21 February" in desk.emails[-1].text
    assert look(timedelta(days=11)) == []
    assert look(timedelta(days=2)) == ["FinBoy's WhatsApp token expires in 2 days"]
    assert look(timedelta(hours=9)) == []
    assert look(timedelta(hours=-1)) == [TOKEN]
    assert look(timedelta(hours=-2)) == []
    assert look(timedelta(hours=-26)) == [TOKEN]


def meta(facts: dict | None, status: int = 200, asked: list | None = None):
    def reply(request: httpx.Request) -> httpx.Response:
        if asked is not None:
            asked.append(request)
        return httpx.Response(status, json={"data": facts} if facts is not None else {"error": {}})

    return httpx.MockTransport(reply)


@pytest.mark.parametrize(
    ("left", "valid", "state"),
    [
        (timedelta(days=60), True, "ok"),
        (timedelta(days=13), True, "soon"),
        (timedelta(days=2), True, "urgent"),
        (timedelta(hours=-1), False, "failing"),
        (timedelta(days=30), False, "failing"),  # withdrawn early
        (None, True, "ok"),  # it never expires
    ],
)
def test_what_meta_says_about_the_token(settings, left, valid: bool, state: str) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    ends = int((now + left).timestamp()) if left is not None else 0
    asked: list[httpx.Request] = []
    found = watch.token(
        settings, now, transport=meta({"is_valid": valid, "expires_at": ends}, asked=asked)
    )
    assert found.state == state
    assert found.expires_at == (now + left if left is not None else None)
    # The settings mask their secrets; Meta must still get the real ones.
    asking = dict(asked[0].url.params)
    assert asking["input_token"] == settings.whatsapp_access_token.get_secret_value()
    assert "**" not in "".join(asking.values())


@pytest.mark.parametrize("transport", [meta(None, 400), meta({"nothing": True}), meta({}, 500)])
def test_when_meta_cannot_say_nothing_changes(desk, transport) -> None:
    now = datetime.now(UTC)
    assert watch.token(desk.settings_, now, transport=transport) is None
    desk.token = Finding("soon", expires_at=now + timedelta(days=9))
    desk.look(now)
    desk.token = None
    desk.look(now + timedelta(hours=7))
    assert desk.row("token").state == "soon"


def test_a_missing_evening_run_is_told_after_the_last_one_was_due(desk) -> None:
    on = {"evening_checkin_enabled": True}
    late = "FinBoy's 8 pm job didn't run"
    assert desk.look(ist(20, 12), **on) == []  # installed at noon, before any run
    assert desk.look(ist(20, 21, 4), **on) == []
    assert desk.look(ist(20, 21, 24), **on) == [late]
    assert "It was due at 8:00 pm on 20 December" in desk.emails[-1].text
    watch.beat(desk.session, "evening", ist(21, 20, 0, 30))
    assert desk.look(ist(21, 20, 4), **on) == ["FinBoy's 8 pm job is running again"]
    assert desk.look(ist(22, 19, 54), **on) == []
    watch.beat(desk.session, "evening", ist(22, 19, 0))  # only the 7 pm run
    assert desk.look(ist(22, 21, 24), **on) == [late]
    # Switched off, it is no longer watched; on again, it counts from then.
    assert desk.look(ist(23, 21, 34)) == [] and desk.row("evening") is None
    assert desk.look(ist(24, 12), **on) == [] and desk.row("evening").state == "ok"


def test_the_home_funds_hourly_job_is_missed_after_three_hours(desk) -> None:
    on = {"home_fund_enabled": True}
    assert desk.look(ist(21, 9)) == [] and desk.row("fund") is None, "not watched while it is off"
    assert desk.look(ist(21, 9), **on) == [] and desk.row("fund").state == "ok"
    watch.beat(desk.session, "fund", ist(21, 10, 10))
    assert desk.look(ist(21, 13), **on) == []
    assert desk.look(ist(21, 13, 20), **on) == ["FinBoy's Home Fund job isn't running"]
    watch.beat(desk.session, "fund", ist(21, 14, 10))
    assert desk.look(ist(21, 14, 20), **on) == ["FinBoy's Home Fund job is running again"]


def test_the_evening_job_marks_its_run_and_the_others_do_not(
    monkeypatch, pilot_factory, settings
) -> None:
    on = settings.model_copy(update={"evening_checkin_enabled": True})
    monkeypatch.setattr(cli, "Settings", lambda: on)
    monkeypatch.setattr(cli, "build_engine", lambda _settings: MagicMock())
    monkeypatch.setattr(cli, "sessionmaker", lambda *_args, **_kwargs: pilot_factory)
    monkeypatch.setattr(cli, "MetaClient", lambda _config: MagicMock())
    nothing = {"sent": 0, "failed": 0, "unknown": 0, "skipped": 0}
    monkeypatch.setattr(cli.reminders, "send_reminders", lambda *_args: nothing)
    monkeypatch.setattr(cli.evening, "send_evenings", lambda *_args: nothing)
    assert cli.main(["remind"]) == 0
    with pilot_factory() as session:
        assert session.get(WatchCheck, "evening") is None
    assert cli.main(["evening"]) == 0
    with pilot_factory() as session:
        assert session.get(WatchCheck, "evening").last_ok_at is not None


def test_a_backup_that_stays_on_the_server_is_told(desk) -> None:
    assert desk.look(ist(20, 9)) == [] and desk.row("backup") is None  # not set up
    watch.beat(desk.session, "backup", ist(20, 7, 45))
    assert desk.look(ist(21, 9, 34)) == []
    assert desk.look(ist(21, 9, 54)) == ["FinBoy's backup didn't leave the server"]
    assert "7:45 am on 20 December" in desk.emails[-1].text
    watch.beat(desk.session, "backup", ist(21, 10))
    assert desk.look(ist(21, 10, 4)) == ["FinBoy's backup is leaving the server again"]


def test_an_email_that_fails_goes_out_on_the_next_run(desk) -> None:
    desk.lost(ist(23, 10, 0))
    desk.lost(ist(23, 10, 1))
    desk.token, desk.broken = REFUSED, True
    assert desk.look(ist(23, 10, 4)) == []
    desk.broken = False
    assert desk.look(ist(23, 10, 14)) == [ANSWERS]


def test_without_an_address_the_state_is_kept_and_told_once_there_is_one(desk) -> None:
    desk.lost(ist(23, 10, 0))
    desk.lost(ist(23, 10, 1))
    assert desk.look(ist(23, 10, 4), warning_email=None) == []
    assert desk.row("replies").state == "failing" and desk.row("replies").failures == 2
    assert desk.look(ist(23, 10, 14)) == [ANSWERS]


def test_nothing_is_watched_while_whatsapp_is_off(desk) -> None:
    desk.lost(ist(23, 10, 0))
    desk.lost(ist(23, 10, 1))
    assert desk.look(ist(23, 10, 4), whatsapp_enabled=False) == []
    assert desk.session.scalars(select(WatchCheck)).all() == []


def test_a_lost_database_is_told_once_a_day(settings, tmp_path) -> None:
    on = settings.model_copy(update={"warning_email": OWNER, "resend_api_key": SecretStr("x")})
    marker, sent = tmp_path / "watch-database-down", []
    now = datetime.now(UTC)
    for hours in (0, 1, 23, 25):
        watch.database_down(
            on, marker, now + timedelta(hours=hours), lambda *args: sent.append(args[2].subject)
        )
    assert sent == ["FinBoy's database can't be reached"] * 2
    watch.database_down(settings, tmp_path / "other", now, lambda *_: pytest.fail("no address"))


def test_logs_and_emails_hold_no_token_number_or_address(desk, caplog) -> None:
    desk.lost(ist(23, 10, 0))
    desk.lost(ist(23, 10, 1))
    desk.token = REFUSED
    with caplog.at_level(logging.INFO):
        desk.look(ist(23, 10, 4))
        watch.token(desk.settings_, datetime.now(UTC), transport=meta(None, 400))
    lines = [JsonFormatter().format(record) for record in caplog.records]
    everything = "\n".join(lines) + "".join(m.text + m.html for m in desk.emails)
    hidden = [
        desk.settings_.whatsapp_access_token.get_secret_value(),
        desk.settings_.whatsapp_app_secret.get_secret_value(),
        OWNER,
    ]
    assert not any(value in everything for value in hidden)
    told = [json.loads(line) for line in lines if "watch.emailed" in line]
    assert [(line["stage"], line["outcome"]) for line in told] == [("replies", "failing")]


def saw(desk, job: str, *outcomes: str, at: datetime) -> None:
    for outcome in outcomes:
        watch.saw(desk.session, job, outcome, at)


def test_a_provider_that_stops_is_told_once_and_again_when_it_is_back(desk) -> None:
    saw(desk, "voice", "first", at=ist(24, 9))
    saw(desk, "voice", "backup", at=ist(24, 16, 2))
    assert desk.look(ist(24, 16, 4)) == []  # one failure may be a hiccup
    saw(desk, "voice", "resting", "backup", at=ist(24, 16, 5))
    assert desk.look(ist(24, 16, 14)) == ["Voice notes have moved to the backup"]
    said = desk.emails[-1].text
    assert (
        "OpenAI has taken over. It last worked at 9:00 am on 24 December. Nothing is lost." in said
    )
    saw(desk, "voice", *["resting"] * 5, "backup", at=ist(25, 18))
    assert desk.look(ist(25, 20)) == []
    saw(desk, "voice", "first", at=ist(25, 21))
    assert desk.look(ist(25, 21, 4)) == ["Voice notes are back with the usual provider"]
    assert desk.look(ist(25, 21, 14)) == []
    assert desk.row("entries") is None  # nothing was read, so nothing is claimed


def test_when_nobody_can_read_entries_it_is_told_every_day(desk) -> None:
    saw(desk, "entries", "none", at=ist(24, 16, 2))
    assert desk.look(ist(24, 16, 4)) == []
    saw(desk, "entries", "none", at=ist(24, 16, 5))
    assert desk.look(ist(24, 16, 14)) == ["FinBoy can't read entries"]
    assert (
        "Neither the usual provider nor OpenAI has answered since 4:05 pm" in desk.emails[-1].text
    )
    assert desk.look(ist(25, 16)) == []
    assert desk.look(ist(25, 16, 15)) == ["FinBoy can't read entries"]
    # OpenAI is back first: that is news, but no longer a failure.
    saw(desk, "entries", "resting", at=ist(25, 17))
    assert desk.look(ist(25, 17, 4)) == ["Entries have moved to the backup"]
    saw(desk, "entries", "first", at=ist(25, 18))
    assert desk.look(ist(25, 18, 4)) == ["Entries are back with the usual provider"]


def test_ordinary_answers_are_written_once_in_ten_minutes_and_the_last_one_is_exact(desk) -> None:
    opened = MagicMock()
    opened.return_value.__enter__.return_value = desk.session

    def note(at: datetime, **found: str) -> None:
        watch.note(opened, found, at)

    for minute in (0, 3, 9):
        note(ist(24, 9, minute), voice="first")
    assert opened.call_count == 1
    note(ist(24, 9, 10), voice="first")
    note(ist(24, 9, 17), voice="first")
    assert opened.call_count == 2  # the row says 9:10, but it last worked at 9:17
    note(ist(24, 9, 18), voice="backup")
    note(ist(24, 9, 20), voice="backup")
    assert desk.look(ist(24, 9, 24)) == ["Voice notes have moved to the backup"]
    assert "It last worked at 9:17 am on 24 December." in desk.emails[-1].text
    note(ist(24, 9, 30), voice="first")
    before = opened.call_count
    note(ist(24, 9, 31))
    assert opened.call_count == before
    opened.side_effect = RuntimeError("the database is away")
    note(ist(24, 9, 40), voice="backup")  # the message is answered already
    assert desk.row("voice").state == "ok"


def test_places_running_out_are_told_at_fifty_and_at_none(desk, monkeypatch) -> None:
    taken = {"places": 949}
    monkeypatch.setattr(watch.households, "agreed_count", lambda _session: taken["places"])
    on = {"signup_enabled": True, "signup_limit": 1000}
    assert desk.look(ist(24, 9), **on) == []
    taken["places"] = 950
    assert desk.look(ist(24, 10), **on) == ["FinBoy has 50 places left"]
    taken["places"] = 990
    assert desk.look(ist(24, 11), **on) == []
    taken["places"] = 1003
    assert desk.look(ist(24, 12), **on) == ["FinBoy is full"]
    assert "raise SIGNUP_LIMIT" in desk.emails[-1].text
    assert desk.look(ist(26, 12), **on) == []  # not a failure, so not every day
    assert desk.look(ist(26, 13), **{**on, "signup_limit": 2000}) == ["FinBoy has room again"]
    assert "There are 997 places left." in desk.emails[-1].text
    assert desk.look(ist(26, 14)) == [] and desk.row("places") is None  # sign-up switched off
