"""Which messages reach the diary of a WhatsApp signup waiting to start its trial (no database).

docs/whatsapp.md, "Start a trial from WhatsApp".
"""

from types import SimpleNamespace

import pytest
from finboy.services.whatsapp import premium


def conversation(kind: str, free: int) -> SimpleNamespace:
    return SimpleNamespace(
        settings=SimpleNamespace(whatsapp_trial_free_entries=free),
        question=SimpleNamespace(kind=kind),
    )


@pytest.mark.parametrize(
    ("kind", "free", "made", "reaches"),
    [
        ("text", 2, 0, True),
        ("text", 2, 2, True),  # the diary pauses new work itself, so card fixes still work
        ("button", 2, 2, True),
        ("audio", 2, 1, True),
        ("audio", 2, 2, False),  # heard before it is read, so it waits once the entries are used
        ("image", 2, 0, False),
        ("document", 2, 0, False),
        ("text", 0, 0, False),  # no free entries: the trial button from the first message
        ("button", 0, 0, False),
    ],
)
def test_which_messages_reach_the_diary_before_the_trial(
    monkeypatch, kind: str, free: int, made: int, reaches: bool
) -> None:
    monkeypatch.setattr(premium, "entries_made", lambda _conversation: made)
    assert premium.free_message(conversation(kind, free)) is reaches  # type: ignore[arg-type]
