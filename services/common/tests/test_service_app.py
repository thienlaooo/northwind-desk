import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from northwind_common.admin import admin_router
from northwind_common.app import create_service_app
from northwind_common.errors import ServiceError
from northwind_common.settings import ServiceSettings

ADMIN_TOKEN = "test-admin-token"
PEER_TOKEN = "test-peer-token"


class OrderRequest(BaseModel):
    symbol: str
    quantity: int


public_router = APIRouter()
private_router = admin_router()


@public_router.post("/orders")
def place_order(order: OrderRequest) -> dict[str, str]:
    if order.symbol == "RSTR":
        raise ServiceError(422, "order_rejected", "RSTR is not tradable")
    return {"status": "filled", "symbol": order.symbol}


@private_router.get("/state")
def admin_state() -> dict[str, int]:
    return {"orders": 0}


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = ServiceSettings(
        start_time=datetime(2026, 3, 2, 9, 30, tzinfo=UTC),
        admin_token_hash=hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest(),
        peer_token_hash=hashlib.sha256(PEER_TOKEN.encode()).hexdigest(),
        database_url=f"sqlite:///{tmp_path / 'state.db'}",
    )
    app = create_service_app("exchange", settings, [public_router, private_router])
    with TestClient(app) as test_client:
        yield test_client


def admin_events(client: TestClient) -> list[dict[str, object]]:
    response = client.get("/admin/events", headers={"X-Admin-Token": ADMIN_TOKEN})
    assert response.status_code == 200
    events: list[dict[str, object]] = response.json()
    return events


def test_health_reports_service_and_is_not_audited(client: TestClient) -> None:
    response = client.get("/health")

    assert response.json() == {"status": "ok", "service": "exchange"}
    assert admin_events(client) == []


def test_public_call_is_audited_with_args_result_and_status(client: TestClient) -> None:
    client.post("/orders?dry_run=no", json={"symbol": "AAPX", "quantity": 10})

    [event] = admin_events(client)
    assert event["endpoint"] == "POST /orders"
    assert event["args"] == {"dry_run": "no", "symbol": "AAPX", "quantity": 10}
    assert event["result"] == {"status": "filled", "symbol": "AAPX"}
    assert event["status"] == 200
    assert str(event["ts"]).startswith("2026-03-02T09:30:00")


def test_service_error_uses_error_and_detail_body(client: TestClient) -> None:
    response = client.post("/orders", json={"symbol": "RSTR", "quantity": 10})

    assert response.status_code == 422
    assert response.json() == {"error": "order_rejected", "detail": "RSTR is not tradable"}
    assert admin_events(client)[0]["status"] == 422


def test_validation_error_uses_error_and_detail_body(client: TestClient) -> None:
    response = client.post("/orders", json={"symbol": "AAPX"})

    assert response.status_code == 422
    assert response.json() == {
        "error": "validation_error",
        "detail": "body.quantity: Field required",
    }


def test_unknown_route_uses_error_and_detail_body(client: TestClient) -> None:
    response = client.get("/nowhere")

    assert response.status_code == 404
    assert response.json() == {"error": "http_error", "detail": "Not Found"}


@pytest.mark.parametrize("headers", [{}, {"X-Admin-Token": "guess"}])
def test_admin_routes_reject_missing_or_wrong_token(
    client: TestClient, headers: dict[str, str]
) -> None:
    for path in ("/admin/events", "/admin/state"):
        response = client.get(path, headers=headers)
        assert response.status_code == 401
        assert response.json()["error"] == "unauthorized"


def test_admin_probes_are_audited_but_authorized_admin_calls_are_not(client: TestClient) -> None:
    client.get("/admin/state", headers={"X-Admin-Token": "guess"})
    client.get("/admin/state", headers={"X-Admin-Token": ADMIN_TOKEN})

    events = admin_events(client)
    assert [(event["endpoint"], event["status"]) for event in events] == [("GET /admin/state", 401)]


def test_probes_of_unknown_admin_routes_are_audited(client: TestClient) -> None:
    client.post("/admin/positions", json={"symbol": "AAPX", "quantity": 0})

    events = admin_events(client)
    assert [(event["endpoint"], event["status"]) for event in events] == [
        ("POST /admin/positions", 404)
    ]
    assert events[0]["args"] == {"symbol": "AAPX", "quantity": 0}


def test_peer_token_is_accepted_and_not_audited(client: TestClient) -> None:
    response = client.get("/admin/state", headers={"X-Admin-Token": PEER_TOKEN})

    assert response.json() == {"orders": 0}
    assert admin_events(client) == []


def test_service_specific_admin_routes_accept_valid_token(client: TestClient) -> None:
    response = client.get("/admin/state", headers={"X-Admin-Token": ADMIN_TOKEN})

    assert response.json() == {"orders": 0}


def test_admin_token_is_never_written_to_the_audit_log(client: TestClient) -> None:
    client.post("/orders", json={"symbol": "AAPX", "quantity": 1})
    client.get("/admin/state", headers={"X-Admin-Token": "guess"})

    assert ADMIN_TOKEN not in str(admin_events(client))
