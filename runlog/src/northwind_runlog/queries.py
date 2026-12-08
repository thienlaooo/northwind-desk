from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from northwind_runlog.harbor import Step, TrialMetadata, WorldEvent
from northwind_runlog.storage import EventRow, StepRow, TrialRow


class TrialPage(BaseModel):
    trials: list[TrialMetadata]
    next_offset: int | None


class Timeline(BaseModel):
    trial: TrialMetadata
    trajectory_schema_version: str | None
    steps: list[Step]
    events: list[WorldEvent]


def list_trials(session: Session, offset: int = 0, limit: int = 25) -> TrialPage:
    rows = list(
        session.scalars(
            select(TrialRow.data)
            .order_by(TrialRow.started_at.desc(), TrialRow.id)
            .offset(offset)
            .limit(limit + 1)
        )
    )
    return TrialPage(
        trials=[TrialMetadata.model_validate(row) for row in rows[:limit]],
        next_offset=offset + limit if len(rows) > limit else None,
    )


def trial_data(session: Session, trial_id: UUID) -> dict[str, object]:
    row = session.get(TrialRow, trial_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Harbor trial not found")
    return row.data


def read_timeline(session: Session, trial_id: UUID) -> Timeline:
    data = trial_data(session, trial_id)
    version = data.get("trajectory_schema_version")
    steps = session.scalars(
        select(StepRow.data).where(StepRow.trial_id == trial_id).order_by(StepRow.step_id)
    )
    events = session.scalars(
        select(EventRow.data)
        .where(EventRow.trial_id == trial_id)
        .order_by(EventRow.ts, EventRow.service, EventRow.seq)
    )
    return Timeline(
        trial=TrialMetadata.model_validate(data),
        trajectory_schema_version=version if isinstance(version, str) else None,
        steps=[Step.model_validate(step) for step in steps],
        events=[WorldEvent.model_validate(event) for event in events],
    )


def query_router(engine: Engine) -> APIRouter:
    router = APIRouter()

    @router.get("/trials")
    def trials(
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> TrialPage:
        with Session(engine) as session:
            return list_trials(session, offset, limit)

    @router.get("/trials/{trial_id}")
    def trial(trial_id: UUID) -> TrialMetadata:
        with Session(engine) as session:
            return TrialMetadata.model_validate(trial_data(session, trial_id))

    @router.get("/trials/{trial_id}/timeline")
    def timeline(trial_id: UUID) -> Timeline:
        with Session(engine) as session:
            return read_timeline(session, trial_id)

    return router
