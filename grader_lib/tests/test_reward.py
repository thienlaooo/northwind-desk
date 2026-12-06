import json
from pathlib import Path

from northwind_grader.reward import reward_payload, write_reward


def test_reward_is_one_only_when_every_check_passes() -> None:
    assert reward_payload({"weight": True, "consistent": True}) == {
        "reward": 1,
        "consistent": 1,
        "weight": 1,
    }
    assert reward_payload({"weight": True, "consistent": False})["reward"] == 0


def test_no_checks_means_no_reward() -> None:
    assert reward_payload({}) == {"reward": 0}


def test_write_reward_creates_flat_numeric_json(tmp_path: Path) -> None:
    path = tmp_path / "verifier" / "reward.json"

    write_reward({"weight": False}, path)

    assert json.loads(path.read_text()) == {"reward": 0, "weight": 0}
