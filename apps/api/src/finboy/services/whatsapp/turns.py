"""One message at a time per household, in the order they arrived (docs/first-day-round).

Webhook deliveries run as parallel background tasks. On 13 December 2026 a household sent two
entries nine seconds apart. The second ran while the model was still reading the first. It hit
the 3-second statement limit and was lost without a reply. Now each message waits for that
household's earlier ones.

The API runs one worker process, so an in-process queue is enough. A message waits at most
`PATIENCE` seconds, far beyond the slowest reply, then goes ahead anyway rather than never.

A waiting message holds a worker thread, and the web API shares that pool. So a household queues
at most `MOST_QUEUED` messages. A burst beyond that, like dozens forwarded at once, goes ahead
as messages did before this queue.
"""

import logging
import threading
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from time import monotonic
from uuid import UUID

logger = logging.getLogger(__name__)

PATIENCE = 120.0
MOST_QUEUED = 4  # the message being answered and three waiting

_changed = threading.Condition()
_queues: dict[UUID, deque[UUID]] = {}


@contextmanager
def turn(household: UUID, ticket: UUID, patience: float = PATIENCE) -> Iterator[bool]:
    """Hold `household`'s turn for the message `ticket` once its earlier messages are done.

    Yields whether the turn came in order. False means the message goes ahead anyway: the wait
    ran out, or the household's queue was full. The ticket always leaves the queue, even when the
    message fails.
    """
    with _changed:
        queue = _queues.setdefault(household, deque())
        queued = len(queue) < MOST_QUEUED
        if queued:
            queue.append(ticket)
    if not queued:
        logger.warning("whatsapp.turn_waited", extra={"outcome": "busy"})
        yield False
        return
    in_order = True
    try:
        deadline = monotonic() + patience
        with _changed:
            while _queues[household][0] != ticket:
                left = deadline - monotonic()
                if left <= 0:
                    in_order = False
                    logger.warning("whatsapp.turn_waited", extra={"outcome": "timeout"})
                    break
                _changed.wait(left)
        yield in_order
    finally:
        with _changed:
            queue = _queues.get(household)
            if queue is not None and ticket in queue:
                queue.remove(ticket)
                if not queue:
                    del _queues[household]
            _changed.notify_all()


def waiting(household: UUID) -> int:
    """How many of the household's messages are queued or running (for tests and checks)."""
    with _changed:
        return len(_queues.get(household, ()))
