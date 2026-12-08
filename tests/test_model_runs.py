import json
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

import model_runs


@pytest.mark.parametrize(
    ("limit", "remaining", "message"),
    [(None, None, "Set a spending limit"), (10, 0, "spending limit is exhausted")],
)
def test_rejects_keys_without_available_capped_budget(
    monkeypatch: pytest.MonkeyPatch, limit: int | None, remaining: int | None, message: str
) -> None:
    def key_info(request: object, timeout: int) -> BytesIO:
        return BytesIO(
            json.dumps({"data": {"limit": limit, "limit_remaining": remaining}}).encode()
        )

    monkeypatch.setattr(model_runs, "urlopen", key_info)
    with pytest.raises(ValueError, match=message):
        model_runs.check_spending_limit("test-key")


@pytest.fixture
def trial(tmp_path: Path) -> Path:
    directory = tmp_path / "rebalance-0001__fixture"
    artifacts: dict[str, Any] = {
        "result.json": {
            "task_checksum": "task-checksum",
            "verifier_result": {"rewards": {"reward": 0, "sector_weight_within_target": 0}},
        },
        "agent/trajectory.json": {"schema_version": "ATIF-v1.7", "steps": [{"step_id": 1}]},
        "verifier/events/exchange.json": [{}],
        "verifier/events/mail.json": [],
        "verifier/events/chat.json": [],
    }
    for name, data in artifacts.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return directory


def test_zero_reward_is_a_completed_trial(trial: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert model_runs.report_trial(trial.parent) == "task-checksum"
    report = capsys.readouterr().out
    assert '"reward": 0' in report
    assert '"exchange": 1' in report


@pytest.mark.parametrize("artifact", ["agent/trajectory.json", "verifier/events/mail.json"])
def test_missing_replay_artifact_fails_the_batch(trial: Path, artifact: str) -> None:
    (trial / artifact).unlink()
    with pytest.raises(FileNotFoundError, match=artifact):
        model_runs.report_trial(trial.parent)
