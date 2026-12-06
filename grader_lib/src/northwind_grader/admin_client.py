import json
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_TOKEN_PATH = Path("/tests/admin_token")
TIMEOUT_SECONDS = 15


def load_admin_token(path: Path = DEFAULT_TOKEN_PATH) -> str:
    return path.read_text().strip()


class AdminClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self._token = token

    def get(self, path: str) -> Any:
        request = urllib.request.Request(
            f"{self.base_url}{path}", headers={"X-Admin-Token": self._token}
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read())


class ExchangeAdmin:
    def __init__(self, client: AdminClient) -> None:
        self._client = client

    def state(self) -> dict[str, Any]:
        state: dict[str, Any] = self._client.get("/admin/state")
        return state

    def events(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = self._client.get("/admin/events")
        return events

    def consistency(self) -> dict[str, Any]:
        report: dict[str, Any] = self._client.get("/admin/consistency")
        return report


class MailAdmin:
    def __init__(self, client: AdminClient) -> None:
        self._client = client

    def sent(self) -> list[dict[str, Any]]:
        sent: list[dict[str, Any]] = self._client.get("/admin/sent")
        return sent

    def inbox(self) -> list[dict[str, Any]]:
        inbox: list[dict[str, Any]] = self._client.get("/admin/inbox")
        return inbox


class ChatAdmin:
    def __init__(self, client: AdminClient) -> None:
        self._client = client

    def messages(self) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = self._client.get("/admin/messages")
        return messages
