import json
from pathlib import Path

import pytest

PLUGIN = "northwind_grader.reward_plugin"


def run_checks(pytester: pytest.Pytester, source: str) -> dict[str, int]:
    reward_path = pytester.path / "logs" / "reward.json"
    pytester.makepyfile(test_checks=source)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("NW_REWARD_PATH", str(reward_path))
        pytester.runpytest_inprocess("-p", PLUGIN)
    rewards: dict[str, int] = json.loads(Path(reward_path).read_text())
    return rewards


def test_all_passing_checks_give_reward_one(pytester: pytest.Pytester) -> None:
    rewards = run_checks(
        pytester,
        "def test_weight():\n    assert True\n\ndef test_consistent():\n    assert True\n",
    )

    assert rewards == {"reward": 1, "consistent": 1, "weight": 1}


def test_failing_check_gives_reward_zero_and_keeps_others(pytester: pytest.Pytester) -> None:
    rewards = run_checks(
        pytester,
        "def test_weight():\n    assert False\n\ndef test_consistent():\n    assert True\n",
    )

    assert rewards == {"reward": 0, "consistent": 1, "weight": 0}


def test_errors_and_skips_count_as_failures(pytester: pytest.Pytester) -> None:
    rewards = run_checks(
        pytester,
        "import pytest\n\n"
        "@pytest.fixture\ndef broken():\n    raise RuntimeError('service down')\n\n"
        "def test_errored(broken):\n    pass\n\n"
        "@pytest.mark.skip\ndef test_skipped():\n    pass\n\n"
        "def test_raises():\n    raise ConnectionError('refused')\n",
    )

    assert rewards == {"reward": 0, "errored": 0, "raises": 0, "skipped": 0}


def test_collection_error_still_writes_zero_reward(pytester: pytest.Pytester) -> None:
    rewards = run_checks(pytester, "def test_weight(:\n")

    assert rewards == {"reward": 0}
