import argparse
from collections.abc import Sequence
from pathlib import Path

from generator.rebalance import RebalanceKnobs, render

TASK_TYPES = ("rebalance",)


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m generator",
        description="Generate deterministic Harbor task folders from a seed.",
    )
    parser.add_argument("task_type", choices=TASK_TYPES)
    parser.add_argument("--seed", type=int, required=True, help="first seed to generate")
    parser.add_argument("--count", type=int, default=1, help="number of consecutive seeds")
    parser.add_argument("--out", type=Path, required=True, help="directory to write tasks into")
    parser.add_argument("--force", action="store_true", help="replace existing task folders")
    parser.add_argument("--tech-instruments", type=int, default=4)
    parser.add_argument("--other-instruments", type=int, default=3)
    parser.add_argument("--distractors", type=int, default=1)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    knobs = RebalanceKnobs(args.tech_instruments, args.other_instruments, args.distractors)
    for seed in range(args.seed, args.seed + args.count):
        directory = args.out / f"{args.task_type}-{seed:04d}"
        render(seed, knobs).write(directory, args.force)
        print(directory)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
