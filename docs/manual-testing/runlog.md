# Test the local run warehouse

Start OrbStack, then build and start PostgreSQL and the FastAPI service.

```bash
export DOCKER_CONTEXT=orbstack
make dev
curl -fsS http://127.0.0.1:8010/health
```

The health endpoint queries PostgreSQL. Compose stores data in the `runlog-db` volume. `docker compose -f runlog/compose.yaml stop` stops the services and preserves the stored runs.

The API container applies Alembic migrations before starting. To test a downgrade, point `python -m northwind_runlog.migrate downgrade` at a disposable database using `RUNLOG_DATABASE_URL`.

## Import saved Harbor runs

Use the API key configured in the Compose environment. The default key is for the loopback-only development stack.

```bash
export RUNLOG_API_KEY=runlog-local-key
uv run --locked runlog push jobs/model-runs/<batch>
uv run --locked runlog push jobs/model-runs/<batch>
```

Replace `<batch>` with the saved batch folder. Each completed attempt reports `inserted` on the first import and `already present` on retry. You can also pass a single Harbor job folder.

## Inspect imported data

`GET /trials` lists imported attempts. Use a trial ID from that response with `GET /trials/{id}` for verifier checks or `GET /trials/{id}/timeline` for the trajectory and audit logs. Agent timestamps follow the Harbor clock and service events follow the simulation clock.

Open `http://127.0.0.1:8010/` for the browser run list. Select a trial to see its verifier checks above the agent and service timelines. Expand an event to see its request and response. For the interview batch, open the GPT-OSS attempt to show the failed trading-summary check next to the trades and confirmation email that succeeded.

## Measure concurrent retries

Start an isolated stack on port 8011 with a new Compose project name so it starts with an empty database. Replace `<batch>` with a saved model-run batch.

```bash
export RUNLOG_API_KEY=runlog-local-key
export RUNLOG_HOST_PORT=8011
docker compose -p northwind-runlog-load -f runlog/compose.yaml up --build --detach --wait
uv run --locked python scripts/stress_runlog.py jobs/model-runs/<batch> --url http://127.0.0.1:8011
```

The script sends 100 requests per trial at each concurrency level. It reports inserts, retries, errors, and p95 client latency, then checks that the stored steps and events match the original artifacts. Use `--workers` more than once to choose other concurrency levels.
