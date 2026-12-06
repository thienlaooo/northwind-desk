from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

from northwind_common.admin import common_admin_router
from northwind_common.audit import AuditLog
from northwind_common.audit_middleware import AuditMiddleware
from northwind_common.clock import Clock
from northwind_common.context import ServiceContext
from northwind_common.database import open_database
from northwind_common.errors import install_error_handlers
from northwind_common.settings import ServiceSettings


class Health(BaseModel):
    status: str
    service: str


def create_service_app(
    service: str,
    settings: ServiceSettings,
    routers: list[APIRouter],
    clock: Clock | None = None,
) -> FastAPI:
    service_clock = clock or Clock(settings.start_time)
    engine = open_database(settings.database_url)
    audit_log = AuditLog(engine, service, service_clock)

    app = FastAPI(title=f"northwind-{service}")
    app.state.context = ServiceContext(service, settings, service_clock, engine, audit_log)
    install_error_handlers(app)
    app.add_middleware(AuditMiddleware, audit_log=audit_log)

    @app.get("/health")
    def health() -> Health:
        return Health(status="ok", service=service)

    app.include_router(common_admin_router)
    for router in routers:
        app.include_router(router)
    return app
