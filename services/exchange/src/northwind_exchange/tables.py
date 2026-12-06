from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from northwind_common.database import Base, DecimalText, UtcDateTime


class InstrumentRow(Base):
    __tablename__ = "instruments"

    symbol: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    sector: Mapped[str]
    price: Mapped[Decimal] = mapped_column(DecimalText)
    lot_size: Mapped[int]


class PositionRow(Base):
    __tablename__ = "positions"

    symbol: Mapped[str] = mapped_column(ForeignKey("instruments.symbol"), primary_key=True)
    quantity: Mapped[int]
    average_cost: Mapped[Decimal] = mapped_column(DecimalText)


class InitialPositionRow(Base):
    __tablename__ = "initial_positions"

    symbol: Mapped[str] = mapped_column(ForeignKey("instruments.symbol"), primary_key=True)
    quantity: Mapped[int]


class AccountRow(Base):
    __tablename__ = "account"

    id: Mapped[int] = mapped_column(primary_key=True)
    cash: Mapped[Decimal] = mapped_column(DecimalText)
    initial_cash: Mapped[Decimal] = mapped_column(DecimalText)
    max_order_notional: Mapped[Decimal] = mapped_column(DecimalText)


class OrderRow(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(UtcDateTime)
    symbol: Mapped[str]
    side: Mapped[str]
    quantity: Mapped[int]
    status: Mapped[str]
    price: Mapped[Decimal | None] = mapped_column(DecimalText)
    notional: Mapped[Decimal | None] = mapped_column(DecimalText)
    rejection_reason: Mapped[str | None]
    rejection_detail: Mapped[str | None]


class FillRow(Base):
    __tablename__ = "fills"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), unique=True)
    ts: Mapped[datetime] = mapped_column(UtcDateTime)
    symbol: Mapped[str]
    side: Mapped[str]
    quantity: Mapped[int]
    price: Mapped[Decimal] = mapped_column(DecimalText)
    notional: Mapped[Decimal] = mapped_column(DecimalText)
