import hashlib
import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pytest
from northwind_grader.dump_events import dump_events

from northwind_chat.app import build_app as build_chat_app
from northwind_chat.seed import ChatSeed
from northwind_common.settings import ServiceSettings
from northwind_common.testing import serve_app
from northwind_exchange.testing import serve_exchange

TOKEN = "dump-test-token"


def test_dump_writes_each_service_and_reports_unreachable_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "admin_token").write_text(TOKEN)
    chat_settings = ServiceSettings(
        start_time=datetime(2026, 3, 2, 9, 30, tzinfo=UTC),
        admin_token_hash=hashlib.sha256(TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'chat.db'}",
    )
    chat_seed = ChatSeed.model_validate({"user": "analyst", "channels": [{"name": "trading"}]})

    with (
        serve_exchange(tmp_path, TOKEN) as exchange_url,
        serve_app(build_chat_app(chat_settings, chat_seed)) as chat_url,
    ):
        monkeypatch.setenv("NW_EXCHANGE_ADMIN_URL", exchange_url)
        monkeypatch.setenv("NW_CHAT_ADMIN_URL", chat_url)
        monkeypatch.setenv("NW_MAIL_ADMIN_URL", "http://127.0.0.1:1")
        urllib.request.urlopen(f"{chat_url}/channels").read()
        outcome = dump_events(tmp_path / "events", tmp_path / "admin_token")

    assert outcome["exchange"] == "0 events"
    assert outcome["chat"] == "1 events"
    assert outcome["mail"].startswith("unavailable:")
    chat_events = json.loads((tmp_path / "events" / "chat.json").read_text())
    assert [event["endpoint"] for event in chat_events] == ["GET /channels"]
    assert not (tmp_path / "events" / "mail.json").exists()
