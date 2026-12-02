"""Database connection and the experiment's index lifecycle (drop, build, measure size)."""

from __future__ import annotations

import os
import time

import psycopg

from bench.model import Config, Experiment

BENCH_INDEX_PREFIX = "bx_"   # indexes the harness owns; everything else is left alone


def connect() -> psycopg.Connection:
    conn = psycopg.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=int(os.environ.get("PGPORT", "5432")),
        user="f1", password="f1", dbname="f1", autocommit=True,
    )
    conn.execute("SET TimeZone = 'UTC'")
    return conn


def scalar(conn: psycopg.Connection, sql: str):
    row = conn.execute(sql).fetchone()
    return row[0] if row else None


def reset_settings(conn: psycopg.Connection) -> None:
    conn.execute("RESET ALL")
    conn.execute("SET TimeZone = 'UTC'")


def drop_bench_indexes(conn: psycopg.Connection, table: str) -> None:
    names = [r[0] for r in conn.execute(
        "SELECT indexname FROM pg_indexes WHERE tablename = %s AND indexname LIKE %s",
        (table, BENCH_INDEX_PREFIX.replace("_", "\\_") + "%"))]
    for name in names:
        conn.execute(f'DROP INDEX IF EXISTS "{name}"')


def build_indexes(conn: psycopg.Connection, exp: Experiment, cfg: Config) -> list[dict]:
    """Create the configuration's indexes, timing each build, then ANALYZE the table."""
    rows = []
    for ddl in cfg.indexes:
        name = ddl.split()[2]
        t0 = time.perf_counter()
        conn.execute(ddl)
        build_ms = (time.perf_counter() - t0) * 1000
        method = scalar(conn, "SELECT am.amname FROM pg_class c JOIN pg_am am ON am.oid = c.relam "
                              f"WHERE c.relname = '{name}'")
        rows.append({"experiment": exp.id, "config": cfg.name, "index": name, "method": method,
                     "build_ms": round(build_ms, 1),
                     "size_bytes": scalar(conn, f"SELECT pg_relation_size('{name}')")})
    conn.execute(f"ANALYZE {exp.table}")
    return rows
