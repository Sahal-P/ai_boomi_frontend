"""The backup provider (docs/trial-setup-round/contract.md): when it takes over, for how long, and
what is noted for the watch job."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from finboy.core.config import Settings
from finboy.core.errors import ProviderUnavailable
from finboy.services import standby


class Provider:
    def __init__(self, name: str) -> None:
        self.name, self.down, self.asked = name, False, 0

    def __call__(self) -> str:
        self.asked += 1
        if self.down:
            raise ProviderUnavailable("speech_unavailable")
        return self.name


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> dict[str, float]:
    now = {"at": 1000.0}
    monkeypatch.setattr(standby, "monotonic", lambda: now["at"])
    return now


def test_the_backup_takes_over_and_nobody_waits_twice_for_the_same_outage(clock) -> None:
    first, backup = Provider("first"), Provider("backup")

    def voice() -> tuple[str, str]:
        with standby.collect() as seen:
            return standby.run("voice", first, backup), seen["voice"]

    assert voice() == ("first", "first") and backup.asked == 0
    first.down = True
    assert voice() == ("backup", "backup")
    # For a minute the first provider isn't asked at all.
    clock["at"] += 59
    assert voice() == ("backup", "resting") and first.asked == 2
    clock["at"] += 2
    assert voice() == ("backup", "backup") and first.asked == 3
    first.down = False
    clock["at"] += 61
    assert voice() == ("first", "first")


def test_one_job_resting_does_not_rest_the_other(clock) -> None:
    broken, fine, backup = Provider("broken"), Provider("fine"), Provider("backup")
    broken.down = True
    assert standby.run("voice", broken, backup) == "backup"
    assert standby.run("entries", fine, backup) == "fine"


def test_when_nobody_can_the_error_reaches_the_caller(clock) -> None:
    first, backup = Provider("first"), Provider("backup")
    first.down = backup.down = True
    with standby.collect() as seen, pytest.raises(ProviderUnavailable):
        standby.run("entries", first, backup)
    assert seen == {"entries": "none"} and backup.asked == 1
    # While the first rests, a backup that fails is still nobody.
    with standby.collect() as seen, pytest.raises(ProviderUnavailable):
        standby.run("entries", first, backup)
    assert seen == {"entries": "none"} and first.asked == 1


def test_without_a_backup_the_first_is_always_asked(clock) -> None:
    only = Provider("only")
    only.down = True
    for _ in range(2):
        with standby.collect() as seen, pytest.raises(ProviderUnavailable):
            standby.run("voice", only, None)
        assert seen == {"voice": "none"}
    assert only.asked == 2


def test_only_an_outage_switches_providers(clock) -> None:
    def broken() -> str:
        raise KeyError("a bug, not an outage")

    with pytest.raises(KeyError):
        standby.run("voice", broken, Provider("backup"))


def test_the_first_try_is_short_and_only_when_it_has_a_backup(settings: Settings) -> None:
    limits = standby.short(settings)
    assert (limits.speech_timeout_seconds, limits.assistant_timeout_seconds) == (8.0, 8.0)
    assert limits.provider_max_retries == 0
    assert settings.speech_timeout_seconds == 30 and settings.provider_max_retries == 1
    quick = settings.model_copy(update={"speech_timeout_seconds": 5.0})
    assert standby.short(quick).speech_timeout_seconds == 5.0


def test_notes_are_handed_to_another_thread() -> None:
    with standby.collect() as seen, ThreadPoolExecutor(1) as pool:
        notes = standby.seen()
        assert pool.submit(standby.seen).result() is None  # a thread doesn't see them by itself
        pool.submit(standby.run, "entries", Provider("first"), None, notes).result()
        assert seen == {"entries": "first"}
    assert standby.seen() is None
