from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class RejectionReason(StrEnum):
    UNKNOWN_SYMBOL = "unknown_symbol"
    INVALID_QUANTITY = "invalid_quantity"
    NOTIONAL_LIMIT = "notional_limit"
    INSUFFICIENT_POSITION = "insufficient_position"
    INSUFFICIENT_CASH = "insufficient_cash"


@dataclass(frozen=True)
class ProposedOrder:
    symbol: str
    side: Side
    quantity: int


@dataclass(frozen=True)
class InstrumentTerms:
    price: Decimal
    lot_size: int


@dataclass(frozen=True)
class AccountLimits:
    cash: Decimal
    held_quantity: int
    max_order_notional: Decimal


@dataclass(frozen=True)
class Rejection:
    reason: RejectionReason
    detail: str


def amount(value: Decimal) -> str:
    return f"{value:,.2f}"


def check_order(
    order: ProposedOrder, terms: InstrumentTerms | None, limits: AccountLimits
) -> Rejection | None:
    if terms is None:
        return Rejection(
            RejectionReason.UNKNOWN_SYMBOL, f"{order.symbol} is not a known instrument"
        )
    if order.quantity <= 0 or order.quantity % terms.lot_size != 0:
        return Rejection(
            RejectionReason.INVALID_QUANTITY,
            f"quantity {order.quantity} must be a positive multiple of lot size {terms.lot_size}",
        )
    notional = terms.price * order.quantity
    if notional > limits.max_order_notional:
        return Rejection(
            RejectionReason.NOTIONAL_LIMIT,
            f"notional {amount(notional)} exceeds max_order_notional "
            f"{amount(limits.max_order_notional)}",
        )
    if order.side is Side.SELL and order.quantity > limits.held_quantity:
        return Rejection(
            RejectionReason.INSUFFICIENT_POSITION,
            f"cannot sell {order.quantity} {order.symbol}; holding {limits.held_quantity}",
        )
    if order.side is Side.BUY and notional > limits.cash:
        return Rejection(
            RejectionReason.INSUFFICIENT_CASH,
            f"notional {amount(notional)} exceeds available cash {amount(limits.cash)}",
        )
    return None
