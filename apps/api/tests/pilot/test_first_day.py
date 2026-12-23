"""The first day of a household from an ad (docs/first-day-round/contract.md): openers get a
how-to, and a voice note's reply language follows what was written down. Synthetic only."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

from finboy.services.speech.models import Transcript
from finboy.services.whatsapp import english, hindi, malayalam, pilot, stages
from finboy.services.whatsapp.events import InboundQuestion
from finboy.services.whatsapp.statement import Statement


def no_model(monkeypatch) -> None:
    monkeypatch.setattr(
        pilot.statement, "read_statements", MagicMock(side_effect=AssertionError("no model"))
    )
    monkeypatch.setattr(
        pilot.advisor, "advise", MagicMock(side_effect=AssertionError("no advisor"))
    )


def heard(monkeypatch, transcript: str, language: str) -> None:
    monkeypatch.setattr(
        pilot.speech,
        "transcribe_audio",
        lambda **_kwargs: Transcript(transcript=transcript, detected_language=language),
    )


def unchosen(household) -> None:
    household.binding.language = None
    household.session.commit()


def test_an_opener_from_someone_new_gets_the_how_to_with_no_model(household, monkeypatch):
    no_model(monkeypatch)
    assert household.say("ok") is None
    assert household.texts() == [hindi.HOW_TO]


def test_a_spoken_opener_gets_it_in_the_language_it_was_said(household, monkeypatch):
    unchosen(household)
    no_model(monkeypatch)
    heard(monkeypatch, "ശരി", "ml")
    assert household.say("", kind="audio") is None
    assert household.texts() == [malayalam.HOW_TO]


def test_once_a_household_has_entries_an_opener_asks_for_the_next_spend(household, monkeypatch):
    # docs/day-two-round/contract.md (SCRUM-29); more in tests/pilot/test_day_two.py.
    monkeypatch.setattr(pilot.premium, "entries_made", lambda _conversation: 1)
    read: list[str] = []
    monkeypatch.setattr(
        pilot.statement,
        "read_statements",
        lambda text, *_args: read.append(text) or [Statement("unclear")],
    )
    household.say("ok")
    assert read == [] and household.texts() == [f"👍 {hindi.NEXT_SPEND}"]


def test_a_language_asked_for_in_words_is_a_language_command():
    # receipts.admit makes it stick; tests/accounts/test_first_day_postgres.py checks that.
    question = InboundQuestion(
        "wamid.synthetic", "919000000002", datetime.now(UTC), "text", "Malayalathil praa"
    )
    assert question.command == "ml"


def test_a_malayalam_transcript_with_no_single_reported_language_gets_a_malayalam_reply(
    household, monkeypatch
):
    unchosen(household)
    heard(monkeypatch, "സിഗരറ്റ് പതിനഞ്ച്, ഒരു ചായ", "unknown")
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: [Statement("spent")])
    assert household.say("", kind="audio") == "amount_unclear"
    assert household.texts()[-1] == malayalam.AMOUNT_MISSING


def test_a_transcript_in_another_script_never_gets_a_hindi_reply(household, monkeypatch):
    unchosen(household)
    heard(monkeypatch, "ரெண்டு நாற்பது, பாலே முப்பது", "unknown")
    monkeypatch.setattr(pilot.statement, "read_statements", lambda *_args: [Statement("spent")])
    assert household.say("", kind="audio") == "amount_unclear"
    assert household.texts()[-1] == english.AMOUNT_MISSING


def test_a_voice_note_times_hearing_reading_and_replying(household, monkeypatch) -> None:
    monkeypatch.setattr(
        pilot.speech,
        "transcribe_audio",
        lambda **_: Transcript(transcript="കയ്യിൽ 500 ഉണ്ട്", detected_language="ml"),
    )
    with stages.collect() as spent:
        household.say("", kind="audio")
    assert set(spent) == {"speech", "read", "reply", "spoken"}
