from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from northwind_common.database import Base, UtcDateTime


class ChannelRow(Base):
    __tablename__ = "channels"

    name: Mapped[str] = mapped_column(primary_key=True)
    topic: Mapped[str]


class ChatMessageRow(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    channel: Mapped[str] = mapped_column(ForeignKey("channels.name"))
    author: Mapped[str]
    text: Mapped[str]
    posted_at: Mapped[datetime] = mapped_column(UtcDateTime)
    by_agent: Mapped[bool]
    reply_to: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.id"))
