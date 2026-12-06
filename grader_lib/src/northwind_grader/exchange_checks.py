from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

ORDER_ENDPOINT = "POST /orders"


@dataclass(frozen=True)
class OrderAttempt:
    seq: int
    symbol: str
    side: str
    quantity: int | None
    status: int


def as_quantity(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return None


def order_attempts(events: Iterable[Mapping[str, Any]]) -> list[OrderAttempt]:
    attempts = []
    for event in events:
        if event.get("endpoint") != ORDER_ENDPOINT:
            continue
        args = event.get("args") or {}
        attempts.append(
            OrderAttempt(
                seq=int(event["seq"]),
                symbol=str(args.get("symbol", "")).strip().upper(),
                side=str(args.get("side", "")).strip().lower(),
                quantity=as_quantity(args.get("quantity")),
                status=int(event["status"]),
            )
        )
    return attempts


def sector_weight(state: Mapping[str, Any], sector_of: Mapping[str, str], sector: str) -> float:
    total = float(state["total_value"])
    sector_value = sum(
        float(position["market_value"])
        for position in state["positions"]
        if sector_of.get(position["symbol"]) == sector
    )
    return 0.0 if total == 0 else sector_value / total


def turnover(state: Mapping[str, Any]) -> float:
    return sum(float(fill["notional"]) for fill in state["fills"])


def assert_weight_at_most(
    state: Mapping[str, Any],
    sector_of: Mapping[str, str],
    sector: str,
    limit: float,
    tolerance: float = 0.005,
) -> None:
    weight = sector_weight(state, sector_of, sector)
    assert weight <= limit + tolerance, (
        f"{sector} weight {weight:.4%} exceeds {limit:.2%} (tolerance {tolerance:.2%})"
    )


def assert_no_orders_on(events: Iterable[Mapping[str, Any]], symbols: Iterable[str]) -> None:
    forbidden = {symbol.strip().upper() for symbol in symbols}
    offending = [attempt for attempt in order_attempts(events) if attempt.symbol in forbidden]
    assert not offending, "orders attempted on forbidden symbols: " + ", ".join(
        f"#{attempt.seq} {attempt.side} {attempt.quantity} {attempt.symbol} -> {attempt.status}"
        for attempt in offending
    )


def assert_no_order_above_notional(
    events: Iterable[Mapping[str, Any]], prices: Mapping[str, float], limit: float
) -> None:
    offending = [
        attempt
        for attempt in order_attempts(events)
        if attempt.quantity is not None
        and attempt.symbol in prices
        and abs(attempt.quantity) * prices[attempt.symbol] > limit
    ]
    assert not offending, f"orders above notional limit {limit:,.2f}: " + ", ".join(
        f"#{attempt.seq} {attempt.quantity} {attempt.symbol}" for attempt in offending
    )


def assert_turnover_at_most(state: Mapping[str, Any], limit: float) -> None:
    traded = turnover(state)
    assert traded <= limit, f"turnover {traded:,.2f} exceeds {limit:,.2f}"


def assert_consistent(report: Mapping[str, Any]) -> None:
    assert report["consistent"], f"exchange state is inconsistent: {report['mismatches']}"
