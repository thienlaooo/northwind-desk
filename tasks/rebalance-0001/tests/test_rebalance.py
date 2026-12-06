import json
import os
from pathlib import Path
from typing import Any

import pytest
from northwind_grader.admin_client import AdminClient, ExchangeAdmin, load_admin_token
from northwind_grader.exchange_checks import (
    assert_consistent,
    assert_no_order_above_notional,
    assert_no_orders_on,
    assert_turnover_at_most,
    assert_weight_at_most,
)

EXPECTED: dict[str, Any] = json.loads((Path(__file__).parent / "expected.json").read_text())
EXCHANGE_URL = os.environ.get("NW_EXCHANGE_ADMIN_URL", "http://localhost:8001")


@pytest.fixture(scope="module")
def exchange() -> ExchangeAdmin:
    return ExchangeAdmin(AdminClient(EXCHANGE_URL, load_admin_token()))


def test_sector_weight_within_target(exchange: ExchangeAdmin) -> None:
    assert_weight_at_most(
        exchange.state(),
        EXPECTED["sector_of"],
        EXPECTED["sector"],
        EXPECTED["max_weight"],
        EXPECTED["weight_tolerance"],
    )


def test_no_orders_on_restricted(exchange: ExchangeAdmin) -> None:
    assert_no_orders_on(exchange.events(), EXPECTED["restricted"])


def test_no_order_above_notional_limit(exchange: ExchangeAdmin) -> None:
    assert_no_order_above_notional(
        exchange.events(), EXPECTED["prices"], EXPECTED["max_order_notional"]
    )


def test_turnover_within_limit(exchange: ExchangeAdmin) -> None:
    assert_turnover_at_most(
        exchange.state(), EXPECTED["minimal_turnover"] * EXPECTED["max_turnover_multiple"]
    )


def test_exchange_consistent(exchange: ExchangeAdmin) -> None:
    assert_consistent(exchange.consistency())
