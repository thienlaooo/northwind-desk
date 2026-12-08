import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.engine import Engine

from northwind_runlog.ingestion import ingestion_router
from northwind_runlog.pages import add_pages
from northwind_runlog.queries import query_router
from northwind_runlog.storage import open_engine


def create_app(engine: Engine | None = None, api_key: str | None = None) -> FastAPI:
    database = engine if engine is not None else open_engine()
    key = api_key if api_key is not None else os.environ["RUNLOG_API_KEY"]
    if not key:
        raise ValueError("RUNLOG_API_KEY must be non-empty")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            database.dispose()

    app = FastAPI(title="Northwind Runlog", lifespan=lifespan)
    app.include_router(ingestion_router(database, key))
    app.include_router(query_router(database))
    add_pages(app, database)

    @app.get("/health")
    def health() -> dict[str, str]:
        with database.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app
