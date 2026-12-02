"""The five experiments. Each changes one variable: the index configuration."""

from __future__ import annotations

from bench.model import Config, Experiment, Query

LAP_COLS = "SELECT raceid, lap, milliseconds FROM laptimes"

# Monaco Grand Prix 2023 (raceid 1104): lights out 13:00 UTC; every sample of the race lies
# inside [13:00, 16:00), and no other race is within days of it.
MONACO = "2023-05-28 13:00:00+00"


def telemetry_window(table: str, start: str, end: str) -> str:
    return (f"SELECT count(*), avg(speed) FROM {table} "
            f"WHERE ts >= timestamptz '{start}' AND ts < timestamptz '{end}'")


def telemetry_queries(table: str) -> list[Query]:
    return [
        Query("30 s", telemetry_window(table, "2023-05-28 13:30:00+00", "2023-05-28 13:30:30+00")),
        Query("10 min", telemetry_window(table, "2023-05-28 13:30:00+00", "2023-05-28 13:40:00+00")),
        Query("whole race", telemetry_window(table, MONACO, "2023-05-28 16:00:00+00")),
    ]


def ts_correlation(table: str) -> str:
    return (f"SELECT round(correlation::numeric, 4) FROM pg_stats "
            f"WHERE tablename = '{table}' AND attname = 'ts'")


X1 = Experiment(
    id="X1",
    title="B+-tree indexes on lap times: none vs single-column vs composite",
    table="laptimes",
    configs=[
        Config("PK only (raceid, driverid, lap)"),
        Config("+ B+-tree (driverid)",
               ["CREATE INDEX bx_lt_driver ON laptimes (driverid)"]),
        Config("+ B+-tree (driverid, raceid)",
               ["CREATE INDEX bx_lt_driver_race ON laptimes (driverid, raceid)"]),
    ],
    queries=[
        Query("driver's career (driverid = 1)", f"{LAP_COLS} WHERE driverid = 1"),
        Query("driver in one race", f"{LAP_COLS} WHERE driverid = 1 AND raceid = 1100"),
        Query("one race (raceid = 1100)", f"{LAP_COLS} WHERE raceid = 1100"),
    ],
    facts={"laptimes rows": "SELECT count(*) FROM laptimes",
           "laptimes heap bytes": "SELECT pg_relation_size('laptimes')"},
)

X2 = Experiment(
    id="X2",
    title="Hash vs B+-tree index on laptimes.milliseconds",
    table="laptimes",
    configs=[
        Config("no index"),
        Config("B+-tree", ["CREATE INDEX bx_lt_ms_btree ON laptimes USING btree (milliseconds)"]),
        Config("hash", ["CREATE INDEX bx_lt_ms_hash ON laptimes USING hash (milliseconds)"]),
    ],
    queries=[
        Query("equality (= 95000)", "SELECT * FROM laptimes WHERE milliseconds = 95000"),
        Query("range (95.0–96.0 s)",
              "SELECT * FROM laptimes WHERE milliseconds BETWEEN 95000 AND 95999"),
        Query("ORDER BY … LIMIT 10", "SELECT * FROM laptimes ORDER BY milliseconds LIMIT 10"),
    ],
)

X3 = Experiment(
    id="X3",
    title="Telemetry time ranges: sequential scan vs B+-tree (dense) vs BRIN (sparse)",
    table="telemetry_sample",
    configs=[
        Config("PK only (no index starting with ts)"),
        Config("B+-tree (ts)", ["CREATE INDEX bx_ts_btree ON telemetry_sample USING btree (ts)"]),
        Config("BRIN (ts), 128 pages/range",
               ["CREATE INDEX bx_ts_brin128 ON telemetry_sample USING brin (ts)"]),
        Config("BRIN (ts), 16 pages/range",
               ["CREATE INDEX bx_ts_brin16 ON telemetry_sample USING brin (ts) "
                "WITH (pages_per_range = 16)"]),
    ],
    queries=telemetry_queries("telemetry_sample"),
    facts={"telemetry rows": "SELECT count(*) FROM telemetry_sample",
           "telemetry heap bytes": "SELECT pg_relation_size('telemetry_sample')",
           "telemetry ts correlation": ts_correlation("telemetry_sample")},
)

X4 = Experiment(
    id="X4",
    title="Physical order: the same indexes on a shuffled copy of the telemetry",
    table="telemetry_shuffled",
    setup=[
        "DROP TABLE IF EXISTS telemetry_shuffled",
        # serial plan + fixed seed, so the shuffle is the same on every run and machine
        "SET max_parallel_workers_per_gather = 0",
        "SELECT setseed(0.157)",
        "CREATE TABLE telemetry_shuffled AS SELECT * FROM telemetry_sample ORDER BY random()",
        "RESET max_parallel_workers_per_gather",
        "VACUUM (ANALYZE) telemetry_shuffled",
    ],
    configs=[
        Config("no ts index"),
        Config("B+-tree (ts)", ["CREATE INDEX bx_tsh_btree ON telemetry_shuffled USING btree (ts)"]),
        Config("BRIN (ts), 128 pages/range",
               ["CREATE INDEX bx_tsh_brin128 ON telemetry_shuffled USING brin (ts)"]),
        # the planner usually (and rightly) ignores BRIN here; force it to show what it costs
        Config("BRIN (ts), forced",
               ["CREATE INDEX bx_tsh_brin128 ON telemetry_shuffled USING brin (ts)"],
               settings=["SET enable_seqscan = off"]),
    ],
    queries=telemetry_queries("telemetry_shuffled"),
    teardown=["DROP TABLE IF EXISTS telemetry_shuffled"],
    facts={"shuffled ts correlation": ts_correlation("telemetry_shuffled"),
           "shuffled heap bytes": "SELECT pg_relation_size('telemetry_shuffled')"},
)

X5 = Experiment(
    id="X5",
    title="Window-function query: sort avoidance and index-only scan",
    table="laptimes",
    # vacuum sets the visibility map, which index-only scans need to skip heap fetches
    setup=["VACUUM (ANALYZE) laptimes"],
    configs=[
        Config("forced: seq scan + Sort",
               settings=["SET enable_indexscan = off", "SET enable_indexonlyscan = off",
                         "SET enable_bitmapscan = off"]),
        Config("PK only"),
        Config("+ B+-tree (driverid, raceid, lap)",
               ["CREATE INDEX bx_lt_drl ON laptimes (driverid, raceid, lap)"]),
        Config("+ B+-tree (driverid, raceid, lap, milliseconds)",
               ["CREATE INDEX bx_lt_drlm ON laptimes (driverid, raceid, lap, milliseconds)"]),
    ],
    queries=[
        Query("lap delta + 5-lap rolling avg, career",
              "SELECT raceid, lap, "
              "milliseconds - lag(milliseconds) OVER w AS delta_ms, "
              "avg(milliseconds) OVER (w ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS rolling5 "
              "FROM laptimes WHERE driverid = 1 "
              "WINDOW w AS (PARTITION BY raceid ORDER BY lap)"),
    ],
)

EXPERIMENTS = [X1, X2, X3, X4, X5]
