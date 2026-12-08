# Test the local run warehouse

Start OrbStack, then build and start PostgreSQL and the FastAPI service.

```bash
export DOCKER_CONTEXT=orbstack
make dev
curl -fsS http://127.0.0.1:8010/health
```

The health endpoint queries PostgreSQL. Compose stores data in the `runlog-db` volume. `docker compose -f runlog/compose.yaml stop` stops the services and preserves the stored runs.

The API container applies Alembic migrations before starting. To test a downgrade, point `python -m northwind_runlog.migrate downgrade` at a disposable database using `RUNLOG_DATABASE_URL`.
