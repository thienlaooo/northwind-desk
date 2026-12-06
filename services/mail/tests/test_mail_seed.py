from typing import Any

import pytest
from pydantic import ValidationError

from northwind_mail.seed import MailSeed


def message(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": 1,
        "sender": "a@northwind.example",
        "to": ["b@northwind.example"],
        "subject": "s",
        "body": "b",
        "received_at": "2026-03-02T09:00:00+00:00",
    }
    data.update(overrides)
    return data


def test_addresses_are_normalized_to_lower_case() -> None:
    seed = MailSeed.model_validate(
        {"mailbox": " Analyst@Northwind.Example ", "messages": [message()]}
    )

    assert seed.mailbox == "analyst@northwind.example"


@pytest.mark.parametrize(
    "rules",
    [
        {"received_at": None},
        {"release_after_seconds": 10},
        {
            "received_at": None,
            "release_after_seconds": 10,
            "release_on_event": {"service": "exchange", "endpoint": "POST /orders"},
        },
    ],
)
def test_message_needs_exactly_one_delivery_rule(rules: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="exactly one of"):
        MailSeed.model_validate({"mailbox": "a@northwind.example", "messages": [message(**rules)]})


def test_duplicate_message_ids_are_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate message ids: 1"):
        MailSeed.model_validate(
            {"mailbox": "a@northwind.example", "messages": [message(), message()]}
        )


def test_invalid_address_is_rejected() -> None:
    with pytest.raises(ValidationError, match="sender"):
        MailSeed.model_validate(
            {"mailbox": "a@northwind.example", "messages": [message(sender="not-an-address")]}
        )
