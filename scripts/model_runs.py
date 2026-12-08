import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from generator.rebalance import RebalanceKnobs, render
from northwind_grader.dump_events import SERVICE_URL_VARIABLES


def check_spending_limit(api_key: str | None) -> None:
    if not api_key:
        raise ValueError("Set OPENROUTER_API_KEY in the environment or .env.")
    request = Request(
        "https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {api_key}"}
    )
    try:
        with urlopen(request, timeout=15) as response:
            data = json.load(response)["data"]
    except HTTPError as error:
        raise ValueError(f"OpenRouter key check returned HTTP {error.code}.") from None
    if data.get("limit") is None:
        raise ValueError("Set a spending limit on the OpenRouter key before running trials.")
    if not data.get("limit_remaining") or data["limit_remaining"] <= 0:
        raise ValueError("The OpenRouter key's spending limit is exhausted.")
    print("OpenRouter key has a spending limit and remaining budget.", flush=True)


def report_trial(job: Path) -> str:
    results = sorted(job.glob("*/result.json"))
    if len(results) != 1:
        raise ValueError(f"{job}: expected one trial result, found {len(results)}")
    result: dict[str, Any] = json.loads(results[0].read_text())
    trial = results[0].parent
    if exception := result.get("exception_info"):
        raise ValueError(f"{trial}: Harbor trial raised {exception['exception_type']}")
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    if "reward" not in rewards or len(rewards) == 1:
        raise ValueError(f"{trial}: missing verifier reward or individual checks")

    trajectory = json.loads((trial / "agent" / "trajectory.json").read_text())
    if not trajectory.get("steps"):
        raise ValueError(f"{trial}: trajectory has no steps")
    event_counts = {}
    for service in SERVICE_URL_VARIABLES:
        events = json.loads((trial / "verifier" / "events" / f"{service}.json").read_text())
        if not isinstance(events, list):
            raise ValueError(f"{trial}: invalid {service} event log")
        event_counts[service] = len(events)

    print(f"Trial {trial}", flush=True)
    print(f"  verifier: {json.dumps(rewards, sort_keys=True)}", flush=True)
    print(f"  trajectory: {trajectory['schema_version']}, {len(trajectory['steps'])} steps")
    print(f"  service events: {json.dumps(event_counts, sort_keys=True)}", flush=True)
    return str(result["task_checksum"])


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run two OpenRouter models on one Rebalance seed.")
    parser.add_argument("models", metavar="MODEL", nargs=2, help="OpenRouter IDs, e.g. org/model")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--jobs-dir", type=Path, default=Path("jobs/model-runs"))
    args = parser.parse_args(argv)
    if len(set(args.models)) != 2 or any(
        "/" not in model or model.startswith("openrouter/") for model in args.models
    ):
        parser.error("provide two distinct OpenRouter model IDs without the openrouter/ prefix")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        check_spending_limit(os.environ.get("OPENROUTER_API_KEY"))
        args.jobs_dir.mkdir(parents=True, exist_ok=True)
        task_name = f"rebalance-{args.seed:04d}"
        batch = Path(tempfile.mkdtemp(prefix=f"{task_name}-", dir=args.jobs_dir))
        task = batch / "task" / task_name
        render(args.seed, RebalanceKnobs()).write(task, force=False)
        checksums = set()
        for index, model in enumerate(args.models, start=1):
            job_name = f"model-{index}"
            print(f"Running {model} on {task_name} in {batch / job_name}", flush=True)
            subprocess.run(
                [
                    "harbor",
                    "run",
                    "-p",
                    str(task),
                    "-a",
                    "claude-code",
                    "-m",
                    f"openrouter/{model}",
                    "-n",
                    "1",
                    "-o",
                    str(batch),
                    "--job-name",
                    job_name,
                ],
                check=True,
            )
            checksums.add(report_trial(batch / job_name))
        if len(checksums) != 1:
            raise ValueError(f"{batch}: trials used different task checksums")
        print(f"Both trials completed on task checksum {checksums.pop()}")
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
