import argparse
import urllib.parse
from collections.abc import Sequence
from typing import Any

from northwind_cli.formatting import clock_time, table
from northwind_cli.runner import Command, build_cli, run_cli, without_args
from northwind_cli.service_client import ServiceClient

CHAT_URL_VARIABLE = "NW_CHAT_URL"
DEFAULT_CHAT_URL = "http://localhost:8003"

DESCRIPTION = """\
Read and post messages in Northwind Capital's team chat channels.

Colleagues may answer after a short while; read the channel again to see replies."""

EPILOG = """\
examples:
  chat channels                        list channels and their topics
  chat read trading                    show messages in #trading (the # is optional)
  chat post trading "Rebalance done: technology now 19.8%"

Run `chat COMMAND --help` for details on one command."""


def channel_path(channel: str) -> str:
    return f"/channels/{urllib.parse.quote(channel.strip().lstrip('#'), safe='')}/messages"


def show_channels(chat: ServiceClient) -> tuple[Any, str]:
    channels = chat.get("/channels")
    rows = [[f"#{item['name']}", item["topic"]] for item in channels]
    return channels, table(["CHANNEL", "TOPIC"], rows, set())


def read_channel(chat: ServiceClient, args: argparse.Namespace) -> tuple[Any, str]:
    messages = chat.get(channel_path(args.channel))
    name = args.channel.strip().lstrip("#").lower()
    if not messages:
        return messages, f"No messages in #{name}."
    lines = [
        f"[{clock_time(item['posted_at'])}] {item['author']}: {item['text']}" for item in messages
    ]
    return messages, "\n".join(lines)


def post_message(chat: ServiceClient, args: argparse.Namespace) -> tuple[Any, str]:
    posted = chat.post(channel_path(args.channel), {"text": args.text})
    return posted, f"Posted to #{posted['channel']} at {clock_time(posted['posted_at'])}."


COMMANDS: dict[str, Command] = {
    "channels": without_args(show_channels),
    "read": read_channel,
    "post": post_message,
}


def build_parser() -> argparse.ArgumentParser:
    parser, add = build_cli("chat", DESCRIPTION, EPILOG)
    add("channels", "List channels and their topics.", "Channel names work with or without #.")
    read = add("read", "Show the messages in a channel.", "Example: chat read trading")
    read.add_argument("channel", help="channel name, e.g. trading or #trading")
    post = add(
        "post",
        "Post a message to a channel.",
        'Example: chat post trading "Rebalance done"\nQuote the text if it contains spaces.',
    )
    post.add_argument("channel", help="channel name, e.g. trading or #trading")
    post.add_argument("text", help="message text")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    return run_cli(build_parser(), COMMANDS, "chat", CHAT_URL_VARIABLE, DEFAULT_CHAT_URL, argv)
