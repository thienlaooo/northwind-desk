import json
from typing import Any
from urllib.parse import parse_qsl

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from northwind_common.audit import AuditLog


def is_audited(path: str, status: int) -> bool:
    if path == "/health":
        return False
    if path.startswith("/admin"):
        return not 200 <= status < 300
    return True


def decode_json(raw: bytes) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode(errors="replace")


def request_args(scope: Scope, body: bytes) -> dict[str, Any]:
    args: dict[str, Any] = dict(parse_qsl(scope.get("query_string", b"").decode()))
    payload = decode_json(body)
    if isinstance(payload, dict):
        args.update(payload)
    elif payload is not None:
        args["body"] = payload
    return args


async def read_body(receive: Receive) -> bytes:
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] != "http.request":
            return bytes(body)
        body.extend(message.get("body", b""))
        if not message.get("more_body", False):
            return bytes(body)


class AuditMiddleware:
    def __init__(self, app: ASGIApp, audit_log: AuditLog) -> None:
        self.app = app
        self.audit_log = audit_log

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_body = await read_body(receive)
        response_body = bytearray()
        status = 500
        body_delivered = False

        async def replay_body() -> Message:
            nonlocal body_delivered
            if body_delivered:
                return await receive()
            body_delivered = True
            return {"type": "http.request", "body": request_body, "more_body": False}

        async def send_and_capture(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                response_body.extend(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, replay_body, send_and_capture)
        finally:
            if is_audited(scope["path"], status):
                await run_in_threadpool(
                    self.audit_log.record,
                    f"{scope['method']} {scope['path']}",
                    request_args(scope, request_body),
                    decode_json(bytes(response_body)),
                    status,
                )
