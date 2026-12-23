from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.core.errors import ProviderUnavailable
from finboy.db.models.whatsapp import WhatsAppBinding, WhatsAppReceipt
from finboy.services.assistant.models import AssistantAnswer
from finboy.services.speech.media import InvalidAudio
from finboy.services.speech.models import SynthesizedAudio, Transcript
from finboy.services.whatsapp import processor
from finboy.services.whatsapp.capture import Capture
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.events import InboundQuestion
from finboy.services.whatsapp.meta import DownloadedMedia, InvalidMedia
from sqlalchemy.orm import Session


def household(*, pilot: bool = False, joined_via: str | None = None, agreed: bool = True):
    """The users row the processor reads for a binding's household."""
    return SimpleNamespace(
        pilot=pilot,
        joined_via=joined_via,
        consented_at=datetime.now(UTC) if agreed else None,
        deleted_at=None,
        suspended_at=None,
    )


def harness(monkeypatch: pytest.MonkeyPatch, *, preferred: str | None = None):
    receipt = WhatsAppReceipt(id=uuid4(), binding_id=uuid4(), state="processing")
    binding = WhatsAppBinding(
        id=receipt.binding_id, user_id=LOCAL_USER_ID, enabled=True, language=preferred
    )
    session = MagicMock(spec=Session)
    session.get.return_value = binding
    session.execute.return_value.one_or_none.return_value = household()
    factory = MagicMock()
    factory.return_value.__enter__.return_value = session
    monkeypatch.setattr(processor.receipts, "claim", lambda *_: receipt)
    finish = MagicMock()
    monkeypatch.setattr(processor.receipts, "finish", finish)
    meta = MagicMock()
    monkeypatch.setattr(processor, "MetaClient", lambda _: meta)
    meta.download_audio.return_value = DownloadedMedia(b"synthetic", "audio/ogg")
    meta.upload_audio.return_value = "12345"
    send = MagicMock(return_value=True)
    monkeypatch.setattr(processor, "send_reply", send)
    ask = MagicMock(
        return_value=AssistantAnswer(
            intent="spend",
            policy="answer",
            display_text="synthetic text reply",
            speech_text="synthetic speech",
            speech_language=preferred or "en",
            facts=[],
            simulation=None,
            evidence_transactions=[],
            warnings=[],
        )
    )
    monkeypatch.setattr(processor.assistant, "answer_question", ask)
    transcribe = MagicMock(
        return_value=Transcript(
            transcript="synthetic question", detected_language=preferred or "en"
        )
    )
    monkeypatch.setattr(processor.speech, "transcribe_audio", transcribe)
    speak = MagicMock(return_value=SynthesizedAudio(b"synthetic mp3"))
    monkeypatch.setattr(processor.speech, "synthesize_speech", speak)
    return factory, receipt, binding, meta, send, ask, transcribe, speak, finish


@pytest.mark.parametrize("preferred", [None, "en", "hi", "ml"])
@pytest.mark.parametrize("kind", ["text", "audio"])
def test_shared_assistant_and_speech_routing(
    monkeypatch: pytest.MonkeyPatch,
    config: ChannelConfig,
    wa_settings: Settings,
    preferred: str | None,
    kind: str,
) -> None:
    factory, receipt, _, meta, send, ask, transcribe, speak, finish = harness(
        monkeypatch, preferred=preferred
    )
    question = InboundQuestion(
        "wamid.synthetic",
        "919000000001",
        datetime.now(UTC),
        kind,
        text="synthetic question",
        media_id="1234",
        mime_type="audio/ogg",
    )
    processor.process_question(factory, wa_settings, config, receipt.id, question)
    assert ask.call_count == 1
    assert ask.call_args.kwargs["display_style"] == (preferred or "auto")
    assert ask.call_args.kwargs["user_id"] == LOCAL_USER_ID
    assert send.call_args_list[0].kwargs["text"] == "synthetic text reply"
    assert transcribe.call_count == speak.call_count == (1 if kind == "audio" else 0)
    assert send.call_count == (2 if kind == "audio" else 1)
    if kind == "audio":
        assert send.call_args_list[1].kwargs["media_id"] == "12345"
        assert transcribe.call_args.kwargs["language_hint"] == preferred
    assert finish.call_args.kwargs["error"] is None
    meta.close.assert_called_once()


