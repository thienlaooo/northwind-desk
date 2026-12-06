import threading
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from northwind_common.clock import Clock
from northwind_exchange.risk import (
    AccountLimits,
    InstrumentTerms,
    ProposedOrder,
    Rejection,
    Side,
    check_order,
)
from northwind_exchange.schemas import (
    AdminState,
    ConsistencyReport,
    Exposure,
    Fill,
    Instrument,
    Mismatch,
    Order,
    OrderRequest,
    OrderStatus,
    Portfolio,
    Position,
    SectorExposure,
)
from northwind_exchange.seed import ExchangeSeed
from northwind_exchange.tables import (
    AccountRow,
    FillRow,
    InitialPositionRow,
    InstrumentRow,
    OrderRow,
    PositionRow,
)

ACCOUNT_ID = 1
WEIGHT_PRECISION = Decimal("0.000001")


class OrderRejected(Exception):
    def __init__(self, order: Order) -> None:
        super().__init__(order.rejection_detail)
        self.order = order


class Exchange:
    def __init__(self, engine: Engine, clock: Clock) -> None:
        self._engine = engine
        self._clock = clock
        self._order_lock = threading.Lock()

    def initialize(self, seed: ExchangeSeed) -> None:
        with Session(self._engine) as session, session.begin():
            if session.get(AccountRow, ACCOUNT_ID) is not None:
                return
            session.add(
                AccountRow(
                    id=ACCOUNT_ID,
                    cash=seed.cash,
                    initial_cash=seed.cash,
                    max_order_notional=seed.max_order_notional,
                )
            )
            session.add_all(InstrumentRow(**item.model_dump()) for item in seed.instruments)
            session.flush()
            session.add_all(PositionRow(**item.model_dump()) for item in seed.positions)
            session.add_all(
                InitialPositionRow(symbol=item.symbol, quantity=item.quantity)
                for item in seed.positions
            )

    def instruments(self) -> list[Instrument]:
        with Session(self._engine) as session:
            rows = session.scalars(select(InstrumentRow).order_by(InstrumentRow.symbol))
            return [Instrument.model_validate(row) for row in rows]

    def portfolio(self) -> Portfolio:
        with Session(self._engine) as session:
            account = self._account(session)
            positions = [
                Position(
                    symbol=position.symbol,
                    quantity=position.quantity,
                    average_cost=position.average_cost,
                    price=instrument.price,
                    market_value=instrument.price * position.quantity,
                )
                for position, instrument in session.execute(
                    select(PositionRow, InstrumentRow)
                    .join(InstrumentRow, PositionRow.symbol == InstrumentRow.symbol)
                    .where(PositionRow.quantity > 0)
                    .order_by(PositionRow.symbol)
                )
            ]
        total_value = account.cash + sum(
            (position.market_value for position in positions), Decimal(0)
        )
        return Portfolio(positions=positions, cash=account.cash, total_value=total_value)

    def exposure(self) -> Exposure:
        portfolio = self.portfolio()
        sector_of = {instrument.symbol: instrument.sector for instrument in self.instruments()}
        sector_values: defaultdict[str, Decimal] = defaultdict(Decimal)
        for position in portfolio.positions:
            sector_values[sector_of[position.symbol]] += position.market_value
        return Exposure(
            total_value=portfolio.total_value,
            cash=portfolio.cash,
            cash_weight=weight(portfolio.cash, portfolio.total_value),
            sectors=[
                SectorExposure(
                    sector=sector,
                    market_value=value,
                    weight=weight(value, portfolio.total_value),
                )
                for sector, value in sorted(sector_values.items())
            ],
        )

    def orders(self) -> list[Order]:
        with Session(self._engine) as session:
            rows = session.scalars(select(OrderRow).order_by(OrderRow.id))
            return [Order.model_validate(row) for row in rows]

    def fills(self) -> list[Fill]:
        with Session(self._engine) as session:
            rows = session.scalars(select(FillRow).order_by(FillRow.id))
            return [Fill.model_validate(row) for row in rows]

    def admin_state(self) -> AdminState:
        portfolio = self.portfolio()
        with Session(self._engine) as session:
            max_order_notional = self._account(session).max_order_notional
        return AdminState(
            positions=portfolio.positions,
            cash=portfolio.cash,
            total_value=portfolio.total_value,
            max_order_notional=max_order_notional,
            orders=self.orders(),
            fills=self.fills(),
        )

    def consistency(self) -> ConsistencyReport:
        with Session(self._engine) as session:
            account = self._account(session)
            expected_quantities: defaultdict[str, int] = defaultdict(int)
            for initial in session.scalars(select(InitialPositionRow)):
                expected_quantities[initial.symbol] += initial.quantity
            expected_cash = account.initial_cash
            for fill in session.scalars(select(FillRow)):
                direction = 1 if fill.side == Side.BUY else -1
                expected_quantities[fill.symbol] += direction * fill.quantity
                expected_cash -= direction * fill.notional
            actual_quantities = {
                position.symbol: position.quantity
                for position in session.scalars(select(PositionRow))
            }
            actual_cash = account.cash
        mismatches: list[Mismatch] = []
        for symbol in sorted(expected_quantities.keys() | actual_quantities.keys()):
            expected = expected_quantities.get(symbol, 0)
            actual = actual_quantities.get(symbol, 0)
            if expected != actual:
                mismatches.append(
                    Mismatch(item=symbol, expected=Decimal(expected), actual=Decimal(actual))
                )
        if expected_cash != actual_cash:
            mismatches.append(Mismatch(item="cash", expected=expected_cash, actual=actual_cash))
        return ConsistencyReport(consistent=not mismatches, mismatches=mismatches)

    def place_order(self, request: OrderRequest) -> Order:
        proposed = ProposedOrder(request.symbol, request.side, request.quantity)
        with self._order_lock, Session(self._engine, expire_on_commit=False) as session:
            with session.begin():
                instrument = session.get(InstrumentRow, proposed.symbol)
                position = session.get(PositionRow, proposed.symbol)
                account = self._account(session)
                terms = (
                    None
                    if instrument is None
                    else InstrumentTerms(instrument.price, instrument.lot_size)
                )
                limits = AccountLimits(
                    cash=account.cash,
                    held_quantity=0 if position is None else position.quantity,
                    max_order_notional=account.max_order_notional,
                )
                rejection = check_order(proposed, terms, limits)
                if rejection is not None:
                    row = self._record_rejection(session, proposed, rejection)
                else:
                    assert instrument is not None
                    row = self._fill(session, proposed, instrument, position, account)
            order = Order.model_validate(row)
        if order.status is OrderStatus.REJECTED:
            raise OrderRejected(order)
        return order

    def _account(self, session: Session) -> AccountRow:
        account = session.get(AccountRow, ACCOUNT_ID)
        if account is None:
            raise RuntimeError("Exchange state is not initialized")
        return account

    def _record_rejection(
        self, session: Session, proposed: ProposedOrder, rejection: Rejection
    ) -> OrderRow:
        row = OrderRow(
            ts=self._clock.now(),
            symbol=proposed.symbol,
            side=proposed.side.value,
            quantity=proposed.quantity,
            status=OrderStatus.REJECTED.value,
            price=None,
            notional=None,
            rejection_reason=rejection.reason.value,
            rejection_detail=rejection.detail,
        )
        session.add(row)
        session.flush()
        return row

    def _fill(
        self,
        session: Session,
        proposed: ProposedOrder,
        instrument: InstrumentRow,
        position: PositionRow | None,
        account: AccountRow,
    ) -> OrderRow:
        now = self._clock.now()
        notional = instrument.price * proposed.quantity
        if position is None:
            position = PositionRow(symbol=proposed.symbol, quantity=0, average_cost=Decimal(0))
            session.add(position)
        if proposed.side is Side.BUY:
            held_cost = position.average_cost * position.quantity
            position.quantity += proposed.quantity
            position.average_cost = (held_cost + notional) / position.quantity
            account.cash -= notional
        else:
            position.quantity -= proposed.quantity
            account.cash += notional
        row = OrderRow(
            ts=now,
            symbol=proposed.symbol,
            side=proposed.side.value,
            quantity=proposed.quantity,
            status=OrderStatus.FILLED.value,
            price=instrument.price,
            notional=notional,
            rejection_reason=None,
            rejection_detail=None,
        )
        session.add(row)
        session.flush()
        session.add(
            FillRow(
                order_id=row.id,
                ts=now,
                symbol=proposed.symbol,
                side=proposed.side.value,
                quantity=proposed.quantity,
                price=instrument.price,
                notional=notional,
            )
        )
        return row


def weight(part: Decimal, total: Decimal) -> Decimal:
    if total == 0:
        return Decimal(0)
    return (part / total).quantize(WEIGHT_PRECISION)
