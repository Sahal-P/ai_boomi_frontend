"""A second provider for the two jobs the diary can't do without: hearing a voice note and reading
an entry (SCRUM-90, docs/trial-setup-round/contract.md).

The first provider gets one short try. If it fails or hangs, OpenAI does the job, and for the next
minute every message goes straight there, so nobody waits for the same outage twice. What happened
is noted for the message being handled, and the watch job tells the owner (`watch.note`).
"""

import logging
from collections.abc import Callable, Iterator, MutableMapping
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from typing import Literal

from finboy.core.config import Settings
from finboy.core.errors import ProviderUnavailable

logger = logging.getLogger(__name__)

Job = Literal["voice", "entries"]
# first: the first provider did it. backup: it failed just now, and the backup did it. resting: the
# backup did it while the first one rests. none: nobody could.
Outcome = Literal["first", "backup", "resting", "none"]
Seen = MutableMapping[Job, Outcome]

FIRST_TRY = 8.0  # seconds; in December 2026 the slowest of 13 readings took 3.1
REST = 60.0

_resting: dict[Job, float] = {}
_current: ContextVar[Seen | None] = ContextVar("standby_seen", default=None)


@contextmanager
def collect() -> Iterator[Seen]:
    seen: Seen = {}
    token = _current.set(seen)
    try:
        yield seen
    finally:
        _current.reset(token)


def seen() -> Seen | None:
    """This message's notes, to hand to work done on another thread."""
    return _current.get()


def short(settings: Settings) -> Settings:
    """The first provider's limits while a backup is ready: one try, and not for long."""
    return settings.model_copy(
        update={
            "assistant_timeout_seconds": min(settings.assistant_timeout_seconds, FIRST_TRY),
            "speech_timeout_seconds": min(settings.speech_timeout_seconds, FIRST_TRY),
            "provider_max_retries": 0,
        }
    )


def run[T](
    job: Job, first: Callable[[], T], backup: Callable[[], T] | None, notes: Seen | None = None
) -> T:
    """`first`, or `backup` when that raises ProviderUnavailable. Without a backup, `first` alone.
    Raises ProviderUnavailable when nobody could do it."""
    notes = notes if notes is not None else _current.get()

    def noted(outcome: Outcome) -> None:
        if notes is not None:
            notes[job] = outcome

    rested = monotonic() >= _resting.get(job, 0.0)
    if backup is None or rested:
        try:
            result = first()
        except ProviderUnavailable:
            if backup is None:
                noted("none")
                raise
            _resting[job] = monotonic() + REST
            logger.warning("standby.first_failed", extra={"stage": job})
        else:
            noted("first")
            return result
    try:
        result = backup()
    except ProviderUnavailable:
        noted("none")
        raise
    noted("backup" if rested else "resting")
    return result