@pytest.mark.parametrize("fault", ["stt", "tts", "media", "assistant", "invalid_audio"])
def test_provider_failure_keeps_correct_text_when_available(
    monkeypatch: pytest.MonkeyPatch, config: ChannelConfig, wa_settings: Settings, fault: str
) -> None:
    factory, receipt, _, meta, send, ask, transcribe, speak, finish = harness(monkeypatch)
    if fault == "invalid_audio":
        transcribe.side_effect = InvalidAudio()
    if fault == "stt":
        transcribe.side_effect = ProviderUnavailable("speech_unavailable")
    if fault == "tts":
        speak.side_effect = ProviderUnavailable("speech_unavailable")
    if fault == "media":
        meta.download_audio.side_effect = InvalidMedia
    if fault == "assistant":
        ask.side_effect = ProviderUnavailable("assistant_unavailable")
    question = InboundQuestion(
        "wamid.synthetic",
        "919000000001",
        datetime.now(UTC),
        "audio",
        media_id="1234",
        mime_type="audio/ogg",
    )
    processor.process_question(factory, wa_settings, config, receipt.id, question)
    assert send.call_count == 1
    response = send.call_args.kwargs["text"]
    assert "synthetic text reply" in response if fault == "tts" else "could not process" in response
    if fault != "tts":
        assert finish.call_args.kwargs["error"] is not None


@pytest.mark.parametrize(
    "command",
    ["stop", "start", "en", "english", "hindi", "हिंदी", "हिन्दी", "ml", "malayalam", "മലയാളം"],
)
def test_commands_never_call_assistant(
    monkeypatch: pytest.MonkeyPatch, config: ChannelConfig, wa_settings: Settings, command: str
) -> None:
    factory, receipt, binding, _, send, ask, transcribe, speak, _ = harness(monkeypatch)
    binding.enabled = command != "stop"
    processor.process_question(
        factory,
        wa_settings,
        config,
        receipt.id,
        InboundQuestion("wamid.command", "919000000001", datetime.now(UTC), "text", text=command),
    )
    assert send.call_count == 1
    assert not ask.called and not transcribe.called and not speak.called


def test_unexpected_failure_log_redaction(
    monkeypatch: pytest.MonkeyPatch,
    config: ChannelConfig,
    wa_settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    factory, receipt, _, _, send, ask, _, _, _ = harness(monkeypatch)
    ask.side_effect = RuntimeError("sensitive financial answer private-token")
    processor.process_question(
        factory,
        wa_settings,
        config,
        receipt.id,
        InboundQuestion(
            "wamid.synthetic", "919000000001", datetime.now(UTC), "text", text="private question"
        ),
    )
    assert "whatsapp.processing_failed" in caplog.text
    assert "sensitive" not in caplog.text and "private" not in caplog.text
    assert not send.called


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1:3014/review", "http://localhost:3000/review", "http://[::1]:3000/review"],
)
def test_phone_answers_direct_review_to_demo_computer(url: str) -> None:
    response = processor.phone_text("Please review at " + url + ".")
    assert "http" not in response and "demo computer" in response


