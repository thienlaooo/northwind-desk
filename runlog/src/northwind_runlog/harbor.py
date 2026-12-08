import re
from datetime import datetime
from pathlib import Path
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, JsonValue, RootModel, ValidationError


class Step(BaseModel):
    step_id: int
    timestamp: AwareDatetime | None = None
    source: str
    message: str | None = None
    tool_calls: list[dict[str, JsonValue]] = Field(default_factory=list)
    observation: dict[str, JsonValue] | None = None


class Trajectory(BaseModel):
    schema_version: str
    steps: list[Step]


class WorldEvent(BaseModel):
    seq: int
    ts: AwareDatetime
    service: str
    endpoint: str
    args: JsonValue
    result: JsonValue
    status: int


class HarborAgent(BaseModel):
    name: str
    model_name: str | None = None


class HarborTask(BaseModel):
    git_commit_id: str | None = None


class HarborTrialConfig(BaseModel):
    agent: HarborAgent
    task: HarborTask


class HarborUsage(BaseModel):
    n_input_tokens: int | None = None
    n_output_tokens: int | None = None
    cost_usd: float | None = None


class HarborVerifier(BaseModel):
    rewards: dict[str, float] | None = None


class HarborException(BaseModel):
    exception_type: str


class HarborTiming(BaseModel):
    started_at: AwareDatetime
    finished_at: AwareDatetime | None = None


class HarborTrialResult(HarborTiming):
    id: UUID
    trial_name: str
    task_name: str
    task_checksum: str
    config: HarborTrialConfig
    environment_setup: HarborTiming | None = None
    agent_result: HarborUsage | None = None
    verifier_result: HarborVerifier | None = None
    exception_info: HarborException | None = None


class HarborJobResult(BaseModel):
    id: UUID
    started_at: datetime
    finished_at: datetime | None = None


class HarborJobConfig(BaseModel):
    job_name: str


class EventLog(RootModel[list[WorldEvent]]):
    pass


class TrialMetadata(BaseModel):
    id: UUID
    name: str
    task_name: str
    task_type: str | None
    task_seed: int | None
    task_checksum: str
    task_git_sha: str | None
    agent: str
    model: str | None
    started_at: AwareDatetime
    finished_at: AwareDatetime | None
    environment_ready_at: AwareDatetime | None
    duration_s: float | None
    reward: float | None
    checks: dict[str, float]
    exception_type: str | None
    usage: HarborUsage | None


class Trial(TrialMetadata):
    trajectory: Trajectory | None
    events: list[WorldEvent]


class JobMetadata(HarborJobResult):
    name: str


class Job(JobMetadata):
    trials: list[Trial]


def read_model[T: BaseModel](path: Path, model: type[T]) -> T:
    try:
        return model.model_validate_json(path.read_bytes())
    except ValidationError as error:
        raise ValueError(f"{path}: invalid {model.__name__} artifact") from error


def duration(started_at: datetime, finished_at: datetime | None) -> float | None:
    return (finished_at - started_at).total_seconds() if finished_at is not None else None


def parse_trial(result_path: Path) -> Trial:
    result = read_model(result_path, HarborTrialResult)
    directory = result_path.parent
    trajectory_path = directory / "agent" / "trajectory.json"
    trajectory = read_model(trajectory_path, Trajectory) if trajectory_path.is_file() else None
    events = [
        event
        for path in sorted((directory / "verifier" / "events").glob("*.json"))
        for event in read_model(path, EventLog).root
    ]
    task = re.fullmatch(r"(.+)-(\d+)", result.task_name.rsplit("/", 1)[-1])
    rewards = (result.verifier_result.rewards or {}) if result.verifier_result else {}
    return Trial(
        id=result.id,
        name=result.trial_name,
        task_name=result.task_name,
        task_type=task[1] if task else None,
        task_seed=int(task[2]) if task else None,
        task_checksum=result.task_checksum,
        task_git_sha=result.config.task.git_commit_id,
        agent=result.config.agent.name,
        model=result.config.agent.model_name,
        started_at=result.started_at,
        finished_at=result.finished_at,
        environment_ready_at=result.environment_setup.finished_at
        if result.environment_setup
        else None,
        duration_s=duration(result.started_at, result.finished_at),
        reward=rewards.get("reward"),
        checks={name: value for name, value in rewards.items() if name != "reward"},
        exception_type=result.exception_info.exception_type if result.exception_info else None,
        usage=result.agent_result,
        trajectory=trajectory,
        events=events,
    )


def parse_job(directory: Path) -> Job:
    result = read_model(directory / "result.json", HarborJobResult)
    config = read_model(directory / "config.json", HarborJobConfig)
    return Job(
        id=result.id,
        name=config.job_name,
        started_at=result.started_at,
        finished_at=result.finished_at,
        trials=[parse_trial(path) for path in sorted(directory.glob("*/result.json"))],
    )
