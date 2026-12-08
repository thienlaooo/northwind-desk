import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from northwind_runlog.harbor import parse_job
from northwind_runlog.ingestion import IngestRequest, IngestResult


def find_jobs(directory: Path) -> list[Path]:
    if (directory / "config.json").is_file():
        return [directory]
    return sorted(path.parent for path in directory.glob("*/config.json"))


def post_trial(api_url: str, key: str, submission: IngestRequest) -> IngestResult:
    request = Request(
        api_url.rstrip("/") + "/ingest/trials",
        data=submission.model_dump_json().encode(),
        headers={"Content-Type": "application/json", "X-API-Key": key},
    )
    try:
        with urlopen(request, timeout=15) as response:
            return IngestResult.model_validate_json(response.read())
    except HTTPError as error:
        raise ValueError(f"{submission.trial.name}: ingest returned HTTP {error.code}") from None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runlog")
    subcommands = parser.add_subparsers(required=True)
    push = subcommands.add_parser("push", help="Import a Harbor job or a folder of jobs.")
    push.add_argument("jobs_dir", type=Path)
    push.add_argument("--url", default="http://127.0.0.1:8010")
    args = parser.parse_args(argv)
    key = os.environ.get("RUNLOG_API_KEY")
    if not key:
        parser.error("set RUNLOG_API_KEY before importing runs")
    try:
        jobs = find_jobs(args.jobs_dir)
        if not jobs:
            raise ValueError(f"No Harbor job folders found in {args.jobs_dir}")
        for path in jobs:
            job = parse_job(path)
            for trial in job.trials:
                result = post_trial(args.url, key, IngestRequest(job=job, trial=trial))
                action = "inserted" if result.inserted else "already present"
                print(f"{job.name}/{trial.name} {result.trial_id} {action}")
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0
