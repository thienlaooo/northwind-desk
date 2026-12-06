import json
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, Protocol

from northwind_mail.seed import EventTrigger

TIMEOUT_SECONDS = 5


class EventSource(Protocol):
    def trigger_time(self, trigger: EventTrigger) -> datetime | None: ...


def matching_event_time(
    events: Sequence[Mapping[str, Any]], trigger: EventTrigger
) -> datetime | None:
    matches = [
        event
        for event in events
        if event.get("endpoint") == trigger.endpoint and event.get("status") == trigger.status
    ]
    if len(matches) < trigger.occurrence:
        return None
    return datetime.fromisoformat(str(matches[trigger.occurrence - 1]["ts"]))


class HttpEventSource:
    def __init__(self, service_urls: Mapping[str, str], token: str | None) -> None:
        self._service_urls = service_urls
        self._token = token

    def trigger_time(self, trigger: EventTrigger) -> datetime | None:
        base_url = self._service_urls.get(trigger.service)
        if base_url is None or self._token is None:
            return None
        request = urllib.request.Request(
            f"{base_url.rstrip('/')}/admin/events", headers={"X-Admin-Token": self._token}
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                events: list[Mapping[str, Any]] = json.loads(response.read())
        except (OSError, ValueError):
            return None
        return matching_event_time(events, trigger)


def release_time(
    received_at: datetime | None,
    release_after_seconds: float | None,
    trigger: EventTrigger | None,
    start_time: datetime,
    now: Callable[[], datetime],
    events: EventSource,
) -> datetime | None:
    if received_at is not None:
        return received_at
    if release_after_seconds is not None:
        due = start_time + timedelta(seconds=release_after_seconds)
        return due if now() >= due else None
    if trigger is not None:
        return events.trigger_time(trigger)
    return None
