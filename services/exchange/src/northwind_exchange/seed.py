from collections import Counter
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, model_validator


class InstrumentSeed(BaseModel):
    symbol: str = Field(pattern=r"^[A-Z][A-Z0-9]{0,9}$")
    name: str
    sector: str
    price: Decimal = Field(gt=0)
    lot_size: int = Field(gt=0)


class PositionSeed(BaseModel):
    symbol: str
    quantity: int = Field(gt=0)
    average_cost: Decimal = Field(gt=0)


class ExchangeSeed(BaseModel):
    cash: Decimal = Field(ge=0)
    max_order_notional: Decimal = Field(gt=0)
    instruments: list[InstrumentSeed] = Field(min_length=1)
    positions: list[PositionSeed]

    @model_validator(mode="after")
    def symbols_are_consistent(self) -> Self:
        instrument_symbols = [instrument.symbol for instrument in self.instruments]
        position_symbols = [position.symbol for position in self.positions]
        symbol_lists = {"instruments": instrument_symbols, "positions": position_symbols}
        for label, symbols in symbol_lists.items():
            repeated = sorted(symbol for symbol, count in Counter(symbols).items() if count > 1)
            if repeated:
                raise ValueError(f"duplicate {label}: {', '.join(repeated)}")
        unknown = sorted(set(position_symbols) - set(instrument_symbols))
        if unknown:
            raise ValueError(f"positions reference unknown instruments: {', '.join(unknown)}")
        return self
