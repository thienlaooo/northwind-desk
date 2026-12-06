from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from northwind_common.audit import AuditLog
from northwind_common.clock import Clock
from northwind_common.database import open_database

START = datetime(2026, 3, 2, 9, 30, tzinfo=UTC)


class SteppingMonotonic:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> float:
        self.calls += 1
        return float(self.calls)


@pytest.fixture
def engine(tmp_path: Path) -> Engine:
    return open_database(f"sqlite:///{tmp_path / 'state.db'}")


@pytest.fixture
def audit_log(engine: Engine) -> AuditLog:
    return AuditLog(engine, "exchange", Clock(START, SteppingMonotonic()))


def test_records_events_with_increasing_seq_and_clock_time(audit_log: AuditLog) -> None:
    first = audit_log.record("POST /orders", {"symbol": "AAPX"}, {"status": "filled"}, 200)
    second = audit_log.record("GET /positions", {}, [], 200)

    assert (first.seq, second.seq) == (1, 2)
    assert first.ts == START + timedelta(seconds=1)
    assert first.service == "exchange"
    assert audit_log.events() == [first, second]
    assert audit_log.events(after_seq=1) == [second]


@pytest.mark.parametrize("statement", ["UPDATE events SET status = 200", "DELETE FROM events"])
def test_events_cannot_be_changed_or_removed(
    engine: Engine, audit_log: AuditLog, statement: str
) -> None:
    audit_log.record("POST /orders", {}, None, 422)

    with engine.begin() as connection, pytest.raises(DBAPIError, match="append-only"):
        connection.execute(text(statement))

    assert len(audit_log.events()) == 1
