from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from northwind_common.context import app_context

from .conftest import ADMIN_HEADERS, order


def admin_get(client: TestClient, path: str) -> Any:
    response = client.get(path, headers=ADMIN_HEADERS)
    assert response.status_code == 200
    return response.json()


def tamper(client: TestClient, statement: str) -> None:
    engine = app_context(cast(FastAPI, client.app)).engine
    with engine.begin() as connection:
        connection.execute(text(statement))


@pytest.mark.parametrize("path", ["/admin/state", "/admin/consistency"])
def test_exchange_admin_routes_require_token(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-Admin-Token": "guess"}).status_code == 401


def test_state_lists_positions_cash_orders_and_fills(client: TestClient) -> None:
    order(client, "AAPX", "sell", 100)
    order(client, "MSFX", "buy", 10)
    order(client, "ZZZZ", "buy", 10)

    state = admin_get(client, "/admin/state")

    assert state["cash"] == 32000.0
    assert state["total_value"] == 70000.0
    assert state["max_order_notional"] == 15000.0
    assert [(p["symbol"], p["quantity"]) for p in state["positions"]] == [
        ("AAPX", 100),
        ("GRNX", 500),
        ("MSFX", 10),
    ]
    assert [(o["id"], o["status"]) for o in state["orders"]] == [
        (1, "filled"),
        (2, "filled"),
        (3, "rejected"),
    ]
    assert [
        (f["order_id"], f["symbol"], f["side"], f["quantity"], f["notional"])
        for f in state["fills"]
    ] == [(1, "AAPX", "sell", 100, 15000.0), (2, "MSFX", "buy", 10, 3000.0)]


def test_consistency_is_clean_at_start_and_after_trading(client: TestClient) -> None:
    assert admin_get(client, "/admin/consistency") == {"consistent": True, "mismatches": []}

    order(client, "AAPX", "sell", 100)
    order(client, "GRNX", "sell", 500)
    order(client, "MSFX", "buy", 45)
    order(client, "MSFX", "sell", 50)

    assert admin_get(client, "/admin/consistency") == {"consistent": True, "mismatches": []}


def test_consistency_reports_position_changed_outside_fills(client: TestClient) -> None:
    order(client, "AAPX", "sell", 100)
    tamper(client, "UPDATE positions SET quantity = 150 WHERE symbol = 'AAPX'")

    assert admin_get(client, "/admin/consistency") == {
        "consistent": False,
        "mismatches": [{"item": "AAPX", "expected": 100.0, "actual": 150.0}],
    }


def test_consistency_reports_cash_changed_outside_fills(client: TestClient) -> None:
    tamper(client, "UPDATE account SET cash = '25000.00'")

    assert admin_get(client, "/admin/consistency") == {
        "consistent": False,
        "mismatches": [{"item": "cash", "expected": 20000.0, "actual": 25000.0}],
    }


def test_consistency_reports_position_that_appeared_from_nowhere(client: TestClient) -> None:
    tamper(client, "INSERT INTO positions (symbol, quantity, average_cost) VALUES ('MSFX', 5, '1')")

    report = admin_get(client, "/admin/consistency")

    assert report["mismatches"] == [{"item": "MSFX", "expected": 0.0, "actual": 5.0}]
