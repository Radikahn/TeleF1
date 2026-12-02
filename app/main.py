"""The web app: a JSON API over the database and the benchmark results, plus the built frontend.

Usage:  make app       (then open http://localhost:8000)
"""

from __future__ import annotations

import threading
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import lab, recorded, schema
from app.db import run
from app.queries import QUERIES
from demo import concurrency

DIST = Path(__file__).parent / "frontend" / "dist"
app = FastAPI(title="F1 race telemetry database")


@app.exception_handler(psycopg.Error)
def database_error(_: Request, exc: psycopg.Error) -> JSONResponse:
    if isinstance(exc, psycopg.OperationalError) and exc.sqlstate is None:
        detail = ("Can't connect to the database. Start it with `make up`. If it is already running, "
                  "`make sql` creates the users the app logs in as.")
    elif isinstance(exc, psycopg.errors.UndefinedTable):
        detail = "The database is empty. Run `make load telemetry`, then reload this page."
    elif isinstance(exc, psycopg.errors.LockNotAvailable):
        detail = "Another session has this table locked, probably `make bench`. Try again when it's done."
    else:
        detail = f"PostgreSQL error {exc.sqlstate}: {exc.diag.message_primary}"
    return JSONResponse({"detail": detail}, status_code=503)


@app.get("/api/schema")
def get_schema() -> dict:
    return schema.describe()


@app.get("/api/query/{name}")
def get_query(name: str, year: int | None = None, raceid: int | None = None, a: int | None = None,
              b: int | None = None, lap: int | None = None, explain: bool = False) -> dict:
    if name not in QUERIES:
        raise HTTPException(404, f"No query named {name}")
    sql, needs = QUERIES[name]
    given = {"year": year, "raceid": raceid, "a": a, "b": b, "lap": lap}
    if missing := [p for p in needs if given[p] is None]:
        raise HTTPException(422, f"Missing: {', '.join(missing)}")
    return run(sql, {p: given[p] for p in needs}, explain)


@app.get("/api/experiments")
def get_experiments() -> dict:
    return recorded.results()


@app.get("/api/experiments/plan")
def get_recorded_plan(experiment: str, config: str, query: str) -> dict:
    if plan := recorded.plan(experiment, config, query):
        return plan
    raise HTTPException(404, "No saved plan for that run")


@app.get("/api/analysis")
def get_analysis() -> dict:
    if found := recorded.analysis():
        return found
    raise HTTPException(404, "There are no results yet. Run `make analysis`, then reload this page.")


@app.get("/api/lab")
def get_lab() -> list[dict]:
    return lab.catalog()


class LabRun(BaseModel):
    style: str
    config: str
    query: str


@app.post("/api/lab/run")
def post_lab_run(body: LabRun) -> dict:
    found = lab.find(body.style, body.config, body.query)
    if not found:
        raise HTTPException(404, "No such query or configuration")
    return lab.run(*found)


@app.get("/api/concurrency")
def get_scenes() -> list[dict]:
    return [{"id": n, "title": title} for n, (title, _) in concurrency.SCENES.items()]


scene_lock = threading.Lock()       # the scenes share two rows and one event sink


@app.post("/api/concurrency/{scene}")
def post_scene(scene: int) -> dict:
    if scene not in concurrency.SCENES:
        raise HTTPException(404, "No such scene")
    events: list[dict] = []
    ok = True
    with scene_lock:
        concurrency.sink = events.append
        try:
            with concurrency.connected() as (a, b, watch):
                users = [{"name": u.name, "pid": u.pid} for u in (a, b)]
                try:
                    concurrency.SCENES[scene][1](a, b, watch)
                except AssertionError:
                    ok = False
        finally:
            concurrency.sink = concurrency.print_event
    start = events[0]["t"] if events else 0
    return {"users": users, "ok": ok, "events": [{**e, "t": round(e["t"] - start, 3)} for e in events]}


@app.api_route("/api/{path:path}", methods=["GET", "POST"], include_in_schema=False)
def unknown_api(path: str):
    raise HTTPException(404, f"No endpoint /api/{path}")


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"))

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> FileResponse:
        """Every other URL is a client-side route."""
        return FileResponse(DIST / ("favicon.svg" if path == "favicon.svg" else "index.html"))
