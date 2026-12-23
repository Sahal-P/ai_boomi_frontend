"""A name a household typed at its cap of ten categories, held while it picks one to remove.

docs/personal-categories/contract.md. Like missing_amount, it lives only in this API process (one
worker): never written to the database or a log, forgotten after an hour or on a restart. If it is
gone when the household taps, FinBoy asks for the name again.
"""

from threading import Lock
from time import monotonic
from uuid import UUID

LIFETIME_SECONDS = 3600  # as long as the drop_personal card
_held: dict[UUID, tuple[float, str]] = {}
_lock = Lock()


def hold(prompt_id: UUID, name: str) -> None:
    now = monotonic()
    with _lock:
        for key in [key for key, (expires, _) in _held.items() if expires <= now]:
            del _held[key]
        _held[prompt_id] = (now + LIFETIME_SECONDS, name)


def take(prompt_id: UUID) -> str | None:
    """The held name, once: taking it forgets it."""
    with _lock:
        expires, name = _held.pop(prompt_id, (0.0, None))
    return name if monotonic() < expires else None
