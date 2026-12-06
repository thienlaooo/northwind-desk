import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from northwind_common.clock import Clock
from northwind_mail.app import MailSettings, build_app
from northwind_mail.seed import EventTrigger, MailSeed

ADMIN_TOKEN = "mail-test-token"
ADMIN_HEADERS = {"X-Admin-Token": ADMIN_TOKEN}
START = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)

SEED = MailSeed.model_validate(
    {
        "mailbox": "analyst@northwind.example",
        "messages": [
            {
                "id": 1,
                "sender": "Ingrid.Saether@northwind.example",
                "to": ["analyst@northwind.example"],
                "subject": "Halvorsen rebalance",
                "body": "Please bring tech to 20%.",
                "received_at": "2026-03-02T08:55:00+00:00",
            },
            {
                "id": 2,
                "sender": "ops@northwind.example",
                "to": ["analyst@northwind.example"],
                "subject": "Reminder",
                "body": "Daily check at 10:00.",
                "release_after_seconds": 600,
            },
            {
                "id": 3,
                "sender": "compliance@northwind.example",
                "to": ["analyst@northwind.example"],
                "cc": ["desk@northwind.example"],
                "subject": "Restricted list update",
                "body": "MSFX is restricted effective immediately.",
                "release_on_event": {"service": "exchange", "endpoint": "POST /orders"},
            },
        ],
    }
)


class FakeMonotonic:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value


class FakeEvents:
    def __init__(self) -> None:
        self.fired_at: datetime | None = None
        self.requested: list[EventTrigger] = []

    def trigger_time(self, trigger: EventTrigger) -> datetime | None:
        self.requested.append(trigger)
        return self.fired_at


def mail_settings(tmp_path: Path) -> MailSettings:
    return MailSettings(
        start_time=START,
        admin_token_hash=hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'mail.db'}",
    )


@pytest.fixture
def monotonic() -> FakeMonotonic:
    return FakeMonotonic()


@pytest.fixture
def events() -> FakeEvents:
    return FakeEvents()


@pytest.fixture
def client(tmp_path: Path, monotonic: FakeMonotonic, events: FakeEvents) -> Iterator[TestClient]:
    app = build_app(mail_settings(tmp_path), SEED, Clock(START, monotonic), events)
    with TestClient(app) as test_client:
        yield test_client
