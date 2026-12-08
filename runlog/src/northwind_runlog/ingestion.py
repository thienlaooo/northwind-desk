from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from northwind_runlog.harbor import JobMetadata, Trial
from northwind_runlog.storage import EventRow, JobRow, StepRow, TrialRow


class IngestRequest(BaseModel):
    job: JobMetadata
    trial: Trial


class IngestResult(BaseModel):
    trial_id: UUID
    inserted: bool


def ingest_trial(engine: Engine, request: IngestRequest) -> IngestResult:
    job, trial = request.job, request.trial
    trajectory = trial.trajectory
    data = trial.model_dump(mode="json", exclude={"trajectory", "events"})
    data["trajectory_schema_version"] = trajectory.schema_version if trajectory else None
    with engine.begin() as connection:
        connection.execute(
            pg_insert(JobRow)
            .values(
                id=job.id,
                name=job.name,
                started_at=job.started_at.isoformat(),
                finished_at=job.finished_at.isoformat() if job.finished_at else None,
            )
            .on_conflict_do_nothing(index_elements=[JobRow.id])
        )
        inserted = connection.scalar(
            pg_insert(TrialRow)
            .values(
                id=trial.id,
                job_id=job.id,
                name=trial.name,
                task_type=trial.task_type,
                model=trial.model,
                reward=trial.reward,
                started_at=trial.started_at,
                data=data,
            )
            .on_conflict_do_nothing(index_elements=[TrialRow.id])
            .returning(TrialRow.id)
        )
        if inserted is None:
            return IngestResult(trial_id=trial.id, inserted=False)
        if trajectory and trajectory.steps:
            connection.execute(
                insert(StepRow),
                [
                    {
                        "trial_id": trial.id,
                        "step_id": step.step_id,
                        "data": step.model_dump(mode="json"),
                    }
                    for step in trajectory.steps
                ],
            )
        if trial.events:
            connection.execute(
                insert(EventRow),
                [
                    {
                        "trial_id": trial.id,
                        "service": event.service,
                        "seq": event.seq,
                        "ts": event.ts,
                        "data": event.model_dump(mode="json"),
                    }
                    for event in trial.events
                ],
            )
    return IngestResult(trial_id=trial.id, inserted=True)


def ingestion_router(engine: Engine, api_key: str) -> APIRouter:
    router = APIRouter()
    key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

    def authenticate(key: Annotated[str | None, Depends(key_header)]) -> None:
        if key is None or not compare_digest(key.encode(), api_key.encode()):
            raise HTTPException(status_code=401, detail="Invalid runlog API key")

    @router.post("/ingest/trials", dependencies=[Depends(authenticate)])
    def post_trial(request: IngestRequest) -> IngestResult:
        if request.job.finished_at is None or request.trial.finished_at is None:
            raise HTTPException(status_code=422, detail="Import completed Harbor jobs and trials")
        try:
            return ingest_trial(engine, request)
        except IntegrityError as error:
            raise HTTPException(
                status_code=409, detail="Conflicting trial or timeline identity"
            ) from error

    return router
