import json
from pathlib import Path
from typing import Any

from quality_checks import TrialOutcome, expect_repeatable, expect_reward, read_job


def write_trial(job: Path, trial: str, task: str, rewards: Any, exception: Any = None) -> None:
    (job / trial).mkdir(parents=True)
    result = {
        "task_name": f"northwind/{task}",
        "verifier_result": None if rewards is None else {"rewards": rewards},
        "exception_info": exception,
    }
    (job / trial / "result.json").write_text(json.dumps(result))


def test_read_job_maps_trials_to_task_names(tmp_path: Path) -> None:
    write_trial(tmp_path, "rebalance-0001__abc", "rebalance-0001", {"reward": 1, "weight": 1})
    write_trial(
        tmp_path,
        "rebalance-0002__def",
        "rebalance-0002",
        None,
        {"exception_type": "NonZeroAgentExitCodeError"},
    )

    outcomes = read_job(tmp_path)

    assert outcomes["rebalance-0001"].rewards == {"reward": 1.0, "weight": 1.0}
    assert outcomes["rebalance-0002"].reward is None
    assert outcomes["rebalance-0002"].exception == "NonZeroAgentExitCodeError"


def outcome(task: str, reward: float, **checks: float) -> TrialOutcome:
    return TrialOutcome(task, {"reward": reward, **checks}, None)


def test_expect_reward_reports_wrong_reward_missing_trial_and_exceptions() -> None:
    outcomes = {
        "t1": outcome("t1", 1.0),
        "t2": outcome("t2", 0.0, weight=0.0),
        "t3": TrialOutcome("t3", {}, "RewardFileNotFoundError"),
    }

    findings = expect_reward("oracle", ["t1", "t2", "t3", "t4"], outcomes, 1.0)

    assert [(f.task, f.problem.split(":")[0]) for f in findings] == [
        ("t2", "reward 0.0 != 1.0"),
        ("t3", "trial raised RewardFileNotFoundError"),
        ("t4", "no trial result"),
    ]


def test_expect_repeatable_compares_every_check() -> None:
    first = {"t1": outcome("t1", 1.0, weight=1.0), "t2": outcome("t2", 1.0, weight=1.0)}
    second = {"t1": outcome("t1", 1.0, weight=1.0), "t2": outcome("t2", 1.0, weight=0.0)}

    findings = expect_repeatable(["t1", "t2"], first, second)

    assert [(f.check, f.task) for f in findings] == [("repeatability", "t2")]
