import hashlib
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import uvicorn

from northwind_common.seed import load_seed
from northwind_common.settings import ServiceSettings
from northwind_exchange.app import build_app
from northwind_exchange.seed import ExchangeSeed

EXAMPLE_SEED_DIR = Path(__file__).parents[2] / "services" / "exchange" / "examples" / "seed"


@pytest.fixture
def exchange_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    settings = ServiceSettings(
        start_time=datetime(2026, 3, 2, 9, 30, tzinfo=UTC),
        admin_token_hash=hashlib.sha256(b"cli-test-token").hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'exchange.db'}",
    )
    app = build_app(settings, load_seed(EXAMPLE_SEED_DIR, "exchange", ExchangeSeed))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("NW_EXCHANGE_URL", url)
    yield url
    server.should_exit = True
    thread.join()
