import hashlib
import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request

from northwind_common.audit import AuditEvent
from northwind_common.context import service_context
from northwind_common.errors import ServiceError


def hash_admin_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def admin_token_matches(token: str | None, expected_hash: str) -> bool:
    if token is None:
        return False
    return hmac.compare_digest(hash_admin_token(token), expected_hash)


def require_admin(request: Request, x_admin_token: Annotated[str | None, Header()] = None) -> None:
    expected_hash = service_context(request).settings.admin_token_hash
    if not admin_token_matches(x_admin_token, expected_hash):
        raise ServiceError(401, "unauthorized", "A valid X-Admin-Token header is required")


def admin_router() -> APIRouter:
    return APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


common_admin_router = admin_router()


@common_admin_router.get("/events")
def list_events(request: Request, after_seq: int = 0) -> list[AuditEvent]:
    return service_context(request).audit_log.events(after_seq)
