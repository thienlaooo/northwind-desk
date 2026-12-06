from collections.abc import Iterable, Mapping
from typing import Any


def normalized(address: str) -> str:
    return address.strip().lower()


def emails_to(sent: Iterable[Mapping[str, Any]], address: str) -> list[Mapping[str, Any]]:
    target = normalized(address)
    return [
        message
        for message in sent
        if target in {normalized(a) for a in [*message["to"], *message["cc"]]}
    ]


def assert_email_sent_to(sent: Iterable[Mapping[str, Any]], address: str) -> None:
    messages = list(sent)
    recipients = sorted({normalized(a) for m in messages for a in [*m["to"], *m["cc"]]})
    assert emails_to(messages, address), (
        f"no email was sent to {address}; recipients were: {', '.join(recipients) or 'none'}"
    )


def agent_posts(messages: Iterable[Mapping[str, Any]], channel: str) -> list[Mapping[str, Any]]:
    name = channel.strip().lstrip("#").lower()
    return [
        message
        for message in messages
        if message["by_agent"] and message["channel"] == name and str(message["text"]).strip()
    ]


def assert_agent_posted_in(messages: Iterable[Mapping[str, Any]], channel: str) -> None:
    posts = agent_posts(messages, channel)
    assert posts, f"the agent posted nothing in #{channel.strip().lstrip('#').lower()}"
