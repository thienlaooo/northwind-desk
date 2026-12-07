import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
REQUIRED_IMAGES = ("exchange", "mail", "chat", "main")


@dataclass(frozen=True)
class TrialOutcome:
    task: str
    rewards: dict[str, float]
    exception: str | None

    @property
    def reward(self) -> float | None:
        return self.rewards.get("reward")


@dataclass(frozen=True)
class Finding:
    check: str
    task: str
    problem: str


def read_job(job_dir: Path) -> dict[str, TrialOutcome]:
    outcomes = {}
    for result_path in sorted(job_dir.glob("*/result.json")):
        result: dict[str, Any] = json.loads(result_path.read_text())
        task = str(result["task_name"]).split("/")[-1]
        verifier = result.get("verifier_result") or {}
        exception = result.get("exception_info") or {}
        outcomes[task] = TrialOutcome(
            task=task,
            rewards={k: float(v) for k, v in (verifier.get("rewards") or {}).items()},
            exception=exception.get("exception_type"),
        )
    return outcomes


def expect_reward(
    check: str, tasks: Sequence[str], outcomes: Mapping[str, TrialOutcome], expected: float
) -> list[Finding]:
    findings = []
    for task in tasks:
        outcome = outcomes.get(task)
        if outcome is None:
            findings.append(Finding(check, task, "no trial result"))
        elif outcome.exception is not None:
            findings.append(Finding(check, task, f"trial raised {outcome.exception}"))
        elif outcome.reward != expected:
            findings.append(
                Finding(check, task, f"reward {outcome.reward} != {expected}: {outcome.rewards}")
            )
    return findings


def expect_repeatable(
    tasks: Sequence[str], first: Mapping[str, TrialOutcome], second: Mapping[str, TrialOutcome]
) -> list[Finding]:
    findings = []
    for task in tasks:
        a, b = first.get(task), second.get(task)
        if a is None or b is None:
            findings.append(Finding("repeatability", task, "missing a trial result"))
        elif a.rewards != b.rewards:
            findings.append(
                Finding("repeatability", task, f"checks differ: {a.rewards} vs {b.rewards}")
            )
    return findings


def run_job(dataset: Path, jobs_dir: Path, name: str, agent: str, concurrency: int) -> Path:
    command = [
        "harbor",
        "run",
        "-p",
        str(dataset),
        "-a",
        agent,
        "-n",
        str(concurrency),
        "-o",
        str(jobs_dir),
        "--job-name",
        name,
    ]
    print(f"$ {' '.join(command)}", flush=True)
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return jobs_dir / name


def with_cheat(dataset: Path, cheat: Path, workdir: Path) -> Path:
    copy = workdir / cheat.stem
    shutil.copytree(dataset, copy)
    for task in copy.iterdir():
        solution = task / "solution"
        shutil.rmtree(solution)
        solution.mkdir()
        target = solution / "solve.sh"
        shutil.copy2(cheat, target)
        target.chmod(0o755)
    return copy


def missing_images() -> list[str]:
    return [
        image
        for image in REQUIRED_IMAGES
        if subprocess.run(
            ["docker", "image", "inspect", f"northwind/{image}:latest"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
    ]


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Oracle, do-nothing, cheat and repeat checks.")
    parser.add_argument("--task-type", default="rebalance")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--start-seed", type=int, default=1)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--dataset", type=Path, default=REPO / "tasks" / "generated" / "quality")
    parser.add_argument("--jobs-dir", type=Path, default=REPO / "jobs" / "quality")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    absent = missing_images()
    if absent:
        print(f"missing images: {', '.join(absent)}; run `make images` first", file=sys.stderr)
        return 2
    dataset = args.dataset / args.task_type
    subprocess.run(
        [
            sys.executable,
            "-m",
            "generator",
            args.task_type,
            "--seed",
            str(args.start_seed),
            "--count",
            str(args.count),
            "--out",
            str(dataset),
            "--force",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    tasks = sorted(path.name for path in dataset.iterdir())
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    prefix = f"{stamp}-{args.task_type}"

    def job(name: str, path: Path, agent: str) -> dict[str, TrialOutcome]:
        return read_job(run_job(path, args.jobs_dir, f"{prefix}-{name}", agent, args.concurrency))

    oracle = job("oracle", dataset, "oracle")
    oracle_again = job("oracle-repeat", dataset, "oracle")
    nop = job("nop", dataset, "nop")
    findings = [
        *expect_reward("oracle", tasks, oracle, 1.0),
        *expect_reward("oracle-repeat", tasks, oracle_again, 1.0),
        *expect_repeatable(tasks, oracle, oracle_again),
        *expect_reward("do-nothing", tasks, nop, 0.0),
    ]
    cheats = sorted((REPO / "cheats" / args.task_type).glob("*.sh"))
    with tempfile.TemporaryDirectory() as workdir:
        for cheat in cheats:
            outcomes = job(
                f"cheat-{cheat.stem}", with_cheat(dataset, cheat, Path(workdir)), "oracle"
            )
            findings += expect_reward(f"cheat:{cheat.stem}", tasks, outcomes, 0.0)

    checks = ["oracle", "oracle-repeat", "repeatability", "do-nothing"]
    checks += [f"cheat:{cheat.stem}" for cheat in cheats]
    last_seed = args.start_seed + args.count - 1
    print(f"\n{args.task_type}: {len(tasks)} tasks (seeds {args.start_seed}..{last_seed})")
    for check in checks:
        failed = [finding for finding in findings if finding.check == check]
        print(f"  {check:<28} {len(tasks) - len(failed):>3}/{len(tasks)} ok")
    for finding in findings:
        print(f"  FAIL {finding.check} {finding.task}: {finding.problem}")
    summary = {
        "task_type": args.task_type,
        "tasks": tasks,
        "checks": checks,
        "findings": [finding.__dict__ for finding in findings],
        "jobs": sorted(str(path) for path in args.jobs_dir.glob(f"{prefix}-*")),
    }
    summary_path = args.jobs_dir / f"{prefix}-summary.json"
    summary_path.write_text(json.dumps(summary, indent=2))
    print(f"summary: {summary_path}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
