"""A diary entry that lacks only its amount, held in memory until the household's next message.

FinBoy asks "how many rupees?" and people answer with just the number ("700"), so the entry it
asked about waits for that answer. It lives only in this API process (one worker): it is never
written to the database or a log, it is forgotten after a few minutes or on a restart, and any
other message replaces it (docs/whatsapp.md, "Missing amounts").

An amount or item that never came is logged as `diary.amount_abandoned`, so a week's recovery
rate can be read against `diary.amount_recovered` (SCRUM-56). Only the reason is logged.
"""

import logging
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import UUID

from finboy.services.whatsapp.statement import Statement

logger = logging.getLogger(__name__)

# As long as the "change the amount" prompt. Of 11 questions in December 2026, 5 were answered
# within ten minutes and none between ten and thirty, so it stays ten.
LIFETIME_SECONDS = 600
_held: dict[UUID, tuple[float, Statement]] = {}
_lock = Lock()


def hold(binding_id: UUID, statement: Statement) -> None:
    now = monotonic()
    with _lock:
        gone = [_held.pop(key)[1] for key in [k for k, (ends, _) in _held.items() if ends <= now]]
        _held[binding_id] = (now + LIFETIME_SECONDS, statement)
    for expired in gone:
        abandoned(expired, "expired")


def take(binding_id: UUID) -> Statement | None:
    """The waiting entry, once: taking it forgets it."""
    with _lock:
        expires, statement = _held.pop(binding_id, (0.0, None))
    if statement is None or monotonic() < expires:
        return statement
    abandoned(statement, "expired")
    return None


def abandoned(statement: Statement, reason: Literal["replaced", "expired"]) -> None:
    """An amount or item FinBoy asked for that never came. A due waiting for its date isn't one."""
    if statement.amount_minor is None or statement.needs_item:
        logger.info("diary.amount_abandoned", extra={"stage": reason})
