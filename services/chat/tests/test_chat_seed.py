from typing import Any

import pytest
from pydantic import ValidationError

from northwind_chat.seed import ChatSeed


def seed(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {"user": "analyst", "channels": [{"name": "Trading"}]}
    data.update(overrides)
    return data


def test_channel_names_are_normalized() -> None:
    assert ChatSeed.model_validate(seed()).channels[0].name == "trading"


def test_duplicate_channels_are_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate channels: trading"):
        ChatSeed.model_validate(seed(channels=[{"name": "trading"}, {"name": "TRADING"}]))


def test_rules_and_messages_must_use_known_channels() -> None:
    rule = {"channel": "ops", "match_regex": "x", "reply": "y", "author": "bot"}
    with pytest.raises(ValidationError, match="unknown channels referenced: ops"):
        ChatSeed.model_validate(seed(rules=[rule]))


def test_invalid_regex_is_rejected() -> None:
    rule = {"channel": "trading", "match_regex": "(", "reply": "y", "author": "bot"}
    with pytest.raises(ValidationError, match="invalid regex"):
        ChatSeed.model_validate(seed(rules=[rule]))
