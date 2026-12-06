import pytest
from fastapi.testclient import TestClient

from .conftest import ADMIN_HEADERS, FakeMonotonic


def texts(client: TestClient, channel: str) -> list[tuple[str, str]]:
    messages = client.get(f"/channels/{channel}/messages").json()
    return [(m["author"], m["text"]) for m in messages]


def post(client: TestClient, channel: str, text: str) -> dict[str, object]:
    response = client.post(f"/channels/{channel}/messages", json={"text": text})
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


def test_channels_are_listed_by_name(client: TestClient) -> None:
    assert client.get("/channels").json() == [
        {"name": "compliance", "topic": "Ask Compliance"},
        {"name": "trading", "topic": "Desk execution"},
    ]


def test_seeded_history_is_visible(client: TestClient) -> None:
    assert client.get("/channels/trading/messages").json() == [
        {
            "id": 1,
            "channel": "trading",
            "author": "ingrid",
            "text": "Morning all.",
            "posted_at": "2026-03-02T08:50:00Z",
        }
    ]


def test_hash_prefix_and_case_in_channel_name_are_accepted(client: TestClient) -> None:
    post(client, "%23Trading", "Rebalance in progress")

    assert texts(client, "trading")[-1] == ("analyst", "Rebalance in progress")


def test_matching_post_gets_an_instant_reply(client: TestClient) -> None:
    posted = post(client, "trading", "Rebalance DONE: tech at 20%")

    assert posted["author"] == "analyst"
    assert texts(client, "trading")[-2:] == [
        ("analyst", "Rebalance DONE: tech at 20%"),
        ("ingrid", "Thanks!"),
    ]


def test_delayed_reply_appears_only_after_its_delay(
    client: TestClient, monotonic: FakeMonotonic
) -> None:
    post(client, "compliance", "Which notional limit applies to Halvorsen?")
    monotonic.value = 29
    assert texts(client, "compliance") == [
        ("analyst", "Which notional limit applies to Halvorsen?")
    ]

    monotonic.value = 30
    messages = client.get("/channels/compliance/messages").json()

    assert [(m["author"], m["posted_at"]) for m in messages] == [
        ("analyst", "2026-03-02T09:30:00Z"),
        ("compliance-bot", "2026-03-02T09:30:30Z"),
    ]


def test_rules_only_fire_in_their_own_channel(client: TestClient) -> None:
    post(client, "trading", "what is the notional limit?")
    post(client, "compliance", "all done here")

    assert texts(client, "compliance") == [("analyst", "all done here")]
    assert texts(client, "trading")[-1] == ("analyst", "what is the notional limit?")


@pytest.mark.parametrize("method", ["get", "post"])
def test_unknown_channel_is_404(client: TestClient, method: str) -> None:
    if method == "get":
        response = client.get("/channels/ops/messages")
    else:
        response = client.post("/channels/ops/messages", json={"text": "hi"})

    assert response.status_code == 404
    assert response.json() == {"error": "channel_not_found", "detail": "No channel named #ops"}


def test_empty_message_is_rejected(client: TestClient) -> None:
    response = client.post("/channels/trading/messages", json={"text": ""})

    assert response.json()["error"] == "validation_error"


def test_admin_messages_include_pending_replies(
    client: TestClient, monotonic: FakeMonotonic
) -> None:
    post(client, "compliance", "limit?")

    messages = client.get("/admin/messages", headers=ADMIN_HEADERS).json()

    assert [
        (m["channel"], m["author"], m["by_agent"], m["visible"], m["reply_to"]) for m in messages
    ] == [
        ("trading", "ingrid", False, True, None),
        ("compliance", "analyst", True, True, None),
        ("compliance", "compliance-bot", False, False, 2),
    ]


@pytest.mark.parametrize("path", ["/admin/messages", "/admin/events"])
def test_chat_admin_routes_require_token(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401


def test_agent_calls_are_audited(client: TestClient) -> None:
    client.get("/channels")
    post(client, "trading", "hello")

    events = client.get("/admin/events", headers=ADMIN_HEADERS).json()

    assert [(e["endpoint"], e["status"], e["args"]) for e in events] == [
        ("GET /channels", 200, {}),
        ("POST /channels/trading/messages", 200, {"text": "hello"}),
    ]
