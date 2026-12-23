"""The time each part of a WhatsApp reply took is logged, and only that (SCRUM-22)."""

import json
import logging
from datetime import UTC, datetime

import pytest
from finboy.core.config import Settings
from finboy.core.logging import JsonFormatter
from finboy.services.whatsapp import processor, stages
from finboy.services.whatsapp.config import ChannelConfig
from finboy.services.whatsapp.events import InboundQuestion

from .test_processor import harness


def test_each_part_adds_up_and_nothing_is_kept_outside_a_message(monkeypatch) -> None:
    clock = iter([0.0, 0.25, 1.0, 1.5, 2.0, 2.01])
    monkeypatch.setattr(stages, "perf_counter", lambda: next(clock))
    with stages.time("read"):  # no message is being answered: the clock isn't even read
        pass
    with stages.collect() as spent:
        with stages.time("reply"):
            pass
        with stages.time("reply"):
            pass
        with pytest.raises(RuntimeError), stages.time("read"):
            raise RuntimeError("a failed part still counts its time")
    assert spent == {"reply": 750, "read": 10}
    with stages.time("reply"):
        pass
    assert spent == {"reply": 750, "read": 10}


def test_one_message_never_counts_another(monkeypatch) -> None:
    with stages.collect() as first:
        with stages.time("read"):
            pass
        with stages.collect() as second, stages.time("speech"):
            pass
        with stages.time("reply"):
            pass
    assert set(first) == {"read", "reply"} and set(second) == {"speech"}


@pytest.mark.parametrize(("kind", "parts"), [("text", {"wait"}), ("audio", {"wait", "speech"})])
def test_the_processed_log_has_the_parts_and_no_content(
    monkeypatch, config: ChannelConfig, wa_settings: Settings, caplog, kind, parts
) -> None:
    factory, receipt, *_ = harness(monkeypatch)
    question = InboundQuestion(
        "wamid.synthetic",
        "919000000001",
        datetime.now(UTC),
        kind,
        text="synthetic question",
        media_id="1234",
        mime_type="audio/ogg",
    )
    with caplog.at_level(logging.INFO, logger=processor.__name__):
        processor.process_question(factory, wa_settings, config, receipt.id, question)
    (event,) = [record for record in caplog.records if record.msg == "whatsapp.processed"]
    logged = json.loads(JsonFormatter().format(event))
    assert logged.keys() == {
        "timestamp",
        "level",
        "logger",
        "event",
        "stage",
        "duration_ms",
        "stages",
    }
    assert set(logged["stages"]) == parts
    assert all(isinstance(spent, int) for spent in logged["stages"].values())
