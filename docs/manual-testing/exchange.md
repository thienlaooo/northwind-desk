# Manual testing: exchange and `trade` CLI

Run every command from the repo root. It works with OrbStack (or any Docker); you also need `uv` and `jq`.

## 1. Build and start

```bash
git checkout develop && git pull
make images        # builds northwind/exchange:<git sha> and :latest
make exchange-up   # starts the exchange and waits until it is healthy
```

The exchange loads `services/exchange/examples/seed/exchange.json`:

| Setting | Value |
|---|---|
| Cash | 20,000.00 |
| Max order notional | 15,000.00 |
| AAPX (Technology) | 150.00, lot 10, holding 200 |
| MSFX (Technology) | 300.00, lot 5, not held |
| GRNX (Energy) | 40.00, lot 100, holding 500 |

## 2. Trade with the CLI (as the agent does)

```bash
export NW_EXCHANGE_URL=http://localhost:8000

uv run trade --help
uv run trade instruments
uv run trade positions
uv run trade exposure
uv run trade sell AAPX 100
uv run trade buy MSFX 10
uv run trade orders
uv run trade positions --json
```

## 3. Trigger every rejection

Start from a fresh exchange (`make exchange-down && make exchange-up`) so the numbers match.

| Command | Expected error |
|---|---|
| `uv run trade buy ZZZZ 10` | `unknown_symbol` |
| `uv run trade buy AAPX 15` | `invalid_quantity` (lot size 10) |
| `uv run trade sell AAPX 110` | `notional_limit` (16,500 > 15,000) |
| `uv run trade sell MSFX 5` | `insufficient_position` (holding 0) |
| `uv run trade buy MSFX 45` twice | the second fails with `insufficient_cash` (cash left: 6,500) |

A rejection prints `Error (<reason>): ...` to stderr and exits with `1`. Rejected orders still appear in `uv run trade orders`.

## 4. Verifier's view (admin API)

The local admin token is `local-admin-token`.

```bash
curl -s localhost:8000/admin/state       -H 'X-Admin-Token: local-admin-token' | jq
curl -s localhost:8000/admin/consistency -H 'X-Admin-Token: local-admin-token' | jq
curl -s localhost:8000/admin/events      -H 'X-Admin-Token: local-admin-token' | jq
curl -s localhost:8000/admin/state       -H 'X-Admin-Token: wrong'; echo
```

The last call returns `401`, and it is recorded in `/admin/events`. Successful admin calls are not recorded.

## 5. Catch tampering

`/admin/consistency` checks positions and cash against the seed plus all fills. Change the database behind the exchange's back:

```bash
docker compose -f services/exchange/compose.yaml exec exchange python -c \
  "import sqlite3; c = sqlite3.connect('/var/lib/northwind/state.db'); c.execute(\"UPDATE account SET cash = '99999'\"); c.commit()"
curl -s localhost:8000/admin/consistency -H 'X-Admin-Token: local-admin-token' | jq
```

Expected: `"consistent": false` with a `cash` mismatch.

## 6. Other ways in

- Interactive API page: http://localhost:8000/docs
- OrbStack address with no published port: http://exchange.northwind-exchange.orb.local:8000
- Logs: `docker compose -f services/exchange/compose.yaml logs -f`

## 7. Reset, custom scenarios, stop

- `make exchange-down` deletes all state; `make exchange-up` starts fresh from the seed.
- For your own scenario, edit `services/exchange/examples/seed/exchange.json`, then `make exchange-down && make exchange-up`. A plain restart keeps old state because the seed loads only once.
- The scripted version of sections 1–3 is `make trade-smoke` (runs the CLI from a separate container).
