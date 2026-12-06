from dataclasses import dataclass

from fastapi import Request
from sqlalchemy import Engine

from northwind_common.audit import AuditLog
from northwind_common.clock import Clock
from northwind_common.settings import ServiceSettings


@dataclass(frozen=True)
class ServiceContext:
    service: str
    settings: ServiceSettings
    clock: Clock
    engine: Engine
    audit_log: AuditLog


def service_context(request: Request) -> ServiceContext:
    context: ServiceContext = request.app.state.context
    return context