@pytest.mark.parametrize(
    "outcome,error",
    [
        ("saved", None),
        ("already_recorded", None),
        ("no_payment", None),
        ("busy", "capture_busy"),
        ("invalid_image", "invalid_image"),
        ("unavailable", "capture_unavailable"),
    ],
)
def test_images_go_to_capture_never_the_assistant(
    monkeypatch: pytest.MonkeyPatch,
    config: ChannelConfig,
    wa_settings: Settings,
    outcome: str,
    error: str | None,
) -> None:
    factory, receipt, _, meta, send, ask, transcribe, speak, finish = harness(monkeypatch)
    captured = MagicMock(return_value=Capture(outcome, 50000, "Ravi Kumar"))
    monkeypatch.setattr(processor.capture, "capture_screenshot", captured)
    question = InboundQuestion(
        "wamid.image",
        "919000000001",
        datetime.now(UTC),
        "image",
        media_id="5678",
        mime_type="image/jpeg",
    )
    processor.process_question(factory, wa_settings, config, receipt.id, question)
    assert captured.call_args.args[2] is meta and captured.call_args.args[3] is question
    assert not ask.called and not transcribe.called and not speak.called
    assert send.call_count == 1 and "media_id" not in send.call_args.kwargs
    if outcome == "saved":
        assert send.call_args.kwargs["text"].startswith("Saved for review: ₹500 · Ravi Kumar.")
    assert finish.call_args.kwargs["error"] == error
    meta.close.assert_called_once()


@pytest.mark.parametrize(
    "preferred,script", [("hi", ("\u0900", "\u097f")), ("ml", ("\u0d00", "\u0d7f"))]
)
def test_image_replies_follow_the_language_preference(
    monkeypatch: pytest.MonkeyPatch,
    config: ChannelConfig,
    wa_settings: Settings,
    preferred: str,
    script: tuple[str, str],
) -> None:
    factory, receipt, _, _, send, _, _, _, finish = harness(monkeypatch, preferred=preferred)
    monkeypatch.setattr(
        processor.capture, "capture_screenshot", lambda *_: Capture("saved", 50000, "Ravi")
    )
    send.return_value = False
    processor.process_question(
        factory,
        wa_settings,
        config,
        receipt.id,
        InboundQuestion(
            "wamid.image",
            "919000000001",
            datetime.now(UTC),
            "image",
            media_id="5678",
            mime_type="image/png",
        ),
    )
    low, high = script
    assert any(low <= character <= high for character in send.call_args.kwargs["text"])
    # A saved capture whose reply could not be sent is a transport failure, not a capture one.
    assert finish.call_args.kwargs["error"] == "provider_unavailable"


@pytest.mark.parametrize("stopped", ["deleted_at", "suspended_at"])
def test_deleted_or_suspended_households_are_recorded_but_never_answered(
    monkeypatch: pytest.MonkeyPatch, config: ChannelConfig, wa_settings: Settings, stopped: str
) -> None:
    factory, receipt, _, meta, send, ask, transcribe, _speak, finish = harness(monkeypatch)
    session = factory.return_value.__enter__.return_value
    row = household(joined_via="whatsapp")
    setattr(row, stopped, datetime.now(UTC))
    session.execute.return_value.one_or_none.return_value = row
    question = InboundQuestion(
        "wamid.synthetic", "919000000001", datetime.now(UTC), "text", text="synthetic question"
    )
    processor.process_question(
        factory, wa_settings, config, receipt.id, question, typing_loop=MagicMock()
    )
    assert finish.call_args.kwargs["error"] == "disabled"
    send.assert_not_called()
    ask.assert_not_called()
    transcribe.assert_not_called()
    meta.start_typing.assert_not_called()


def test_pdf_signals_typing_before_import(
    monkeypatch: pytest.MonkeyPatch, config: ChannelConfig, wa_settings: Settings
) -> None:
    factory, receipt, _, meta, send, _, _, _, _ = harness(monkeypatch)
    question = InboundQuestion(
        "wamid.pdf",
        "919000000001",
        datetime.now(UTC),
        "document",
        media_id="5678",
        mime_type="application/pdf",
    )
    loop = MagicMock()

    def import_document(*_args):
        meta.start_typing.assert_called_once_with(loop, question.message_id)
        return processor.documents.DocumentImport("not_statement")

    monkeypatch.setattr(processor.documents, "import_document", import_document)
    processor.process_question(factory, wa_settings, config, receipt.id, question, typing_loop=loop)
    send.assert_called_once()


