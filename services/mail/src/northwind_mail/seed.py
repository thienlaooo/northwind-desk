from collections import Counter
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator

Address = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]


class EventTrigger(BaseModel):
    service: str
    endpoint: str
    status: int = 200
    occurrence: int = Field(default=1, ge=1)


class SeedMessage(BaseModel):
    id: int = Field(ge=1)
    sender: Address
    to: list[Address] = Field(min_length=1)
    cc: list[Address] = []
    subject: str
    body: str
    received_at: AwareDatetime | None = None
    release_after_seconds: float | None = Field(default=None, ge=0)
    release_on_event: EventTrigger | None = None

    @model_validator(mode="after")
    def exactly_one_delivery_rule(self) -> Self:
        rules = [self.received_at, self.release_after_seconds, self.release_on_event]
        if sum(rule is not None for rule in rules) != 1:
            raise ValueError(
                f"message {self.id} needs exactly one of received_at, "
                "release_after_seconds, release_on_event"
            )
        return self


class MailSeed(BaseModel):
    mailbox: Address
    messages: list[SeedMessage]

    @model_validator(mode="after")
    def message_ids_are_unique(self) -> Self:
        repeated = sorted(i for i, n in Counter(m.id for m in self.messages).items() if n > 1)
        if repeated:
            raise ValueError(f"duplicate message ids: {', '.join(map(str, repeated))}")
        return self
