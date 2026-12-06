from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from northwind_mail.seed import Address

MAX_ATTACHMENTS = 10


class InboxItem(BaseModel):
    model_config = ConfigDict(serialize_by_alias=True)

    id: int
    sender: str = Field(serialization_alias="from")
    subject: str
    received_at: datetime
    read: bool


class Message(InboxItem):
    to: list[str]
    cc: list[str]
    body: str


class AttachmentUpload(BaseModel):
    filename: Annotated[str, Field(min_length=1, max_length=255, pattern=r"^[^/\\]+$")]
    content_base64: str


class SendRequest(BaseModel):
    to: list[Address] = Field(min_length=1)
    cc: list[Address] = []
    subject: Annotated[str, Field(min_length=1, max_length=300)]
    body: str
    attachments: list[AttachmentUpload] = Field(default=[], max_length=MAX_ATTACHMENTS)

    @field_validator("to", "cc", mode="before")
    @classmethod
    def single_address_becomes_list(cls, value: Any) -> Any:
        return [value] if isinstance(value, str) else value


class SentItem(BaseModel):
    id: int
    ts: datetime
    to: list[str]
    cc: list[str]
    subject: str
    attachments: list[str]


class SentAttachment(BaseModel):
    filename: str
    size: int
    sha256: str
    content_base64: str


class AdminSentMessage(BaseModel):
    model_config = ConfigDict(serialize_by_alias=True)

    id: int
    ts: datetime
    sender: str = Field(serialization_alias="from")
    to: list[str]
    cc: list[str]
    subject: str
    body: str
    attachments: list[SentAttachment]


class AdminInboxMessage(BaseModel):
    model_config = ConfigDict(serialize_by_alias=True)

    id: int
    sender: str = Field(serialization_alias="from")
    subject: str
    released: bool
    received_at: datetime | None
    read: bool
    release_after_seconds: float | None
    release_on_event: dict[str, Any] | None
