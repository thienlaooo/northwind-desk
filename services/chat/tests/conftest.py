import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from northwind_chat.app import build_app
from northwind_chat.seed import ChatSeed
from northwind_common.clock import Clock
from northwind_common.settings import ServiceSettings

ADMIN_TOKEN = "chat-test-token"
ADMIN_HEADERS = {"X-Admin-Token": ADMIN_TOKEN}
START = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)

SEED = ChatSeed.model_validate(
    {
        "user": "analyst",
        "channels": [
            {"name": "trading", "topic": "Desk execution"},
            {"name": "compliance", "topic": "Ask Compliance"},
        ],
        "messages": [
            {
                "channel": "trading",
                "author": "ingrid",
                "text": "Morning all.",
                "posted_at": "2026-03-02T08:50:00+00:00",
            }
        ],
        "rules": [
            {
                "channel": "compliance",
                "match_regex": r"\b(limit|notional)\b",
                "reply": "The per-order limit is USD 8,000.",
                "author": "compliance-bot",
                "delay_seconds": 30,
            },
            {
                "channel": "trading",
                "match_regex": "done",
                "reply": "Thanks!",
                "author": "ingrid",
            },
        ],
    }
)


class FakeMonotonic:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value


@pytest.fixture
def monotonic() -> FakeMonotonic:
    return FakeMonotonic()


@pytest.fixture
def client(tmp_path: Path, monotonic: FakeMonotonic) -> Iterator[TestClient]:
    settings = ServiceSettings(
        start_time=START,
        admin_token_hash=hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'chat.db'}",
    )
    with TestClient(build_app(settings, SEED, Clock(START, monotonic))) as test_client:
        yield test_client
