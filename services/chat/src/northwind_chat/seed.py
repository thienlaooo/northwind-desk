import re
from collections import Counter
from typing import Annotated, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


def normalize_channel_name(value: object) -> object:
    return value.strip().lstrip("#").lower() if isinstance(value, str) else value


ChannelName = Annotated[
    str,
    BeforeValidator(normalize_channel_name),
    StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]*$"),
]


class SeedChannel(BaseModel):
    name: ChannelName
    topic: str = ""


class SeedMessage(BaseModel):
    channel: ChannelName
    author: str
    text: str
    posted_at: AwareDatetime


class ReplyRule(BaseModel):
    channel: ChannelName
    match_regex: str
    reply: str
    author: str
    delay_seconds: float = Field(default=0, ge=0)

    @field_validator("match_regex")
    @classmethod
    def regex_compiles(cls, pattern: str) -> str:
        try:
            re.compile(pattern)
        except re.error as error:
            raise ValueError(f"invalid regex {pattern!r}: {error}") from error
        return pattern


class ChatSeed(BaseModel):
    user: str
    channels: list[SeedChannel] = Field(min_length=1)
    messages: list[SeedMessage] = []
    rules: list[ReplyRule] = []

    @model_validator(mode="after")
    def channels_exist(self) -> Self:
        names = [channel.name for channel in self.channels]
        repeated = sorted(name for name, count in Counter(names).items() if count > 1)
        if repeated:
            raise ValueError(f"duplicate channels: {', '.join(repeated)}")
        referenced = {m.channel for m in self.messages} | {r.channel for r in self.rules}
        unknown = sorted(referenced - set(names))
        if unknown:
            raise ValueError(f"unknown channels referenced: {', '.join(unknown)}")
        return self
