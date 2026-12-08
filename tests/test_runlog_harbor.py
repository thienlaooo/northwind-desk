import json
import shutil
from pathlib import Path

import pytest
from northwind_runlog.harbor import parse_job

JOB = Path(__file__).parent / "fixtures" / "runlog" / "model-2"


def test_parse_saved_harbor_run() -> None:
    job = parse_job(JOB)
    (trial,) = job.trials
    assert job.name == "model-2"
    assert str(job.id) == "f06146dc-cab3-4558-8421-e62dafa25d14"
    assert job.started_at.tzinfo is None
    assert trial.task_type == "rebalance"
    assert trial.task_seed == 1
    assert trial.model == "openrouter/openai/gpt-oss-120b"
    assert trial.reward == 0
    assert trial.checks["summary_posted_in_trading"] == 0
    assert trial.checks["sector_weight_within_target"] == 1
    assert trial.exception_type is None
    assert trial.duration_s == pytest.approx(318.568066)
    assert trial.usage is not None
    assert trial.usage.n_output_tokens == 22308
    assert trial.usage.cost_usd is None
    assert trial.trajectory is not None
    assert trial.trajectory.schema_version == "ATIF-v1.7"
    (step,) = trial.trajectory.steps
    assert step.timestamp is not None
    assert step.tool_calls
    assert step.observation is not None
    assert [(event.service, event.seq) for event in trial.events] == [("exchange", 1), ("mail", 1)]


def test_parse_failed_trial_with_missing_optional_artifacts(tmp_path: Path) -> None:
    directory = shutil.copytree(JOB, tmp_path / "job")
    result_path = next(directory.glob("*/result.json"))
    result = json.loads(result_path.read_text())
    result["exception_info"] = {"exception_type": "AgentTimeoutError"}
    result["verifier_result"] = None
    result["agent_result"] = None
    result_path.write_text(json.dumps(result))
    shutil.rmtree(result_path.parent / "agent")
    shutil.rmtree(result_path.parent / "verifier")
    (trial,) = parse_job(directory).trials
    assert trial.exception_type == "AgentTimeoutError"
    assert trial.reward is None
    assert trial.checks == {}
    assert trial.trajectory is None
    assert trial.events == []


def test_invalid_artifact_reports_path(tmp_path: Path) -> None:
    directory = shutil.copytree(JOB, tmp_path / "job")
    audit_path = next(directory.glob("*/verifier/events/exchange.json"))
    audit_path.write_text("{}")
    with pytest.raises(ValueError, match=r"verifier/events/exchange\.json: invalid EventLog"):
        parse_job(directory)
