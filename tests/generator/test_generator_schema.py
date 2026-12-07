import json
import os
import tomllib
from pathlib import Path

import pytest
from generator.__main__ import main
from generator.task_files import token_hash

from northwind_chat.seed import ChatSeed
from northwind_exchange.seed import ExchangeSeed
from northwind_mail.seed import MailSeed

REQUIRED_FILES = [
    "instruction.md",
    "task.toml",
    "environment/Dockerfile",
    "environment/docker-compose.yaml",
    "environment/seed/exchange.json",
    "environment/seed/mail.json",
    "environment/seed/chat.json",
    "environment/data_room/risk_policy.md",
    "environment/data_room/restricted_list.csv",
    "solution/solve.sh",
    "solution/solve.py",
    "tests/test.sh",
    "tests/test_rebalance.py",
    "tests/expected.json",
    "tests/admin_token",
]


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    out = tmp_path_factory.mktemp("generated")
    main(["rebalance", "--seed", "1", "--count", "10", "--out", str(out)])
    return sorted(out.iterdir())


def test_every_folder_has_the_harbor_layout(generated: list[Path]) -> None:
    for task in generated:
        for relative in REQUIRED_FILES:
            assert (task / relative).is_file(), f"{task.name}: missing {relative}"
        assert len(list((task / "environment" / "data_room").glob("client_*.md"))) == 1
        for script in ("solution/solve.sh", "tests/test.sh"):
            assert os.access(task / script, os.X_OK), f"{task.name}: {script} not executable"


def test_seeds_load_with_the_service_models(generated: list[Path]) -> None:
    for task in generated:
        seed_dir = task / "environment" / "seed"
        ExchangeSeed.model_validate_json((seed_dir / "exchange.json").read_text())
        MailSeed.model_validate_json((seed_dir / "mail.json").read_text())
        ChatSeed.model_validate_json((seed_dir / "chat.json").read_text())


def test_task_toml_names_the_task_and_records_knobs(generated: list[Path]) -> None:
    for task in generated:
        config = tomllib.loads((task / "task.toml").read_text())
        assert config["task"]["name"] == f"northwind/{task.name}"
        assert config["metadata"]["seed"] == int(task.name.split("-")[1])
        assert config["agent"]["user"] == "agent"
        assert config["verifier"]["network_mode"] == "no-network"


def test_compose_holds_only_the_hash_of_the_test_token(generated: list[Path]) -> None:
    for task in generated:
        token = (task / "tests" / "admin_token").read_text().strip()
        compose = (task / "environment" / "docker-compose.yaml").read_text()
        assert token_hash(token) in compose
        assert token not in compose
        environment_text = "".join(
            path.read_text() for path in (task / "environment").rglob("*") if path.is_file()
        )
        assert token not in environment_text


def test_nothing_in_the_environment_reveals_expected_values(generated: list[Path]) -> None:
    for task in generated:
        expected = json.loads((task / "tests" / "expected.json").read_text())
        data_room = "".join(
            path.read_text() for path in (task / "environment" / "data_room").iterdir()
        )
        assert f"{expected['minimal_turnover']:,.2f}" not in data_room
        assert "minimal_turnover" not in data_room
