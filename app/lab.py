"""The query lab: run one query under one index configuration, live, and leave nothing behind.

Index builds need the table owner, so this is the one place the app does not use its read-only
login. It only ever runs the statements listed here and in bench/experiments.py; a request picks
one by name. Each run happens inside a transaction that is always rolled back. DDL is
transactional in PostgreSQL, so the index exists for this run and for nobody else.
"""

from __future__ import annotations

import statistics
import threading
from dataclasses import dataclass

from psycopg.types.numeric import FloatLoader

from bench.db import build_indexes, connect
from bench.experiments import X1, X2, X3, X5
from bench.measure import explain, plan_facts
from bench.model import Config, Experiment, Query

RUNS = 5            # timed runs after one warm-up; the recorded benchmark uses 7
PREVIEW_ROWS = 8

JOINS = Experiment(
    id="join", title="Join algorithms", table="laptimes",
    configs=[
        Config("planner's choice"),
        Config("forced: hash join",
               settings=["SET enable_nestloop = off", "SET enable_mergejoin = off"]),
        Config("forced: merge join",
               settings=["SET enable_nestloop = off", "SET enable_hashjoin = off"]),
        Config("forced: nested loop",
               settings=["SET enable_hashjoin = off", "SET enable_mergejoin = off"]),
    ],
    queries=[
        Query("one season (22 races)",
              "SELECT r.round, r.name, count(*) AS laps, min(l.milliseconds) AS fastest_ms "
              "FROM races r JOIN laptimes l USING (raceid) "
              "WHERE r.year = 2023 GROUP BY r.round, r.name ORDER BY r.round"),
        Query("every season",
              "SELECT r.year, count(*) AS laps, min(l.milliseconds) AS fastest_ms "
              "FROM races r JOIN laptimes l USING (raceid) GROUP BY r.year ORDER BY r.year"),
    ],
)

VIEWS = Experiment(
    id="view", title="Views", table="results",
    configs=[Config("no extra index"),
             Config("+ B+-tree results (driverid)",
                    ["CREATE INDEX bx_res_driver ON results (driverid)"])],
    queries=[
        Query("one driver", "SELECT * FROM v_driver_career WHERE driverid = 1"),
        Query("most wins", "SELECT driver, first_season, last_season, races, wins, podiums, points "
                           "FROM v_driver_career ORDER BY wins DESC, podiums DESC LIMIT 10"),
    ],
)


@dataclass
class Style:
    """One way of querying the data. experiment is set when the benchmark recorded the same runs."""
    id: str
    name: str
    spec: Experiment
    experiment: str | None = None


STYLES = [
    Style("lookup", "Key lookups", X1, "X1"),
    Style("hash", "Equality and order", X2, "X2"),
    Style("time", "Time ranges", X3, "X3"),
    Style("window", "Window functions", X5, "X5"),
    Style("join", "Joins", JOINS),
    Style("view", "Views", VIEWS),
]

busy = threading.Lock()     # one run at a time, so runs don't slow each other down


def catalog() -> list[dict]:
    return [{
        "id": s.id, "name": s.name, "experiment": s.experiment, "table": s.spec.table,
        "configs": [{"name": c.name, "ddl": c.indexes, "settings": c.settings} for c in s.spec.configs],
        "queries": [{"name": q.name, "sql": q.sql} for q in s.spec.queries],
    } for s in STYLES]


def find(style: str, config: str, query: str) -> tuple[Experiment, Config, Query] | None:
    for s in STYLES:
        if s.id == style:
            cfg = next((c for c in s.spec.configs if c.name == config), None)
            q = next((q for q in s.spec.queries if q.name == query), None)
            return (s.spec, cfg, q) if cfg and q else None
    return None


def run(spec: Experiment, cfg: Config, q: Query) -> dict:
    with busy, connect() as conn, conn.transaction(force_rollback=True):
        conn.adapters.register_loader("numeric", FloatLoader)   # JSON numbers, not strings
        conn.execute("SET LOCAL lock_timeout = '5s'")
        conn.execute("SET LOCAL statement_timeout = '30s'")
        indexes = build_indexes(conn, spec, cfg)
        for s in cfg.settings:
            conn.execute(s)                 # undone by the rollback, like the index
        explain(conn, q.sql, timing=False)                          # warm-up (discarded)
        times = [explain(conn, q.sql, timing=False)["Execution Time"] for _ in range(RUNS)]
        plan = explain(conn, q.sql, timing=True)
        cur = conn.execute(f"SELECT * FROM ({q.sql}) q LIMIT {PREVIEW_ROWS}")
        facts = plan_facts(plan)
        return {
            "config": cfg.name,
            "exec_ms": round(statistics.median(times), 3),
            "pages": facts["shared_hit_blocks"] + facts["shared_read_blocks"],
            "facts": facts, "plan": plan, "indexes": indexes,
            "preview": {"columns": [c.name for c in cur.description], "rows": cur.fetchall()},
        }
