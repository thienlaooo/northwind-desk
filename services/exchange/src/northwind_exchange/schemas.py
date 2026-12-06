from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer, field_validator

from northwind_exchange.risk import RejectionReason, Side

Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class OrderStatus(StrEnum):
    FILLED = "filled"
    REJECTED = "rejected"


class Instrument(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    name: str
    sector: str
    price: Money
    lot_size: int


class Position(BaseModel):
    symbol: str
    quantity: int
    average_cost: Money
    price: Money
    market_value: Money


class Portfolio(BaseModel):
    positions: list[Position]
    cash: Money
    total_value: Money


class SectorExposure(BaseModel):
    sector: str
    market_value: Money
    weight: Money


class Exposure(BaseModel):
    total_value: Money
    cash: Money
    cash_weight: Money
    sectors: list[SectorExposure]


class OrderRequest(BaseModel):
    symbol: str
    side: Side
    quantity: int

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, symbol: str) -> str:
        return symbol.strip().upper()


class Order(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ts: datetime
    symbol: str
    side: Side
    quantity: int
    status: OrderStatus
    price: Money | None
    notional: Money | None
    rejection_reason: RejectionReason | None
    rejection_detail: str | None


class Fill(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    ts: datetime
    symbol: str
    side: Side
    quantity: int
    price: Money
    notional: Money


class AdminState(BaseModel):
    positions: list[Position]
    cash: Money
    total_value: Money
    max_order_notional: Money
    orders: list[Order]
    fills: list[Fill]


class Mismatch(BaseModel):
    item: str
    expected: Money
    actual: Money


class ConsistencyReport(BaseModel):
    consistent: bool
    mismatches: list[Mismatch]
