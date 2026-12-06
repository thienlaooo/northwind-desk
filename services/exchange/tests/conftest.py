import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from northwind_common.settings import ServiceSettings
from northwind_exchange.app import build_app
from northwind_exchange.seed import ExchangeSeed

ADMIN_TOKEN = "exchange-test-token"
ADMIN_HEADERS = {"X-Admin-Token": ADMIN_TOKEN}

SEED = ExchangeSeed.model_validate(
    {
        "cash": "20000.00",
        "max_order_notional": "15000.00",
        "instruments": [
            {
                "symbol": "AAPX",
                "name": "Aapex Systems",
                "sector": "Technology",
                "price": "150.00",
                "lot_size": 10,
            },
            {
                "symbol": "MSFX",
                "name": "Microsfx",
                "sector": "Technology",
                "price": "300.00",
                "lot_size": 5,
            },
            {
                "symbol": "GRNX",
                "name": "Green Energy",
                "sector": "Energy",
                "price": "40.00",
                "lot_size": 100,
            },
        ],
        "positions": [
            {"symbol": "AAPX", "quantity": 200, "average_cost": "120.00"},
            {"symbol": "GRNX", "quantity": 500, "average_cost": "35.00"},
        ],
    }
)


def exchange_settings(tmp_path: Path) -> ServiceSettings:
    return ServiceSettings(
        start_time=datetime(2026, 3, 2, 9, 30, tzinfo=UTC),
        admin_token_hash=hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'exchange.db'}",
    )


def order(client: TestClient, symbol: str, side: str, quantity: int) -> Response:
    return client.post("/orders", json={"symbol": symbol, "side": side, "quantity": quantity})


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(build_app(exchange_settings(tmp_path), SEED)) as test_client:
        yield test_client
