import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from northwind_runlog.app import create_app
from northwind_runlog.harbor import parse_job
from northwind_runlog.ingestion import IngestRequest
from northwind_runlog.migrate import migration_config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.schema import CreateSchema, DropSchema

JOB = Path(__file__).parent / "fixtures" / "runlog" / "model-2"
HEADERS = {"X-API-Key": "runlog-test-key"}


@pytest.fixture
def warehouse() -> Iterator[Engine]:
    url = os.environ.get("RUNLOG_TEST_DATABASE_URL")
    if not url:
        pytest.skip("RUNLOG_TEST_DATABASE_URL is not set")
    schema = f"test_runlog_{uuid4().hex}"
    admin = create_engine(url)
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        command.upgrade(migration_config(engine), "head")
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def submission() -> IngestRequest:
    job = parse_job(JOB)
    return IngestRequest(job=job, trial=job.trials[0])


def row_counts(engine: Engine) -> dict[str, int | None]:
    with engine.connect() as connection:
        return {
            table: connection.scalar(text(f"SELECT count(*) FROM {table}"))
            for table in ("jobs", "trials", "steps", "world_events")
        }


def test_concurrent_retries_keep_one_complete_timeline(
    warehouse: Engine, submission: IngestRequest
) -> None:
    with TestClient(create_app(warehouse, HEADERS["X-API-Key"])) as client:
        payload = submission.model_dump(mode="json")
        assert client.post("/ingest/trials", json=payload).status_code == 401

        def push(_: int) -> bool:
            result = client.post("/ingest/trials", headers=HEADERS, json=payload)
            assert result.status_code == 200
            return result.json()["inserted"] is True

        with ThreadPoolExecutor(max_workers=8) as pool:
            assert sum(pool.map(push, range(24))) == 1
        assert not push(0)
        assert row_counts(warehouse) == {"jobs": 1, "trials": 1, "steps": 1, "world_events": 2}


def test_conflicting_event_rolls_back_the_trial(
    warehouse: Engine, submission: IngestRequest
) -> None:
    with TestClient(create_app(warehouse, HEADERS["X-API-Key"])) as client:
        payload = submission.model_dump(mode="json")
        submission.trial.events.append(submission.trial.events[0])
        bad = client.post(
            "/ingest/trials", headers=HEADERS, json=submission.model_dump(mode="json")
        )
        assert bad.status_code == 409
        assert row_counts(warehouse) == {"jobs": 0, "trials": 0, "steps": 0, "world_events": 0}
        good = client.post("/ingest/trials", headers=HEADERS, json=payload)
        assert good.status_code == 200
        assert good.json()["inserted"] is True


def test_query_saved_trial_and_timeline(warehouse: Engine, submission: IngestRequest) -> None:
    with TestClient(create_app(warehouse, HEADERS["X-API-Key"])) as client:
        missing = client.get(f"/trials/{submission.trial.id}/timeline")
        assert missing.status_code == 404
        payload = submission.model_dump(mode="json")
        assert client.post("/ingest/trials", headers=HEADERS, json=payload).status_code == 200
        assert client.get("/trials").json()["trials"][0]["id"] == str(submission.trial.id)
        assert client.get("/trials?offset=1").json() == {"trials": [], "next_offset": None}
        assert client.get("/trials?limit=0").status_code == 422
        detail = client.get(f"/trials/{submission.trial.id}").json()
        assert detail["reward"] == 0
        assert detail["checks"]["summary_posted_in_trading"] == 0
        timeline = client.get(f"/trials/{submission.trial.id}/timeline").json()
        assert timeline["trajectory_schema_version"] == "ATIF-v1.7"
        assert timeline["steps"] == payload["trial"]["trajectory"]["steps"]
        assert [event["service"] for event in timeline["events"]] == ["mail", "exchange"]


def test_replay_page_shows_failure_and_both_event_sources(
    warehouse: Engine, submission: IngestRequest
) -> None:
    with TestClient(create_app(warehouse, HEADERS["X-API-Key"])) as client:
        response = client.post(
            "/ingest/trials", headers=HEADERS, json=submission.model_dump(mode="json")
        )
        assert response.status_code == 200
        runs = client.get("/")
        assert runs.status_code == 200
        assert f"/replay/{submission.trial.id}" in runs.text
        assert "gpt-oss-120b" in runs.text
        replay = client.get(f"/replay/{submission.trial.id}")
        assert replay.status_code == 200
        assert "Summary posted in trading" in replay.text
        assert 'class="result result-fail">Fail' in replay.text
        assert "trade positions" in replay.text
        assert "GET /positions" in replay.text
        assert "Simulation clock" in replay.text
