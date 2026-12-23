"""One message at a time per household, in arrival order (docs/first-day-round/contract.md)."""

import threading
import time
from contextlib import ExitStack
from uuid import uuid4

import pytest
from finboy.services.whatsapp import turns


def until(condition, seconds: float = 5.0) -> bool:
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.005)
    return True


def test_a_households_messages_run_one_at_a_time_in_arrival_order() -> None:
    household = uuid4()
    order: list[str] = []
    first_running, release = threading.Event(), threading.Event()

    def run(name: str, hold: bool = False) -> None:
        with turns.turn(household, uuid4()):
            order.append(name + " starts")
            if hold:
                first_running.set()
                release.wait(5)
            order.append(name + " ends")

    first = threading.Thread(target=run, args=("first", True))
    first.start()
    assert first_running.wait(5)
    second = threading.Thread(target=run, args=("second",))
    second.start()
    assert until(lambda: turns.waiting(household) == 2)
    third = threading.Thread(target=run, args=("third",))
    third.start()
    assert until(lambda: turns.waiting(household) == 3)
    assert order == ["first starts"]  # the later two wait
    release.set()
    for thread in (first, second, third):
        thread.join(5)
    assert order == [
        "first starts",
        "first ends",
        "second starts",
        "second ends",
        "third starts",
        "third ends",
    ]
    assert turns.waiting(household) == 0


def test_another_households_message_never_waits() -> None:
    busy, other = uuid4(), uuid4()
    answered = threading.Event()

    def run() -> None:
        with turns.turn(other, uuid4()):
            answered.set()

    with turns.turn(busy, uuid4()):
        threading.Thread(target=run).start()
        assert answered.wait(2)


def test_a_failed_message_still_frees_the_turn() -> None:
    household = uuid4()
    with pytest.raises(RuntimeError), turns.turn(household, uuid4()):
        raise RuntimeError("synthetic failure")
    assert turns.waiting(household) == 0
    with turns.turn(household, uuid4()) as in_order:
        assert in_order is True


def test_a_stuck_message_holds_the_next_one_only_so_long(caplog: pytest.LogCaptureFixture) -> None:
    household = uuid4()
    with turns.turn(household, uuid4()), turns.turn(household, uuid4(), patience=0.05) as in_order:
        assert in_order is False
    assert "whatsapp.turn_waited" in caplog.text
    assert turns.waiting(household) == 0


def test_a_burst_beyond_the_queue_goes_ahead_rather_than_hold_threads(
    caplog: pytest.LogCaptureFixture,
) -> None:
    household = uuid4()
    with ExitStack() as held:
        # The message being answered, then three waiting (patience 0: they go ahead at once).
        held.enter_context(turns.turn(household, uuid4()))
        for _ in range(turns.MOST_QUEUED - 1):
            held.enter_context(turns.turn(household, uuid4(), patience=0))
        assert turns.waiting(household) == turns.MOST_QUEUED
        with turns.turn(household, uuid4()) as in_order:
            assert in_order is False, "a full queue doesn't make a fifth message wait"
            assert turns.waiting(household) == turns.MOST_QUEUED
    assert any(getattr(record, "outcome", None) == "busy" for record in caplog.records)
    assert turns.waiting(household) == 0
