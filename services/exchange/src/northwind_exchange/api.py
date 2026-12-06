from fastapi import APIRouter, Request

from northwind_common.admin import admin_router
from northwind_common.errors import ServiceError
from northwind_exchange.exchange import Exchange, OrderRejected
from northwind_exchange.schemas import (
    AdminState,
    ConsistencyReport,
    Exposure,
    Instrument,
    Order,
    OrderRequest,
    Portfolio,
)

public_router = APIRouter()
exchange_admin_router = admin_router()


def exchange_of(request: Request) -> Exchange:
    exchange: Exchange = request.app.state.exchange
    return exchange


@public_router.get("/instruments")
def list_instruments(request: Request) -> list[Instrument]:
    return exchange_of(request).instruments()


@public_router.get("/positions")
def get_positions(request: Request) -> Portfolio:
    return exchange_of(request).portfolio()


@public_router.get("/exposure")
def get_exposure(request: Request) -> Exposure:
    return exchange_of(request).exposure()


@public_router.post("/orders")
def place_order(request: Request, order: OrderRequest) -> Order:
    try:
        return exchange_of(request).place_order(order)
    except OrderRejected as rejected:
        raise ServiceError(
            422,
            str(rejected.order.rejection_reason),
            f"Order {rejected.order.id} rejected: {rejected.order.rejection_detail}",
        ) from rejected


@public_router.get("/orders")
def list_orders(request: Request) -> list[Order]:
    return exchange_of(request).orders()


@exchange_admin_router.get("/state")
def get_admin_state(request: Request) -> AdminState:
    return exchange_of(request).admin_state()


@exchange_admin_router.get("/consistency")
def get_consistency(request: Request) -> ConsistencyReport:
    return exchange_of(request).consistency()
