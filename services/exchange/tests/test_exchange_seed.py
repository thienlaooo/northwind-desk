from typing import Any

import pytest
from pydantic import ValidationError

from northwind_exchange.seed import ExchangeSeed


def seed_data(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "cash": "1000",
        "max_order_notional": "500",
        "instruments": [
            {"symbol": "AAPX", "name": "Aapex", "sector": "Tech", "price": "10", "lot_size": 1}
        ],
        "positions": [{"symbol": "AAPX", "quantity": 5, "average_cost": "9"}],
    }
    data.update(overrides)
    return data


def test_valid_seed_is_accepted() -> None:
    assert ExchangeSeed.model_validate(seed_data()).positions[0].quantity == 5


def test_duplicate_instruments_are_rejected() -> None:
    instrument = seed_data()["instruments"][0]
    with pytest.raises(ValidationError, match="duplicate instruments: AAPX"):
        ExchangeSeed.model_validate(seed_data(instruments=[instrument, instrument]))


def test_duplicate_positions_are_rejected() -> None:
    position = seed_data()["positions"][0]
    with pytest.raises(ValidationError, match="duplicate positions: AAPX"):
        ExchangeSeed.model_validate(seed_data(positions=[position, position]))


def test_position_in_unknown_instrument_is_rejected() -> None:
    position = {"symbol": "ZZZZ", "quantity": 1, "average_cost": "1"}
    with pytest.raises(ValidationError, match="unknown instruments: ZZZZ"):
        ExchangeSeed.model_validate(seed_data(positions=[position]))


@pytest.mark.parametrize(("field", "value"), [("price", "0"), ("lot_size", 0), ("symbol", "aapx")])
def test_invalid_instrument_fields_are_rejected(field: str, value: Any) -> None:
    instrument = {**seed_data()["instruments"][0], field: value}
    with pytest.raises(ValidationError, match=field):
        ExchangeSeed.model_validate(seed_data(instruments=[instrument]))
