import base64
import binascii
import hashlib
from datetime import datetime

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from northwind_common.clock import Clock
from northwind_common.errors import ServiceError
from northwind_mail.release import EventSource, release_time
from northwind_mail.schemas import (
    AdminInboxMessage,
    AdminSentMessage,
    InboxItem,
    Message,
    SendRequest,
    SentAttachment,
    SentItem,
)
from northwind_mail.seed import EventTrigger, MailSeed
from northwind_mail.tables import AttachmentRow, InboxRow, SentRow

MAX_ATTACHMENT_BYTES = 2_000_000


class Mailbox:
    def __init__(
        self, engine: Engine, clock: Clock, start_time: datetime, events: EventSource
    ) -> None:
        self._engine = engine
        self._clock = clock
        self._start_time = start_time
        self._events = events
        self.address = ""

    def initialize(self, seed: MailSeed) -> None:
        self.address = seed.mailbox
        with Session(self._engine) as session, session.begin():
            if session.scalar(select(InboxRow.id).limit(1)) is not None:
                return
            session.add_all(
                InboxRow(
                    id=message.id,
                    sender=message.sender,
                    to=message.to,
                    cc=message.cc,
                    subject=message.subject,
                    body=message.body,
                    received_at=message.received_at,
                    release_after_seconds=message.release_after_seconds,
                    release_on_event=(
                        None
                        if message.release_on_event is None
                        else message.release_on_event.model_dump()
                    ),
                    read=False,
                )
                for message in seed.messages
            )

    def inbox(self) -> list[InboxItem]:
        with Session(self._engine) as session, session.begin():
            rows = self._released(session)
            return [inbox_item(row) for row in rows]

    def message(self, message_id: int) -> Message:
        with Session(self._engine) as session, session.begin():
            row = next((row for row in self._released(session) if row.id == message_id), None)
            if row is None:
                raise ServiceError(404, "message_not_found", f"No message with id {message_id}")
            row.read = True
            assert row.received_at is not None
            return Message(
                id=row.id,
                sender=row.sender,
                subject=row.subject,
                received_at=row.received_at,
                read=row.read,
                to=row.to,
                cc=row.cc,
                body=row.body,
            )

    def send(self, request: SendRequest) -> SentItem:
        attachments = [
            decode_attachment(item.filename, item.content_base64) for item in request.attachments
        ]
        with Session(self._engine, expire_on_commit=False) as session, session.begin():
            row = SentRow(
                ts=self._clock.now(),
                sender=self.address,
                to=list(request.to),
                cc=list(request.cc),
                subject=request.subject,
                body=request.body,
                attachments=attachments,
            )
            session.add(row)
            session.flush()
            return sent_item(row)

    def sent(self) -> list[SentItem]:
        with Session(self._engine) as session:
            return [sent_item(row) for row in session.scalars(select(SentRow).order_by(SentRow.id))]

    def admin_sent(self) -> list[AdminSentMessage]:
        with Session(self._engine) as session:
            return [
                AdminSentMessage(
                    id=row.id,
                    ts=row.ts,
                    sender=row.sender,
                    to=row.to,
                    cc=row.cc,
                    subject=row.subject,
                    body=row.body,
                    attachments=[
                        SentAttachment(
                            filename=attachment.filename,
                            size=attachment.size,
                            sha256=attachment.sha256,
                            content_base64=base64.b64encode(attachment.content).decode(),
                        )
                        for attachment in row.attachments
                    ],
                )
                for row in session.scalars(select(SentRow).order_by(SentRow.id))
            ]

    def admin_inbox(self) -> list[AdminInboxMessage]:
        with Session(self._engine) as session, session.begin():
            self._released(session)
            return [
                AdminInboxMessage(
                    id=row.id,
                    sender=row.sender,
                    subject=row.subject,
                    released=row.received_at is not None,
                    received_at=row.received_at,
                    read=row.read,
                    release_after_seconds=row.release_after_seconds,
                    release_on_event=row.release_on_event,
                )
                for row in session.scalars(select(InboxRow).order_by(InboxRow.id))
            ]

    def _released(self, session: Session) -> list[InboxRow]:
        rows = list(session.scalars(select(InboxRow)))
        for row in rows:
            if row.received_at is None:
                row.received_at = release_time(
                    None,
                    row.release_after_seconds,
                    None
                    if row.release_on_event is None
                    else EventTrigger.model_validate(row.release_on_event),
                    self._start_time,
                    self._clock.now,
                    self._events,
                )
        released = [row for row in rows if row.received_at is not None]
        return sorted(released, key=lambda row: (row.received_at or self._start_time, row.id))


def inbox_item(row: InboxRow) -> InboxItem:
    assert row.received_at is not None
    return InboxItem(
        id=row.id,
        sender=row.sender,
        subject=row.subject,
        received_at=row.received_at,
        read=row.read,
    )


def sent_item(row: SentRow) -> SentItem:
    return SentItem(
        id=row.id,
        ts=row.ts,
        to=row.to,
        cc=row.cc,
        subject=row.subject,
        attachments=[attachment.filename for attachment in row.attachments],
    )


def decode_attachment(filename: str, content_base64: str) -> AttachmentRow:
    try:
        content = base64.b64decode(content_base64, validate=True)
    except binascii.Error as error:
        raise ServiceError(
            422, "invalid_attachment", f"Attachment {filename} is not valid base64"
        ) from error
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise ServiceError(
            422,
            "attachment_too_large",
            f"Attachment {filename} is {len(content):,} bytes; the limit is "
            f"{MAX_ATTACHMENT_BYTES:,}",
        )
    return AttachmentRow(
        filename=filename,
        size=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        content=content,
    )
