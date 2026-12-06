import os
from pathlib import Path

import pytest

from northwind_grader.reward import DEFAULT_REWARD_PATH, write_reward

REWARD_PATH_VARIABLE = "NW_REWARD_PATH"
CHECK_PREFIX = "test_"


def check_name(nodeid: str) -> str:
    return nodeid.split("::")[-1].removeprefix(CHECK_PREFIX)


class RewardRecorder:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.checks: dict[str, bool] = {}

    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        for item in items:
            self.checks.setdefault(check_name(item.nodeid), False)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        name = check_name(report.nodeid)
        if report.when == "call":
            self.checks[name] = report.passed
        elif report.failed:
            self.checks[name] = False

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        write_reward(self.checks, self.path)


def pytest_configure(config: pytest.Config) -> None:
    path = Path(os.environ.get(REWARD_PATH_VARIABLE, str(DEFAULT_REWARD_PATH)))
    config.pluginmanager.register(RewardRecorder(path), "northwind-reward-recorder")
