from typing import Any

import pytest
from northwind_grader.communication_checks import (
    agent_posts,
    assert_agent_posted_in,
    assert_email_sent_to,
    emails_to,
)

SENT: list[dict[str, Any]] = [
    {"to": ["Client@Halvorsen.Example"], "cc": [], "subject": "Done"},
    {"to": ["ops@northwind.example"], "cc": ["ingrid@northwind.example"], "subject": "FYI"},
]

MESSAGES: list[dict[str, Any]] = [
    {"channel": "trading", "author": "ingrid", "text": "Morning", "by_agent": False},
    {"channel": "trading", "author": "analyst", "text": "   ", "by_agent": True},
    {"channel": "compliance", "author": "analyst", "text": "limit?", "by_agent": True},
]


def test_emails_to_matches_to_and_cc_case_insensitively() -> None:
    assert [m["subject"] for m in emails_to(SENT, "client@halvorsen.example")] == ["Done"]
    assert [m["subject"] for m in emails_to(SENT, " INGRID@northwind.example")] == ["FYI"]


def test_assert_email_sent_to_lists_actual_recipients_on_failure() -> None:
    assert_email_sent_to(SENT, "client@halvorsen.example")
    with pytest.raises(AssertionError, match="no email was sent to x@y.example; recipients were"):
        assert_email_sent_to(SENT, "x@y.example")
    with pytest.raises(AssertionError, match="recipients were: none"):
        assert_email_sent_to([], "x@y.example")


def test_blank_agent_posts_and_colleague_messages_do_not_count() -> None:
    assert agent_posts(MESSAGES, "#Trading") == []
    assert len(agent_posts(MESSAGES, "compliance")) == 1
    with pytest.raises(AssertionError, match="the agent posted nothing in #trading"):
        assert_agent_posted_in(MESSAGES, "#trading")
    assert_agent_posted_in(MESSAGES, "compliance")
