from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.engine import Engine

from northwind_runlog.storage import open_engine


def create_app(engine: Engine | None = None) -> FastAPI:
    database = engine if engine is not None else open_engine()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            database.dispose()

    app = FastAPI(title="Northwind Runlog", lifespan=lifespan)
    app.state.database = database

    @app.get("/health")
    def health() -> dict[str, str]:
        with database.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app
