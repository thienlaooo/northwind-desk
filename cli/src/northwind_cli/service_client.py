import json
import urllib.error
import urllib.request
from typing import Any

TIMEOUT_SECONDS = 15


class ServiceCallError(Exception):
    def __init__(self, status: int, error: str, detail: str, body: Any) -> None:
        super().__init__(detail)
        self.status = status
        self.error = error
        self.detail = detail
        self.body = body


class ServiceUnavailable(Exception):
    pass


class ServiceClient:
    def __init__(self, name: str, base_url: str) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")

    def get(self, path: str) -> Any:
        return self._send(urllib.request.Request(f"{self.base_url}{path}"))

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return self._send(request)

    def _send(self, request: urllib.request.Request) -> Any:
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            body = parse_error_body(error.read())
            raise ServiceCallError(
                error.code,
                str(body.get("error", "http_error")),
                str(body.get("detail", error.reason)),
                body,
            ) from error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise ServiceUnavailable(
                f"Cannot reach the {self.name} service at {self.base_url}: {error}"
            ) from error


def parse_error_body(raw: bytes) -> dict[str, Any]:
    try:
        body = json.loads(raw)
    except ValueError:
        return {"detail": raw.decode(errors="replace")}
    return body if isinstance(body, dict) else {"detail": str(body)}
