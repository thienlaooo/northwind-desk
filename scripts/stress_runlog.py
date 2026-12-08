import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen
from uuid import UUID

from northwind_runlog.cli import find_jobs, post_trial
from northwind_runlog.harbor import Trial, parse_job
from northwind_runlog.ingestion import IngestRequest
from northwind_runlog.queries import Timeline, TrialPage


def fetch[T: (Timeline, TrialPage)](url: str, model: type[T]) -> T:
    with urlopen(url, timeout=15) as response:
        return model.model_validate_json(response.read())


def verify_timelines(url: str, expected: dict[UUID, Trial]) -> tuple[int, int]:
    observed: list[UUID] = []
    offset: int | None = 0
    while offset is not None:
        page = fetch(f"{url}/trials?limit=100&offset={offset}", TrialPage)
        observed.extend(trial.id for trial in page.trials if trial.id in expected)
        offset = page.next_offset
    if sorted(observed) != sorted(expected):
        raise ValueError("Expected each submitted trial exactly once in the warehouse")
    step_count = event_count = 0
    for trial_id, trial in expected.items():
        timeline = fetch(f"{url}/trials/{trial_id}/timeline", Timeline)
        expected_steps = trial.trajectory.steps if trial.trajectory else []
        expected_events = {(event.service, event.seq): event for event in trial.events}
        events = {(event.service, event.seq): event for event in timeline.events}
        if (
            timeline.steps != expected_steps
            or events != expected_events
            or len(events) != len(timeline.events)
        ):
            raise ValueError(f"{trial_id}: stored timeline differs from the source trial")
        step_count += len(timeline.steps)
        event_count += len(timeline.events)
    return step_count, event_count


def stress(
    url: str, key: str, submissions: list[IngestRequest], workers: int, repeats: int
) -> bool:
    def send(submission: IngestRequest) -> tuple[bool | None, float, str | None]:
        start = perf_counter()
        try:
            result = post_trial(url, key, submission)
        except (ValueError, OSError) as error:
            return None, perf_counter() - start, str(error)
        return result.inserted, perf_counter() - start, None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(send, (item for _ in range(repeats) for item in submissions)))
    expected = {request.trial.id: request.trial for request in submissions}
    errors = [error for _, _, error in results if error]
    latencies = sorted(elapsed for _, elapsed, _ in results)
    print(
        json.dumps(
            {
                "workers": workers,
                "requests": len(results),
                "inserted": sum(inserted is True for inserted, _, _ in results),
                "duplicates": sum(inserted is False for inserted, _, _ in results),
                "errors": len(errors),
                "p95_ms": round(latencies[ceil(len(latencies) * 0.95) - 1] * 1000, 2),
            }
        ),
        flush=True,
    )
    if errors:
        print(errors[0], file=sys.stderr)
        return False
    steps, events = verify_timelines(url, expected)
    print(f"Verified {len(expected)} unique trials, {steps} agent steps, {events} service events")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check concurrent retry safety on saved Harbor runs."
    )
    parser.add_argument("jobs_dir", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8010")
    parser.add_argument("--workers", type=int, action="append", help="repeat for several levels")
    parser.add_argument(
        "--repeats", type=int, default=100, help="submissions per trial at each level"
    )
    args = parser.parse_args()
    workers = args.workers or [8, 32]
    if min(workers) < 1 or args.repeats < 1:
        parser.error("worker counts and repetitions must be positive")
    key = os.environ.get("RUNLOG_API_KEY")
    if not key:
        parser.error("set RUNLOG_API_KEY")
    try:
        jobs = [parse_job(path) for path in find_jobs(args.jobs_dir)]
        submissions = [IngestRequest(job=job, trial=trial) for job in jobs for trial in job.trials]
        if not submissions:
            raise ValueError(f"No saved trials in {args.jobs_dir}")
        url = args.url.rstrip("/")
        for count in workers:
            if not stress(url, key, submissions, count, args.repeats):
                return 1
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
