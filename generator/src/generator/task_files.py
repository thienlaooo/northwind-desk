import hashlib
import json
import random
import shutil
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from typing import Any

START_TIME = "2026-03-02T09:30:00+00:00"
SERVICE_PORTS = {"exchange": 8001, "mail": 8002, "chat": 8003}
EXECUTABLE_SUFFIXES = (".sh",)


@dataclass
class TaskFiles:
    contents: dict[str, str] = field(default_factory=dict)

    def add(self, path: str, text: str) -> None:
        self.contents[path] = text if text.endswith("\n") else f"{text}\n"

    def add_json(self, path: str, data: Any) -> None:
        self.add(path, json.dumps(data, indent=2, ensure_ascii=False))

    def add_template(self, task_type: str, path: str) -> None:
        template = files("generator").joinpath("templates", task_type, *path.split("/"))
        self.add(path, template.read_text())

    def write(self, directory: Path, force: bool) -> None:
        if directory.exists():
            if not force:
                raise FileExistsError(f"{directory} exists; pass --force to regenerate it")
            if not (directory / "task.toml").is_file():
                raise FileExistsError(f"{directory} does not look like a task; not replacing it")
            shutil.rmtree(directory)
        for relative, text in sorted(self.contents.items()):
            target = directory / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            if relative.endswith(EXECUTABLE_SUFFIXES):
                target.chmod(0o755)


def admin_token(rng: random.Random) -> str:
    return f"nw-{rng.getrandbits(128):032x}"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def compose_file(token: str, services: list[str]) -> str:
    lines = [
        "x-service-env: &service-env",
        f'  NW_START_TIME: "{START_TIME}"',
        f'  NW_ADMIN_TOKEN_HASH: "{token_hash(token)}"',
        "",
        "services:",
        "  main:",
        "    depends_on:",
    ]
    for service in services:
        lines += [f"      {service}:", "        condition: service_healthy"]
    for service in services:
        lines += [
            f"  {service}:",
            f"    image: northwind/{service}:latest",
            "    pull_policy: never",
            "    environment:",
            "      <<: *service-env",
            f'      NW_PORT: "{SERVICE_PORTS[service]}"',
            "    volumes:",
            "      - ./seed:/seed:ro",
        ]
    return "\n".join(lines)


def task_toml(name: str, description: str, metadata: dict[str, Any]) -> str:
    metadata_lines = [f"{key} = {json.dumps(value)}" for key, value in metadata.items()]
    return "\n".join(
        [
            'schema_version = "1.4"',
            "",
            "[task]",
            f'name = "northwind/{name}"',
            f"description = {json.dumps(description)}",
            'keywords = ["finance", "trading", "compliance"]',
            "",
            "[metadata]",
            *metadata_lines,
            "",
            "[verifier]",
            "timeout_sec = 300.0",
            'network_mode = "no-network"',
            'user = "root"',
            "",
            "[agent]",
            "timeout_sec = 1800.0",
            'network_mode = "allowlist"',
            'allowed_hosts = ["api.anthropic.com", "openrouter.ai"]',
            'user = "agent"',
            "",
            "[environment]",
            'network_mode = "public"',
            "build_timeout_sec = 600.0",
            "cpus = 1",
            "memory_mb = 2048",
        ]
    )
