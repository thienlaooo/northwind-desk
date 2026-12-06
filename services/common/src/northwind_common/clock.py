import time
from collections.abc import Callable
from datetime import datetime, timedelta


class Clock:
    def __init__(
        self, start_time: datetime, monotonic: Callable[[], float] = time.monotonic
    ) -> None:
        if start_time.tzinfo is None:
            raise ValueError("Clock start_time must be timezone-aware")
        self._start_time = start_time
        self._monotonic = monotonic
        self._origin = monotonic()

    def elapsed_seconds(self) -> float:
        return self._monotonic() - self._origin

    def now(self) -> datetime:
        return self._start_time + timedelta(seconds=self.elapsed_seconds())
