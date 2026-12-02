"""Run the experiments and write results/.

For every experiment, index configuration and query:
  1. drop the harness's own indexes (bx_*), build the configuration's indexes (timing each
     build, recording its size), then ANALYZE the table;
  2. one warm-up, then RUNS timed executions of EXPLAIN (ANALYZE, TIMING OFF, BUFFERS):
     server-side execution time, without network transfer or per-node timing overhead;
  3. RUNS timed executions of the plain query from the client (wall clock, rows fetched);
  4. save one full EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) plan to results/plans/.

The planner picks plans freely, except in configurations whose name says "forced": they set
enable_* options to show a plan the planner does not normally choose (the X4 BRIN-on-shuffled-data
and X5 Sort baselines).

Usage:  uv run python -m bench.run [--only X1,X3] [--runs 7]
Needs:  make load telemetry  (a freshly built database, so telemetry is physically time-ordered)
"""

from __future__ import annotations

import argparse

from bench.db import build_indexes, connect, drop_bench_indexes, reset_settings, scalar
from bench.environment import environment
from bench.experiments import EXPERIMENTS
from bench.measure import measure
from bench.model import Experiment
from bench.results import RESULTS, write_csv, write_json


def run_experiment(conn, exp: Experiment, runs: int, out: dict[str, list[dict]]) -> None:
    print(f"\n== {exp.id}: {exp.title}", flush=True)
    for stmt in exp.setup:
        conn.execute(stmt)
    out["facts"] += [{"experiment": exp.id, "fact": name, "value": scalar(conn, sql)}
                     for name, sql in exp.facts.items()]

    for cfg in exp.configs:
        drop_bench_indexes(conn, exp.table)
        built = build_indexes(conn, exp, cfg)
        out["indexes"] += built
        for b in built:
            print(f"   built {b['index']}: {b['size_bytes'] / 2**20:.2f} MB "
                  f"in {b['build_ms'] / 1000:.1f} s", flush=True)

        for stmt in cfg.settings:
            conn.execute(stmt)
        for q in exp.queries:
            row = measure(conn, exp, cfg, q, runs, out["raw"])
            out["summary"].append(row)
            print(f"   {cfg.name:<48} {q.name:<36} {row['exec_median_ms']:>10.3f} ms   "
                  f"{row['plan']}", flush=True)
        if cfg.settings:
            reset_settings(conn)

    drop_bench_indexes(conn, exp.table)
    for stmt in exp.teardown:
        conn.execute(stmt)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--only", help="comma-separated experiment ids, e.g. X1,X3")
    ap.add_argument("--runs", type=int, default=7, help="timed runs per query (default 7)")
    args = ap.parse_args()
    wanted = {s.strip().upper() for s in args.only.split(",")} if args.only else None
    selected = [e for e in EXPERIMENTS if wanted is None or e.id in wanted]

    conn = connect()
    if scalar(conn, "SELECT count(*) FROM telemetry_sample") == 0:
        raise SystemExit("telemetry_sample is empty: run `make load telemetry` first")
    write_json(RESULTS / "environment.json", environment(conn))

    out: dict[str, list[dict]] = {"summary": [], "indexes": [], "facts": [], "raw": []}
    for exp in selected:
        run_experiment(conn, exp, args.runs, out)

    # A full run writes results/summary.csv etc.; a partial (--only) run writes summary_x1.csv
    # etc., so trying out one experiment never overwrites the full results.
    suffix = "" if wanted is None else "_" + "_".join(sorted(wanted)).lower()
    for name in ("summary", "indexes", "facts"):
        write_csv(RESULTS / f"{name}{suffix}.csv", out[name])
    write_csv(RESULTS / "raw" / f"runs{suffix}.csv", out["raw"])
    print(f"\nwrote results/summary{suffix}.csv, indexes{suffix}.csv, facts{suffix}.csv, plans/")


if __name__ == "__main__":
    main()
