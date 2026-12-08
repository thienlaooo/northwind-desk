from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from northwind_runlog.queries import list_trials, read_timeline


def add_pages(app: FastAPI, engine: Engine) -> None:
    base = Path(__file__).parent
    templates = Jinja2Templates(directory=base / "templates")
    app.mount("/static", StaticFiles(directory=base / "static"), name="runlog-static")

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def run_list(request: Request, offset: Annotated[int, Query(ge=0)] = 0) -> HTMLResponse:
        with Session(engine) as session:
            page = list_trials(session, offset)
        return templates.TemplateResponse(
            request,
            "runs.html",
            {"page": page, "previous": max(0, offset - 25) if offset else None},
        )

    @app.get("/replay/{trial_id}", response_class=HTMLResponse, include_in_schema=False)
    def replay(request: Request, trial_id: UUID) -> HTMLResponse:
        with Session(engine) as session:
            timeline = read_timeline(session, trial_id)
        return templates.TemplateResponse(request, "replay.html", {"timeline": timeline})
