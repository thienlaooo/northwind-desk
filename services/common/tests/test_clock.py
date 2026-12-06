from datetime import UTC, datetime, timedelta

import pytest

from northwind_common.clock import Clock

START = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)


class FakeMonotonic:
    def __init__(self) -> None:
        self.value = 1000.0

    def __call__(self) -> float:
        return self.value


def test_now_is_start_time_plus_elapsed_seconds() -> None:
    monotonic = FakeMonotonic()
    clock = Clock(START, monotonic)

    assert clock.now() == START
    monotonic.value += 90.5

    assert clock.elapsed_seconds() == 90.5
    assert clock.now() == START + timedelta(seconds=90.5)


def test_rejects_naive_start_time() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        Clock(datetime(2026, 3, 2, 9, 30))
