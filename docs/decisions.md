# Decision log

## 2026-12-06 · SQLAlchemy 2.0 for service state
- **Decision:** services keep their SQLite state through SQLAlchemy 2.0, not stdlib `sqlite3`.
- **Reason:** same ORM as the run warehouse; sessions are safe with FastAPI's threadpool.
- **Alternatives:** stdlib `sqlite3` with a lock (less code, but hand-rolled thread safety).

## 2026-12-06 · Audit log written by ASGI middleware
- **Decision:** one middleware records every public call (`endpoint` = `METHOD /path`, `args` = query + JSON body, `result` = JSON response, `status`).
- **Reason:** a new route cannot forget to audit itself, and rejected calls (4xx) are captured too.
- **Alternatives:** explicit `audit_log.record` in each handler.

## 2026-12-06 · Admin probes are audited, verifier calls are not
- **Decision:** `/admin/*` calls are recorded only when they fail auth (401/403); `/health` is never recorded.
- **Reason:** the review queue must flag agents probing admin endpoints, while the verifier's own reads would only add noise to the agent's history.
- **Alternatives:** record everything and filter later.

## 2026-12-06 · Append-only enforced in the database
- **Decision:** SQLite triggers abort any `UPDATE` or `DELETE` on `events`, in addition to the code exposing no such operation.
- **Reason:** "never updated or deleted" holds even against future code mistakes.

## 2026-12-06 · Time stored as UTC ISO strings; start time must carry a timezone
- **Decision:** `NW_START_TIME` is rejected without an offset; timestamps are stored as UTC ISO 8601 text.
- **Reason:** SQLite has no timezone-aware type, and a naive start time would make the simulated clock ambiguous.
