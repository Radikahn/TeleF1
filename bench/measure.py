"""Timing a query and reading what its EXPLAIN plan says about the work done."""

from __future__ import annotations

import statistics
import time

import psycopg

from bench.model import Config, Experiment, Query
from bench.results import ROOT, save_plan


def explain(conn: psycopg.Connection, sql: str, timing: bool) -> dict:
    """EXPLAIN ANALYZE as JSON. timing=False skips per-node timers (less overhead)."""
    opts = "ANALYZE, BUFFERS, FORMAT JSON" + ("" if timing else ", TIMING OFF")
    return conn.execute(f"EXPLAIN ({opts}) {sql}").fetchone()[0][0]


def walk(node: dict):
    yield node
    for child in node.get("Plans", []):
        yield from walk(child)


def heap_blocks(node: dict) -> tuple[int, int]:
    """(exact, lossy) heap pages a Bitmap Heap Scan read, over all processes.

    In a parallel plan PostgreSQL 16 reports these two counters for the leader process only, but
    its buffer counts cover every process. So there the total is the pages this node touched
    minus the pages its bitmap index scans touched, and the leader's counters only say which kind
    they were.
    """
    exact, lossy = node.get("Exact Heap Blocks", 0), node.get("Lossy Heap Blocks", 0)
    if not node.get("Parallel Aware"):
        return exact, lossy
    if exact and lossy:
        raise ValueError("parallel bitmap scan with both exact and lossy pages: can't split them")

    def pages(n: dict) -> int:
        return n.get("Shared Hit Blocks", 0) + n.get("Shared Read Blocks", 0)

    heap = pages(node) - sum(pages(child) for child in node.get("Plans", []))
    return (0, heap) if lossy else (heap, 0)


def plan_facts(plan: dict) -> dict:
    """Plan shape, pages touched and index-specific counters, summed over all plan nodes."""
    nodes = list(walk(plan["Plan"]))
    scans = [n for n in nodes if "Scan" in n["Node Type"] and "Bitmap Index" not in n["Node Type"]]
    root = plan["Plan"]

    # PostgreSQL reports row counts as a rounded average per loop, and each parallel process is one
    # loop, so totals can be off by a row or two.
    def total_rows(key: str, of: list[dict] = nodes) -> int:
        return sum(n.get(key, 0) * n.get("Actual Loops", 1) for n in of)

    blocks = [heap_blocks(n) for n in nodes if n["Node Type"] == "Bitmap Heap Scan"]

    return {
        "plan": " > ".join(dict.fromkeys(n["Node Type"] for n in nodes)),
        "rows_from_scan": total_rows("Actual Rows", scans),
        "shared_hit_blocks": root.get("Shared Hit Blocks", 0),
        "shared_read_blocks": root.get("Shared Read Blocks", 0),
        "exact_heap_blocks": sum(exact for exact, _ in blocks),
        "lossy_heap_blocks": sum(lossy for _, lossy in blocks),
        "rows_removed_by_recheck": total_rows("Rows Removed by Index Recheck"),
        "rows_removed_by_filter": total_rows("Rows Removed by Filter"),
        "heap_fetches": sum(n.get("Heap Fetches", 0) for n in nodes),
        "has_sort": any(n["Node Type"] == "Sort" for n in nodes),
    }


def summarize(samples: list[float]) -> dict:
    ordered = sorted(samples)
    p95 = ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))]
    return {"median": round(statistics.median(ordered), 3), "p95": round(p95, 3),
            "min": round(ordered[0], 3), "max": round(ordered[-1], 3)}


def server_times(conn, sql: str, runs: int) -> list[float]:
    """Execution Time reported by the server: no network transfer, no per-node timers."""
    explain(conn, sql, timing=False)                          # warm-up (discarded)
    return [explain(conn, sql, timing=False)["Execution Time"] for _ in range(runs)]


def client_times(conn, sql: str, runs: int) -> list[float]:
    """Wall clock from the client, including fetching every result row."""
    out = []
    for _ in range(runs):
        t0 = time.perf_counter()
        conn.execute(sql).fetchall()
        out.append(round((time.perf_counter() - t0) * 1000, 3))
    return out


def measure(conn, exp: Experiment, cfg: Config, q: Query, runs: int, raw: list[dict]) -> dict:
    """Time one query under one configuration; append raw runs; return its summary row."""
    exec_ms = server_times(conn, q.sql, runs)
    wall_ms = client_times(conn, q.sql, runs)
    for kind, samples in (("server_exec", exec_ms), ("client_wall", wall_ms)):
        raw.extend({"experiment": exp.id, "config": cfg.name, "query": q.name,
                    "kind": kind, "run": i + 1, "ms": ms} for i, ms in enumerate(samples))

    plan = explain(conn, q.sql, timing=True)
    plan_path = save_plan(exp.id, cfg.name, q.name, q.sql, plan)

    e, w = summarize(exec_ms), summarize(wall_ms)
    return {"experiment": exp.id, "config": cfg.name, "query": q.name,
            "exec_median_ms": e["median"], "exec_p95_ms": e["p95"],
            "exec_min_ms": e["min"], "exec_max_ms": e["max"],
            "wall_median_ms": w["median"], "wall_p95_ms": w["p95"],
            **plan_facts(plan), "plan_file": str(plan_path.relative_to(ROOT))}
