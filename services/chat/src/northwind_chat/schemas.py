from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class Channel(BaseModel):
    name: str
    topic: str


class ChatMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    channel: str
    author: str
    text: str
    posted_at: datetime


class PostRequest(BaseModel):
    text: Annotated[str, Field(min_length=1, max_length=4000)]


class AdminChatMessage(ChatMessage):
    by_agent: bool
    visible: bool
    reply_to: int | None
