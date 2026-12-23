"""How long each part of answering one WhatsApp message took (SCRUM-22).

`collect` opens the tally for one message and `time` adds to it from wherever that part runs, so
no client or service needs to know about it. Outside a message `time` does nothing. The tally
holds milliseconds by part, never content.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter
from typing import Literal

# wait: earlier messages of the same household; answer: Ask's model; spoken: making and sending
# the voice reply, after the written one.
Stage = Literal["wait", "download", "speech", "read", "save", "answer", "reply", "spoken"]
_current: ContextVar[dict[str, int] | None] = ContextVar("whatsapp_stages", default=None)


@contextmanager
def collect() -> Iterator[dict[str, int]]:
    spent: dict[str, int] = {}
    token = _current.set(spent)
    try:
        yield spent
    finally:
        _current.reset(token)


@contextmanager
def time(stage: Stage) -> Iterator[None]:
    spent = _current.get()
    if spent is None:
        yield
        return
    started = perf_counter()
    try:
        yield
    finally:
        spent[stage] = spent.get(stage, 0) + round((perf_counter() - started) * 1000)
