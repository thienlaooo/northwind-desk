from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, Connection, Engine, Table, event, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column

from northwind_common.clock import Clock
from northwind_common.database import Base, UtcDateTime


class EventRow(Base):
    __tablename__ = "events"

    seq: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(UtcDateTime)
    service: Mapped[str]
    endpoint: Mapped[str]
    args: Mapped[dict[str, Any]] = mapped_column(JSON)
    result: Mapped[Any] = mapped_column(JSON)
    status: Mapped[int]


@event.listens_for(EventRow.__table__, "after_create")
def block_event_changes(_: Table, connection: Connection, **__: Any) -> None:
    if connection.dialect.name != "sqlite":
        return
    for operation in ("UPDATE", "DELETE"):
        connection.execute(
            text(
                f"CREATE TRIGGER events_block_{operation.lower()} BEFORE {operation} ON events "
                "BEGIN SELECT RAISE(ABORT, 'events are append-only'); END"
            )
        )


class AuditEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    ts: datetime
    service: str
    endpoint: str
    args: dict[str, Any]
    result: Any
    status: int


class AuditLog:
    def __init__(self, engine: Engine, service: str, clock: Clock) -> None:
        self._engine = engine
        self._service = service
        self._clock = clock

    def record(self, endpoint: str, args: dict[str, Any], result: Any, status: int) -> AuditEvent:
        row = EventRow(
            ts=self._clock.now(),
            service=self._service,
            endpoint=endpoint,
            args=args,
            result=result,
            status=status,
        )
        with Session(self._engine, expire_on_commit=False) as session:
            session.add(row)
            session.commit()
        return AuditEvent.model_validate(row)

    def events(self, after_seq: int = 0) -> list[AuditEvent]:
        query = select(EventRow).where(EventRow.seq > after_seq).order_by(EventRow.seq)
        with Session(self._engine) as session:
            return [AuditEvent.model_validate(row) for row in session.scalars(query)]
