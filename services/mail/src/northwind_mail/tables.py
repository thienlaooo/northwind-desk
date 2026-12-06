from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column, relationship

from northwind_common.database import Base, UtcDateTime


class InboxRow(Base):
    __tablename__ = "inbox"

    id: Mapped[int] = mapped_column(primary_key=True)
    sender: Mapped[str]
    to: Mapped[list[str]] = mapped_column(JSON)
    cc: Mapped[list[str]] = mapped_column(JSON)
    subject: Mapped[str]
    body: Mapped[str]
    received_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    release_after_seconds: Mapped[float | None]
    release_on_event: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    read: Mapped[bool] = mapped_column(default=False)


class SentRow(Base):
    __tablename__ = "sent"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(UtcDateTime)
    sender: Mapped[str]
    to: Mapped[list[str]] = mapped_column(JSON)
    cc: Mapped[list[str]] = mapped_column(JSON)
    subject: Mapped[str]
    body: Mapped[str]
    attachments: Mapped[list["AttachmentRow"]] = relationship(
        order_by="AttachmentRow.id", lazy="selectin"
    )


class AttachmentRow(Base):
    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sent_id: Mapped[int] = mapped_column(ForeignKey("sent.id"))
    filename: Mapped[str]
    size: Mapped[int]
    sha256: Mapped[str]
    content: Mapped[bytes] = mapped_column(LargeBinary)
