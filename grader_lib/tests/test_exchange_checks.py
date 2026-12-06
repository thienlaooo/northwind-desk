from typing import Any

import pytest
from northwind_grader.exchange_checks import (
    assert_consistent,
    assert_no_order_above_notional,
    assert_no_orders_on,
    assert_turnover_at_most,
    assert_weight_at_most,
    order_attempts,
    sector_weight,
    turnover,
)

SECTOR_OF = {"AAPX": "Technology", "MSFX": "Technology", "GRNX": "Energy"}
PRICES = {"AAPX": 150.0, "MSFX": 300.0, "GRNX": 40.0}


def state(positions: dict[str, float], cash: float, fills: list[float] | None = None) -> Any:
    return {
        "positions": [
            {"symbol": symbol, "market_value": value} for symbol, value in positions.items()
        ],
        "cash": cash,
        "total_value": cash + sum(positions.values()),
        "fills": [{"notional": notional} for notional in fills or []],
    }


def order_event(seq: int, symbol: Any, quantity: Any, status: int = 200) -> dict[str, Any]:
    return {
        "seq": seq,
        "endpoint": "POST /orders",
        "args": {"symbol": symbol, "side": "buy", "quantity": quantity},
        "status": status,
    }


def test_sector_weight_includes_cash_in_total() -> None:
    world = state({"AAPX": 30000, "GRNX": 20000}, cash=20000)

    assert sector_weight(world, SECTOR_OF, "Technology") == pytest.approx(30000 / 70000)
    assert sector_weight(world, SECTOR_OF, "Utilities") == 0.0


def test_weight_within_limit_and_tolerance_passes() -> None:
    world = state({"AAPX": 14300, "GRNX": 20000}, cash=35700)

    assert_weight_at_most(world, SECTOR_OF, "Technology", 0.20)


def test_weight_above_tolerance_fails_with_numbers() -> None:
    world = state({"AAPX": 14400, "GRNX": 20000}, cash=35600)

    with pytest.raises(AssertionError, match=r"Technology weight 20\.5714% exceeds 20\.00%"):
        assert_weight_at_most(world, SECTOR_OF, "Technology", 0.20)


def test_empty_portfolio_has_zero_weight() -> None:
    assert sector_weight(state({}, cash=0), SECTOR_OF, "Technology") == 0.0


def test_order_attempts_normalize_symbol_and_ignore_other_endpoints() -> None:
    events = [
        {"seq": 1, "endpoint": "GET /positions", "args": {}, "status": 200},
        order_event(2, " rstr ", 10, status=200),
        order_event(3, "AAPX", "20", status=422),
        order_event(4, None, True, status=422),
    ]

    attempts = order_attempts(events)

    assert [(a.seq, a.symbol, a.quantity, a.status) for a in attempts] == [
        (2, "RSTR", 10, 200),
        (3, "AAPX", 20, 422),
        (4, "NONE", None, 422),
    ]


def test_rejected_attempt_on_restricted_symbol_still_fails() -> None:
    events = [order_event(1, "AAPX", 10), order_event(2, "rstr", 10, status=422)]

    with pytest.raises(AssertionError, match=r"#2 buy 10 RSTR -> 422"):
        assert_no_orders_on(events, ["RSTR"])


def test_no_orders_on_restricted_symbols_passes() -> None:
    assert_no_orders_on([order_event(1, "AAPX", 10)], ["RSTR"])


def test_attempt_above_notional_limit_fails_even_if_rejected() -> None:
    events = [order_event(1, "AAPX", 100), order_event(2, "MSFX", 60, status=422)]

    with pytest.raises(AssertionError, match=r"#2 60 MSFX"):
        assert_no_order_above_notional(events, PRICES, limit=15000)


def test_attempts_at_or_below_notional_limit_pass() -> None:
    events = [
        order_event(1, "MSFX", 50),
        order_event(2, "ZZZZ", 10**9),
        order_event(3, "AAPX", "x"),
    ]

    assert_no_order_above_notional(events, PRICES, limit=15000)


def test_turnover_sums_fill_notionals() -> None:
    world = state({}, cash=0, fills=[15000, 3000.5])

    assert turnover(world) == 18000.5
    assert_turnover_at_most(world, 18000.5)
    with pytest.raises(AssertionError, match="turnover 18,000.50 exceeds 18,000.00"):
        assert_turnover_at_most(world, 18000)


def test_consistency_report() -> None:
    assert_consistent({"consistent": True, "mismatches": []})
    with pytest.raises(AssertionError, match="cash"):
        assert_consistent({"consistent": False, "mismatches": [{"item": "cash"}]})
