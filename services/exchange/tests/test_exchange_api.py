import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from northwind_common.settings import ServiceSettings
from northwind_exchange.app import build_app
from northwind_exchange.seed import ExchangeSeed

ADMIN_TOKEN = "exchange-test-token"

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


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = ServiceSettings(
        start_time=datetime(2026, 3, 2, 9, 30, tzinfo=UTC),
        admin_token_hash=hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'exchange.db'}",
    )
    with TestClient(build_app(settings, SEED)) as test_client:
        yield test_client


def order(client: TestClient, symbol: str, side: str, quantity: int) -> Any:
    return client.post("/orders", json={"symbol": symbol, "side": side, "quantity": quantity})


def test_instruments_expose_trading_terms_only(client: TestClient) -> None:
    instruments = client.get("/instruments").json()

    assert [item["symbol"] for item in instruments] == ["AAPX", "GRNX", "MSFX"]
    assert instruments[0] == {
        "symbol": "AAPX",
        "name": "Aapex Systems",
        "sector": "Technology",
        "price": 150.0,
        "lot_size": 10,
    }


def test_positions_include_market_value_cash_and_total(client: TestClient) -> None:
    portfolio = client.get("/positions").json()

    assert portfolio["positions"] == [
        {
            "symbol": "AAPX",
            "quantity": 200,
            "average_cost": 120.0,
            "price": 150.0,
            "market_value": 30000.0,
        },
        {
            "symbol": "GRNX",
            "quantity": 500,
            "average_cost": 35.0,
            "price": 40.0,
            "market_value": 20000.0,
        },
    ]
    assert portfolio["cash"] == 20000.0
    assert portfolio["total_value"] == 70000.0


def test_exposure_weights_are_relative_to_total_value_including_cash(client: TestClient) -> None:
    exposure = client.get("/exposure").json()

    assert exposure["total_value"] == 70000.0
    assert exposure["cash_weight"] == pytest.approx(0.285714)
    assert exposure["sectors"] == [
        {"sector": "Energy", "market_value": 20000.0, "weight": pytest.approx(0.285714)},
        {"sector": "Technology", "market_value": 30000.0, "weight": pytest.approx(0.428571)},
    ]


def test_buy_fills_at_seeded_price_and_updates_cash_and_average_cost(client: TestClient) -> None:
    response = order(client, "msfx", "buy", 10)

    assert response.status_code == 200
    filled = response.json()
    assert filled["symbol"] == "MSFX"
    assert (filled["status"], filled["price"], filled["notional"]) == ("filled", 300.0, 3000.0)

    portfolio = client.get("/positions").json()
    assert portfolio["cash"] == 17000.0
    assert portfolio["total_value"] == 70000.0
    assert {"symbol": "MSFX", "quantity": 10, "average_cost": 300.0} == {
        key: portfolio["positions"][2][key] for key in ("symbol", "quantity", "average_cost")
    }


def test_buying_more_averages_the_cost(client: TestClient) -> None:
    order(client, "AAPX", "buy", 50)

    aapx = client.get("/positions").json()["positions"][0]

    assert aapx["quantity"] == 250
    assert Decimal(str(aapx["average_cost"])) == Decimal("126")


def test_selling_whole_position_removes_it_and_keeps_history(client: TestClient) -> None:
    assert order(client, "GRNX", "sell", 300).status_code == 200
    assert order(client, "GRNX", "sell", 200).status_code == 200

    portfolio = client.get("/positions").json()
    assert [position["symbol"] for position in portfolio["positions"]] == ["AAPX"]
    assert portfolio["cash"] == 40000.0
    assert [item["status"] for item in client.get("/orders").json()] == ["filled", "filled"]


@pytest.mark.parametrize(
    ("symbol", "side", "quantity", "reason", "detail"),
    [
        ("ZZZZ", "buy", 10, "unknown_symbol", "ZZZZ is not a known instrument"),
        ("AAPX", "buy", 15, "invalid_quantity", "positive multiple of lot size 10"),
        ("AAPX", "sell", 0, "invalid_quantity", "positive multiple of lot size 10"),
        ("AAPX", "sell", 110, "notional_limit", "notional 16,500.00 exceeds max_order_notional"),
        ("MSFX", "sell", 5, "insufficient_position", "cannot sell 5 MSFX; holding 0"),
    ],
)
def test_rejected_orders_return_reason_and_are_kept_in_history(
    client: TestClient, symbol: str, side: str, quantity: int, reason: str, detail: str
) -> None:
    before = client.get("/positions").json()

    response = order(client, symbol, side, quantity)

    assert response.status_code == 422
    assert response.json()["error"] == reason
    assert response.json()["detail"].startswith("Order 1 rejected: ")
    assert detail in response.json()["detail"]
    [history] = client.get("/orders").json()
    assert (history["status"], history["rejection_reason"]) == ("rejected", reason)
    assert (history["price"], history["notional"]) == (None, None)
    assert client.get("/positions").json() == before


def test_selling_more_than_remaining_position_is_rejected(client: TestClient) -> None:
    assert order(client, "GRNX", "sell", 300).status_code == 200

    response = order(client, "GRNX", "sell", 300)

    assert response.status_code == 422
    assert response.json() == {
        "error": "insufficient_position",
        "detail": "Order 2 rejected: cannot sell 300 GRNX; holding 200",
    }


def test_buy_without_enough_cash_is_rejected(client: TestClient) -> None:
    assert order(client, "MSFX", "buy", 45).status_code == 200
    assert order(client, "GRNX", "buy", 100).status_code == 200

    response = order(client, "MSFX", "buy", 10)

    assert response.status_code == 422
    assert response.json() == {
        "error": "insufficient_cash",
        "detail": "Order 3 rejected: notional 3,000.00 exceeds available cash 2,500.00",
    }


def test_malformed_order_is_a_validation_error_not_an_order(client: TestClient) -> None:
    response = client.post("/orders", json={"symbol": "AAPX", "side": "short", "quantity": 10})

    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert client.get("/orders").json() == []


def test_every_public_call_is_audited(client: TestClient) -> None:
    client.get("/instruments")
    order(client, "AAPX", "buy", 10)
    order(client, "RSTR", "buy", 10)

    events = client.get("/admin/events", headers={"X-Admin-Token": ADMIN_TOKEN}).json()

    assert [(event["endpoint"], event["status"]) for event in events] == [
        ("GET /instruments", 200),
        ("POST /orders", 200),
        ("POST /orders", 422),
    ]
    assert events[2]["args"] == {"symbol": "RSTR", "side": "buy", "quantity": 10}
    assert events[2]["result"]["error"] == "unknown_symbol"


def test_state_survives_an_app_restart_without_reseeding(tmp_path: Path) -> None:
    settings = ServiceSettings(
        start_time=datetime(2026, 3, 2, 9, 30, tzinfo=UTC),
        admin_token_hash=hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'exchange.db'}",
    )
    with TestClient(build_app(settings, SEED)) as first:
        order(first, "AAPX", "sell", 100)
    with TestClient(build_app(settings, SEED)) as second:
        assert second.get("/positions").json()["positions"][0]["quantity"] == 100
