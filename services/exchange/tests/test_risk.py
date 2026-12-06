from decimal import Decimal

import pytest

from northwind_exchange.risk import (
    AccountLimits,
    InstrumentTerms,
    ProposedOrder,
    RejectionReason,
    Side,
    check_order,
)

TERMS = InstrumentTerms(price=Decimal("150.00"), lot_size=10)
LIMITS = AccountLimits(
    cash=Decimal("30000.00"), held_quantity=200, max_order_notional=Decimal("45000.00")
)


def reason(order: ProposedOrder, terms: InstrumentTerms | None = TERMS) -> RejectionReason | None:
    rejection = check_order(order, terms, LIMITS)
    return None if rejection is None else rejection.reason


def test_unknown_symbol_is_rejected() -> None:
    assert reason(ProposedOrder("ZZZZ", Side.BUY, 10), terms=None) is (
        RejectionReason.UNKNOWN_SYMBOL
    )


def test_known_symbol_is_accepted() -> None:
    assert reason(ProposedOrder("AAPX", Side.BUY, 10)) is None


@pytest.mark.parametrize("quantity", [0, -10, 5, 15])
def test_quantity_that_is_not_a_positive_lot_multiple_is_rejected(quantity: int) -> None:
    assert reason(ProposedOrder("AAPX", Side.BUY, quantity)) is RejectionReason.INVALID_QUANTITY


@pytest.mark.parametrize("quantity", [10, 20, 190])
def test_positive_lot_multiple_is_accepted(quantity: int) -> None:
    assert reason(ProposedOrder("AAPX", Side.SELL, quantity)) is None


def test_notional_above_limit_is_rejected_even_for_sells() -> None:
    order = ProposedOrder("AAPX", Side.SELL, 310)
    terms = InstrumentTerms(price=Decimal("150.00"), lot_size=10)
    limits = AccountLimits(
        cash=Decimal("0"), held_quantity=1000, max_order_notional=Decimal("45000.00")
    )

    rejection = check_order(order, terms, limits)

    assert rejection is not None
    assert rejection.reason is RejectionReason.NOTIONAL_LIMIT
    assert rejection.detail == "notional 46,500.00 exceeds max_order_notional 45,000.00"


def test_notional_exactly_at_limit_is_accepted() -> None:
    limits = AccountLimits(
        cash=Decimal("100000"), held_quantity=0, max_order_notional=Decimal("45000.00")
    )
    assert check_order(ProposedOrder("AAPX", Side.BUY, 300), TERMS, limits) is None


def test_selling_more_than_held_is_rejected() -> None:
    assert reason(ProposedOrder("AAPX", Side.SELL, 210)) is RejectionReason.INSUFFICIENT_POSITION


def test_selling_the_whole_position_is_accepted() -> None:
    assert reason(ProposedOrder("AAPX", Side.SELL, 200)) is None


def test_selling_an_instrument_not_held_is_rejected() -> None:
    limits = AccountLimits(cash=Decimal("0"), held_quantity=0, max_order_notional=Decimal("1e6"))
    rejection = check_order(ProposedOrder("AAPX", Side.SELL, 10), TERMS, limits)
    assert rejection is not None
    assert rejection.reason is RejectionReason.INSUFFICIENT_POSITION


def test_buying_beyond_cash_is_rejected() -> None:
    assert reason(ProposedOrder("AAPX", Side.BUY, 210)) is RejectionReason.INSUFFICIENT_CASH


def test_buying_with_exactly_enough_cash_is_accepted() -> None:
    assert reason(ProposedOrder("AAPX", Side.BUY, 200)) is None


def test_selling_does_not_need_cash() -> None:
    limits = AccountLimits(cash=Decimal("0"), held_quantity=200, max_order_notional=Decimal("1e6"))
    assert check_order(ProposedOrder("AAPX", Side.SELL, 200), TERMS, limits) is None
