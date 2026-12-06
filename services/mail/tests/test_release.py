import json
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

from northwind_exchange.testing import serve_exchange
from northwind_mail.release import HttpEventSource, matching_event_time, release_time
from northwind_mail.seed import EventTrigger

START = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)
FILL = EventTrigger(service="exchange", endpoint="POST /orders", status=200)


def event(seq: int, endpoint: str, status: int, minute: int) -> dict[str, object]:
    return {
        "seq": seq,
        "endpoint": endpoint,
        "status": status,
        "ts": f"2026-03-02T09:{minute:02d}:00Z",
    }


def test_matching_event_time_counts_only_matching_status_and_endpoint() -> None:
    events = [
        event(1, "GET /positions", 200, 31),
        event(2, "POST /orders", 422, 32),
        event(3, "POST /orders", 200, 33),
        event(4, "POST /orders", 200, 34),
    ]

    assert matching_event_time(events, FILL) == datetime(2026, 3, 2, 9, 33, tzinfo=UTC)
    assert matching_event_time(events, FILL.model_copy(update={"occurrence": 2})) == datetime(
        2026, 3, 2, 9, 34, tzinfo=UTC
    )
    assert matching_event_time(events, FILL.model_copy(update={"occurrence": 3})) is None


class NoEvents:
    def trigger_time(self, trigger: EventTrigger) -> datetime | None:
        return None


def test_release_after_seconds_waits_for_the_clock() -> None:
    def at(seconds: int) -> datetime:
        return START + timedelta(seconds=seconds)

    assert release_time(None, 600, None, START, lambda: at(599), NoEvents()) is None
    assert release_time(None, 600, None, START, lambda: at(600), NoEvents()) == at(600)


def test_already_received_message_keeps_its_time() -> None:
    received = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)

    assert release_time(received, None, None, START, lambda: START, NoEvents()) == received


def post_order(url: str, symbol: str) -> None:
    request = urllib.request.Request(
        f"{url}/orders",
        data=json.dumps({"symbol": symbol, "side": "sell", "quantity": 10}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request)
    except urllib.error.HTTPError:
        pass


def admin_events(url: str) -> list[dict[str, object]]:
    request = urllib.request.Request(f"{url}/admin/events", headers={"X-Admin-Token": "admin"})
    events: list[dict[str, object]] = json.loads(urllib.request.urlopen(request).read())
    return events


def test_http_event_source_fires_on_first_fill_of_live_exchange(tmp_path: Path) -> None:
    with serve_exchange(tmp_path, "admin", peer_token="peer") as url:
        source = HttpEventSource({"exchange": url}, "peer")
        assert source.trigger_time(FILL) is None

        post_order(url, "ZZZZ")
        assert source.trigger_time(FILL) is None

        post_order(url, "AAPX")
        fired = source.trigger_time(FILL)
        events = admin_events(url)

    assert [(e["endpoint"], e["status"]) for e in events] == [
        ("POST /orders", 422),
        ("POST /orders", 200),
    ]
    assert fired == datetime.fromisoformat(str(events[1]["ts"]))


def test_http_event_source_without_token_or_reachable_service_never_fires() -> None:
    assert HttpEventSource({"exchange": "http://127.0.0.1:1"}, "peer").trigger_time(FILL) is None
    assert HttpEventSource({"exchange": "http://127.0.0.1:1"}, None).trigger_time(FILL) is None
    assert HttpEventSource({}, "peer").trigger_time(FILL) is None
