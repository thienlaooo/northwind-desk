import argparse
import json
import os
import sys
from collections.abc import Callable, Sequence
from typing import Any

from northwind_cli.service_client import ServiceCallError, ServiceClient, ServiceUnavailable

Command = Callable[[ServiceClient, argparse.Namespace], tuple[Any, str]]
AddCommand = Callable[[str, str, str], argparse.ArgumentParser]


class UsageProblem(Exception):
    pass


def build_cli(
    prog: str, description: str, epilog: str
) -> tuple[argparse.ArgumentParser, AddCommand]:
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument(
        "--json", action="store_true", help="print the raw JSON response instead of text"
    )
    parser = argparse.ArgumentParser(
        prog=prog,
        description=description,
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def add(name: str, summary: str, details: str) -> argparse.ArgumentParser:
        return commands.add_parser(
            name,
            parents=[output],
            help=summary,
            description=f"{summary}\n\n{details}",
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )

    return parser, add


def run_cli(
    parser: argparse.ArgumentParser,
    commands: dict[str, Command],
    service: str,
    url_variable: str,
    default_url: str,
    argv: Sequence[str] | None,
) -> int:
    args = parser.parse_args(argv)
    client = ServiceClient(service, os.environ.get(url_variable, default_url))
    try:
        payload, text = commands[args.command](client, args)
    except ServiceCallError as failure:
        if args.json:
            print(json.dumps(failure.body, indent=2))
        else:
            print(f"Error ({failure.error}): {failure.detail}", file=sys.stderr)
        return 1
    except (ServiceUnavailable, UsageProblem) as failure:
        print(f"Error: {failure}", file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2) if args.json else text)
    return 0


def without_args(command: Callable[[ServiceClient], tuple[Any, str]]) -> Command:
    return lambda client, _: command(client)
