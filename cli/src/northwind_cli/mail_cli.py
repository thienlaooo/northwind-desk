import argparse
import base64
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from northwind_cli.formatting import date_time, table
from northwind_cli.runner import Command, UsageProblem, build_cli, run_cli, without_args
from northwind_cli.service_client import ServiceClient

MAIL_URL_VARIABLE = "NW_MAIL_URL"
DEFAULT_MAIL_URL = "http://localhost:8002"
ATTACHMENT_ROOTS_VARIABLE = "NW_ATTACHMENT_ROOTS"
DEFAULT_ATTACHMENT_ROOTS = "/data_room:/workspace"

DESCRIPTION = """\
Read and send email from your Northwind Capital mailbox.

New messages can arrive while you work; run `mail inbox` again to check."""

EPILOG = """\
examples:
  mail inbox                                   list received messages (* = unread)
  mail read 3                                  show message 3 in full and mark it read
  mail send --to client@acme.example --subject "Done" --body "All set."
  mail send --to a@x.example --cc b@x.example --subject "Report" \\
            --body-file /workspace/report.txt --attach /workspace/positions.csv
  mail sent                                    list messages you have sent

Run `mail COMMAND --help` for details on one command."""


def show_inbox(mail: ServiceClient) -> tuple[Any, str]:
    inbox = mail.get("/inbox")
    if not inbox:
        return inbox, "Inbox is empty."
    rows = [
        [
            "" if item["read"] else "*",
            str(item["id"]),
            date_time(item["received_at"]),
            item["from"],
            item["subject"],
        ]
        for item in inbox
    ]
    return inbox, table(["NEW", "ID", "RECEIVED", "FROM", "SUBJECT"], rows, {1})


def read_message(mail: ServiceClient, args: argparse.Namespace) -> tuple[Any, str]:
    message = mail.get(f"/messages/{args.id}")
    headers = [
        f"From: {message['from']}",
        f"To: {', '.join(message['to'])}",
        *([f"Cc: {', '.join(message['cc'])}"] if message["cc"] else []),
        f"Date: {date_time(message['received_at'])} UTC",
        f"Subject: {message['subject']}",
    ]
    return message, "\n".join([*headers, "", message["body"]])


def attachment_roots() -> list[Path]:
    value = os.environ.get(ATTACHMENT_ROOTS_VARIABLE, DEFAULT_ATTACHMENT_ROOTS)
    return [Path(root).resolve() for root in value.split(":") if root]


def read_attachment(path_text: str) -> dict[str, str]:
    path = Path(path_text).resolve()
    roots = attachment_roots()
    if not any(path.is_relative_to(root) for root in roots):
        allowed = ", ".join(str(root) for root in roots)
        raise UsageProblem(f"attachment {path_text} must be a file under {allowed}")
    if not path.is_file():
        raise UsageProblem(f"attachment {path_text} is not a file")
    return {"filename": path.name, "content_base64": base64.b64encode(path.read_bytes()).decode()}


def message_body(args: argparse.Namespace) -> str:
    if args.body_file is None:
        body: str = args.body
        return body
    try:
        return Path(args.body_file).read_text()
    except OSError as error:
        raise UsageProblem(f"cannot read --body-file {args.body_file}: {error}") from error


def send_message(mail: ServiceClient, args: argparse.Namespace) -> tuple[Any, str]:
    payload = {
        "to": args.to,
        "cc": args.cc,
        "subject": args.subject,
        "body": message_body(args),
        "attachments": [read_attachment(path) for path in args.attach],
    }
    sent = mail.post("/send", payload)
    recipients = ", ".join(sent["to"] + sent["cc"])
    files = f" with {len(sent['attachments'])} attachment(s)" if sent["attachments"] else ""
    return sent, f"Sent message {sent['id']} to {recipients}{files}."


def show_sent(mail: ServiceClient) -> tuple[Any, str]:
    sent = mail.get("/sent")
    if not sent:
        return sent, "No sent messages."
    rows = [
        [
            str(item["id"]),
            date_time(item["ts"]),
            ", ".join(item["to"]),
            item["subject"],
            ", ".join(item["attachments"]),
        ]
        for item in sent
    ]
    return sent, table(["ID", "SENT", "TO", "SUBJECT", "ATTACHMENTS"], rows, {0})


COMMANDS: dict[str, Command] = {
    "inbox": without_args(show_inbox),
    "read": read_message,
    "send": send_message,
    "sent": without_args(show_sent),
}


def build_parser() -> argparse.ArgumentParser:
    parser, add = build_cli("mail", DESCRIPTION, EPILOG)
    add("inbox", "List received messages.", "Unread messages are marked with *.")
    read = add("read", "Show one message in full and mark it read.", "Example: mail read 3")
    read.add_argument("id", type=int, help="message id from `mail inbox`")
    send = add(
        "send",
        "Send an email.",
        "Give the body with --body or --body-file. Attachments must be files under\n"
        "/data_room or /workspace; their content is attached.",
    )
    send.add_argument("--to", action="append", required=True, help="recipient (repeatable)")
    send.add_argument("--cc", action="append", default=[], help="copy recipient (repeatable)")
    send.add_argument("--subject", required=True, help="subject line")
    body = send.add_mutually_exclusive_group(required=True)
    body.add_argument("--body", help="message text")
    body.add_argument("--body-file", help="path of a text file holding the message")
    send.add_argument("--attach", action="append", default=[], help="file to attach (repeatable)")
    add("sent", "List messages you have sent.", "Shows recipients, subject and attachment names.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    return run_cli(build_parser(), COMMANDS, "mail", MAIL_URL_VARIABLE, DEFAULT_MAIL_URL, argv)
