import json
import os
from pathlib import Path

from northwind_grader.admin_client import DEFAULT_TOKEN_PATH, AdminClient, load_admin_token

SERVICE_URL_VARIABLES = {
    "exchange": ("NW_EXCHANGE_ADMIN_URL", "http://localhost:8001"),
    "mail": ("NW_MAIL_ADMIN_URL", "http://localhost:8002"),
    "chat": ("NW_CHAT_ADMIN_URL", "http://localhost:8003"),
}
DEFAULT_OUTPUT = Path("/logs/verifier/events")


def dump_events(
    output: Path = DEFAULT_OUTPUT, token_path: Path = DEFAULT_TOKEN_PATH
) -> dict[str, str]:
    output.mkdir(parents=True, exist_ok=True)
    token = load_admin_token(token_path)
    outcome = {}
    for service, (variable, default) in SERVICE_URL_VARIABLES.items():
        client = AdminClient(os.environ.get(variable, default), token)
        try:
            events = client.get("/admin/events")
        except OSError as error:
            outcome[service] = f"unavailable: {error}"
            continue
        (output / f"{service}.json").write_text(json.dumps(events, indent=1))
        outcome[service] = f"{len(events)} events"
    return outcome


if __name__ == "__main__":
    for service, result in dump_events().items():
        print(f"{service}: {result}")
