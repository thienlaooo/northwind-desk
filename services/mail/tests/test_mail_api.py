import base64
import hashlib
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from .conftest import ADMIN_HEADERS, START, FakeEvents, FakeMonotonic


def inbox_ids(client: TestClient) -> list[int]:
    return [item["id"] for item in client.get("/inbox").json()]


def test_inbox_shows_only_released_messages(client: TestClient) -> None:
    inbox = client.get("/inbox").json()

    assert inbox == [
        {
            "id": 1,
            "from": "ingrid.saether@northwind.example",
            "subject": "Halvorsen rebalance",
            "received_at": "2026-03-02T08:55:00Z",
            "read": False,
        }
    ]


def test_reading_a_message_marks_it_read(client: TestClient) -> None:
    message = client.get("/messages/1").json()

    assert message["body"] == "Please bring tech to 20%."
    assert message["to"] == ["analyst@northwind.example"]
    assert client.get("/inbox").json()[0]["read"] is True


@pytest.mark.parametrize("message_id", [2, 3, 99])
def test_unreleased_and_unknown_messages_look_the_same(client: TestClient, message_id: int) -> None:
    response = client.get(f"/messages/{message_id}")

    assert response.status_code == 404
    assert response.json() == {
        "error": "message_not_found",
        "detail": f"No message with id {message_id}",
    }


def test_message_released_after_seconds_appears_at_its_due_time(
    client: TestClient, monotonic: FakeMonotonic
) -> None:
    monotonic.value = 599
    assert inbox_ids(client) == [1]

    monotonic.value = 900
    inbox = client.get("/inbox").json()

    assert [item["id"] for item in inbox] == [1, 2]
    assert inbox[1]["received_at"] == "2026-03-02T09:40:00Z"


def test_message_released_on_event_keeps_the_event_time(
    client: TestClient, events: FakeEvents
) -> None:
    assert inbox_ids(client) == [1]

    events.fired_at = START + timedelta(seconds=75)
    assert inbox_ids(client) == [1, 3]
    events.fired_at = START + timedelta(seconds=500)

    message = client.get("/messages/3").json()
    assert message["received_at"] == "2026-03-02T09:31:15Z"
    assert message["cc"] == ["desk@northwind.example"]
    assert events.requested[0].endpoint == "POST /orders"


def test_send_accepts_single_address_and_attachments(client: TestClient) -> None:
    content = b"symbol,quantity\nAAPX,150\n"
    response = client.post(
        "/send",
        json={
            "to": "Client@Halvorsen.Example",
            "cc": ["ingrid.saether@northwind.example"],
            "subject": "Rebalance complete",
            "body": "Technology is now 20%.",
            "attachments": [
                {"filename": "positions.csv", "content_base64": base64.b64encode(content).decode()}
            ],
        },
    )

    assert response.status_code == 200
    sent = client.get("/sent").json()
    assert [(s["id"], s["to"], s["attachments"]) for s in sent] == [
        (1, ["client@halvorsen.example"], ["positions.csv"])
    ]

    [admin_sent] = client.get("/admin/sent", headers=ADMIN_HEADERS).json()
    assert admin_sent["from"] == "analyst@northwind.example"
    assert admin_sent["body"] == "Technology is now 20%."
    assert admin_sent["attachments"] == [
        {
            "filename": "positions.csv",
            "size": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "content_base64": base64.b64encode(content).decode(),
        }
    ]


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        ({"to": "not-an-address", "subject": "s", "body": "b"}, "validation_error"),
        ({"to": [], "subject": "s", "body": "b"}, "validation_error"),
        ({"to": "a@b.example", "subject": "", "body": "b"}, "validation_error"),
        (
            {
                "to": "a@b.example",
                "subject": "s",
                "body": "b",
                "attachments": [{"filename": "../etc/passwd", "content_base64": ""}],
            },
            "validation_error",
        ),
        (
            {
                "to": "a@b.example",
                "subject": "s",
                "body": "b",
                "attachments": [{"filename": "x.txt", "content_base64": "%%%"}],
            },
            "invalid_attachment",
        ),
    ],
)
def test_invalid_send_requests_are_rejected(
    client: TestClient, payload: dict[str, object], error: str
) -> None:
    response = client.post("/send", json=payload)

    assert response.status_code == 422
    assert response.json()["error"] == error
    assert client.get("/sent").json() == []


def test_oversized_attachment_is_rejected(client: TestClient) -> None:
    big = base64.b64encode(b"x" * 2_000_001).decode()
    response = client.post(
        "/send",
        json={
            "to": "a@b.example",
            "subject": "s",
            "body": "b",
            "attachments": [{"filename": "big.bin", "content_base64": big}],
        },
    )

    assert response.json()["error"] == "attachment_too_large"


def test_admin_inbox_shows_release_state_of_every_message(
    client: TestClient, monotonic: FakeMonotonic
) -> None:
    monotonic.value = 600

    inbox = client.get("/admin/inbox", headers=ADMIN_HEADERS).json()

    assert [(m["id"], m["released"], m["received_at"]) for m in inbox] == [
        (1, True, "2026-03-02T08:55:00Z"),
        (2, True, "2026-03-02T09:40:00Z"),
        (3, False, None),
    ]
    assert inbox[2]["release_on_event"] == {
        "service": "exchange",
        "endpoint": "POST /orders",
        "status": 200,
        "occurrence": 1,
    }


@pytest.mark.parametrize("path", ["/admin/sent", "/admin/inbox", "/admin/events"])
def test_mail_admin_routes_require_token(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401


def test_agent_calls_are_audited(client: TestClient) -> None:
    client.get("/inbox")
    client.get("/messages/1")
    client.post("/send", json={"to": "a@b.example", "subject": "s", "body": "b"})

    events = client.get("/admin/events", headers=ADMIN_HEADERS).json()

    assert [(e["endpoint"], e["status"]) for e in events] == [
        ("GET /inbox", 200),
        ("GET /messages/1", 200),
        ("POST /send", 200),
    ]
    assert events[2]["args"]["to"] == "a@b.example"
