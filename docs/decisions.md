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

## 2026-12-06 · Portfolio weights include cash
- **Decision:** `/exposure` weights are sector market value divided by total value (cash plus all positions); cash gets its own `cash_weight`.
- **Reason:** "tech weight ≤ 20% of the portfolio" in the Rebalance task reads naturally as a share of everything the client owns.
- **Alternatives:** weights over invested value only (excludes cash), which would make selling tech into cash not reduce the denominator.

## 2026-12-06 · Rejected orders are stored and returned as 422
- **Decision:** a failed risk check stores the order with `status=rejected` and its reason, and responds `422 {error: <reason>, detail: "Order N rejected: ..."}`.
- **Reason:** `/orders` shows the agent its own rejections, and the reason code in `error` makes the audit log easy to query.
- **Alternatives:** `200` with `status=rejected` (an agent might miss that it failed).

## 2026-12-06 · Risk check order and first-failure reporting
- **Decision:** checks run unknown symbol → lot size → notional limit → position (sells) → cash (buys); only the first failure is reported. The notional limit applies to sells too.
- **Reason:** deterministic single reason per order; the spec's limit is per order regardless of side.

## 2026-12-06 · Money as Decimal
- **Decision:** prices, cash and costs are `Decimal`, stored as text in SQLite and returned as JSON numbers.
- **Reason:** no float drift in cash or consistency checks; SQLite's NUMERIC would round through floats.

## 2026-12-06 · Symbols normalized to upper case
- **Decision:** `POST /orders` upper-cases and trims `symbol`; the audit log keeps the raw request.
- **Reason:** `trade buy aapx` should work; graders reading the audit log must normalize symbols the same way.

## 2026-12-06 · Consistency checks cash as well as positions
- **Decision:** the exchange stores the seed's initial positions and cash; `/admin/consistency` checks every position equals initial plus signed fills, and cash equals initial cash minus signed fill notionals.
- **Reason:** the spec asks for positions; checking cash too catches a fill bookkept on one side only for no extra cost.

## 2026-12-06 · One Dockerfile for all services
- **Decision:** `services/Dockerfile` builds any service with `--build-arg SERVICE=<name>`: a uv build stage producing `/opt/venv`, then a slim runtime running uvicorn as a non-root user with a built-in `HEALTHCHECK` on `/health`.
- **Reason:** the three services share layout, dependencies and entrypoint; one file keeps them identical.
- **Alternatives:** a Dockerfile per service, as the spec's layout sketch shows.

## 2026-12-06 · Local admin token for compose
- **Decision:** `services/exchange/compose.yaml` defaults `NW_ADMIN_TOKEN_HASH` to the hash of the documented test token `local-admin-token`, overridable from the environment.
- **Reason:** `docker compose up` works with no setup; the token protects nothing outside a local container. Task tokens are generated per task (M4).

## 2026-12-06 · CLI has no third-party dependencies
- **Decision:** `northwind-cli` uses only `argparse`, `urllib` and `json`; text output by default, `--json` for the raw service response.
- **Reason:** it installs into the agent's `main` image with nothing else, and keeps the agent's environment small.
- **Alternatives:** Typer/Click and httpx (nicer code, more packages in `main`).

## 2026-12-06 · CLI exit codes
- **Decision:** `0` success, `1` the service refused the request (e.g. order rejected; reason on stderr), `2` usage error or service unreachable.
- **Reason:** an agent or a reference `solve.sh` can branch on the exit code without parsing text.
