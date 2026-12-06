from fastapi import FastAPI

from northwind_common.app import create_service_app
from northwind_common.clock import Clock
from northwind_common.context import app_context
from northwind_common.seed import load_seed
from northwind_common.settings import ServiceSettings
from northwind_exchange.api import exchange_admin_router, public_router
from northwind_exchange.exchange import Exchange
from northwind_exchange.seed import ExchangeSeed

SERVICE = "exchange"


def build_app(settings: ServiceSettings, seed: ExchangeSeed, clock: Clock | None = None) -> FastAPI:
    app = create_service_app(SERVICE, settings, [public_router, exchange_admin_router], clock)
    context = app_context(app)
    exchange = Exchange(context.engine, context.clock)
    exchange.initialize(seed)
    app.state.exchange = exchange
    return app


def create_app() -> FastAPI:
    settings = ServiceSettings()
    return build_app(settings, load_seed(settings.seed_dir, SERVICE, ExchangeSeed))