def synthetic(number: int) -> InboundQuestion:
    return InboundQuestion(
        f"wamid.synthetic{number}",
        "919000000001",
        datetime.now(UTC),
        "text",
        text="synthetic question",
    )


def test_a_households_messages_are_answered_one_at_a_time(
    monkeypatch: pytest.MonkeyPatch, config: ChannelConfig, wa_settings: Settings
) -> None:
    """docs/first-day-round/contract.md: on 13 December 2026 a second message sent while the
    first was being read ran at the same time, failed and went unanswered."""
    import threading
    import time

    from finboy.services.whatsapp import turns

    factory, receipt, _, _, _send, ask, *_ = harness(monkeypatch)
    later = WhatsAppReceipt(id=uuid4(), binding_id=receipt.binding_id, state="processing")
    claimed = {receipt.id: receipt, later.id: later}
    monkeypatch.setattr(
        processor.receipts, "claim", lambda _session, receipt_id: claimed[receipt_id]
    )
    answer, running, most = ask.return_value, [0], [0]
    first_in, release, guard = threading.Event(), threading.Event(), threading.Lock()

    def slow_answer(*_args, **_kwargs):
        with guard:
            running[0] += 1
            most[0] = max(most[0], running[0])
        first_in.set()
        release.wait(5)
        with guard:
            running[0] -= 1
        return answer

    ask.side_effect = slow_answer
    first = threading.Thread(
        target=processor.process_question,
        args=(factory, wa_settings, config, receipt.id, synthetic(1)),
    )
    first.start()
    assert first_in.wait(5)
    second = threading.Thread(
        target=processor.process_question,
        args=(factory, wa_settings, config, later.id, synthetic(2)),
    )
    second.start()
    deadline = time.monotonic() + 5
    while turns.waiting(receipt.binding_id) < 2 and time.monotonic() < deadline:
        time.sleep(0.005)
    assert turns.waiting(receipt.binding_id) == 2 and ask.call_count == 1
    release.set()
    first.join(5)
    second.join(5)
    assert ask.call_count == 2 and most[0] == 1
    assert turns.waiting(receipt.binding_id) == 0


def test_a_message_that_fails_before_any_reply_hears_please_send_it_again(
    monkeypatch: pytest.MonkeyPatch,
    config: ChannelConfig,
    wa_settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from finboy.services.whatsapp import english

    factory, receipt, binding, _, send, ask, _, _, finish = harness(monkeypatch)
    session = factory.return_value.__enter__.return_value
    session.get.side_effect = lambda model, _key, **_kw: (
        receipt if model is WhatsAppReceipt else binding
    )
    session.scalar.return_value = None  # nothing went out for this message
    ask.side_effect = RuntimeError("sensitive financial answer private-token")
    processor.process_question(factory, wa_settings, config, receipt.id, synthetic(1))
    assert send.call_count == 1 and send.call_args.kwargs == {"text": english.UNAVAILABLE}
    assert finish.call_args.kwargs == {"error": "processing_failed"}
    assert any(
        getattr(record, "error_type", None) == "RuntimeError" for record in caplog.records
    ), "the failure is logged with its type, never its message"
    assert "sensitive" not in caplog.text and "private" not in caplog.text


def test_a_message_that_fails_after_its_reply_hears_nothing_more(
    monkeypatch: pytest.MonkeyPatch, config: ChannelConfig, wa_settings: Settings
) -> None:
    factory, receipt, binding, _, send, ask, *_ = harness(monkeypatch)
    session = factory.return_value.__enter__.return_value
    session.get.side_effect = lambda model, _key, **_kw: (
        receipt if model is WhatsAppReceipt else binding
    )
    session.scalar.return_value = uuid4()  # a reply already went out for this message
    ask.side_effect = RuntimeError("synthetic failure")
    processor.process_question(factory, wa_settings, config, receipt.id, synthetic(1))
    assert not send.called
