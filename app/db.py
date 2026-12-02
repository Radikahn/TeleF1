"""Read-only database access for the web app.

The app logs in as f1_app (sql/40_roles.sql), which can only SELECT. Values are always passed as
parameters; the statement text in a response is the one that ran, so the page can show it.
"""

from __future__ import annotations

import os
import time

import psycopg
from psycopg.rows import dict_row
from psycopg.types.numeric import FloatLoader


def connect() -> psycopg.Connection:
    conn = psycopg.connect(
        host=os.environ.get("PGHOST", "localhost"), port=int(os.environ.get("PGPORT", "5432")),
        dbname="f1", user="f1_app", password="f1_app", application_name="f1 web app",
        options="-c statement_timeout=15s", autocommit=True, connect_timeout=5,
        cursor_factory=psycopg.ClientCursor, row_factory=dict_row)
    conn.adapters.register_loader("numeric", FloatLoader)       # JSON numbers, not strings
    return conn


def run(sql: str, params: dict | None = None, explain: bool = False) -> dict:
    """Run one statement: its rows, text and client-side time, plus its plan if asked for."""
    with connect() as conn, conn.cursor() as cur:
        text = cur.mogrify(sql, params) if params else sql
        t0 = time.perf_counter()
        rows = cur.execute(text).fetchall()
        out = {"rows": rows, "sql": text.strip(), "ms": round((time.perf_counter() - t0) * 1000, 2)}
        if explain:
            cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {text}")
            out["plan"] = cur.fetchone()["QUERY PLAN"][0]
        return out
