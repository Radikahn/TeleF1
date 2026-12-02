"""The committed benchmark results (results/), next to the experiment definitions that made them."""

from __future__ import annotations

import csv
import json

from bench.experiments import EXPERIMENTS
from bench.results import RESULTS, ROOT

TEXT = {"experiment", "config", "query", "plan", "plan_file", "index", "method", "fact"}


def _value(key: str, v: str):
    if key in TEXT:
        return v
    if v in ("True", "False"):
        return v == "True"
    return float(v)


def _read(name: str) -> list[dict]:
    with (RESULTS / name).open(newline="") as f:
        return [{k: _value(k, v) for k, v in row.items()} for row in csv.DictReader(f)]


def results() -> dict:
    summary, indexes, facts = _read("summary.csv"), _read("indexes.csv"), _read("facts.csv")
    return {
        "environment": json.loads((RESULTS / "environment.json").read_text()),
        "experiments": [{
            "id": e.id, "title": e.title, "table": e.table,
            "configs": [{"name": c.name, "ddl": c.indexes, "settings": c.settings} for c in e.configs],
            "queries": [{"name": q.name, "sql": q.sql} for q in e.queries],
            "results": [{**r, "pages": r["shared_hit_blocks"] + r["shared_read_blocks"]}
                        for r in summary if r["experiment"] == e.id],
            "indexes": [r for r in indexes if r["experiment"] == e.id],
            "facts": {r["fact"]: r["value"] for r in facts if r["experiment"] == e.id},
        } for e in EXPERIMENTS],
    }


def analysis() -> dict | None:
    """The data checks and statistical tests, as `make analysis` last wrote them."""
    path = RESULTS / "analysis.json"
    return json.loads(path.read_text()) if path.exists() else None


def plan(experiment: str, config: str, query: str) -> dict | None:
    """One saved EXPLAIN plan. The path comes from summary.csv, never from the request."""
    for r in _read("summary.csv"):
        if (r["experiment"], r["config"], r["query"]) == (experiment, config, query):
            saved = json.loads((ROOT / r["plan_file"]).read_text())
            return {"sql": saved["query"], "plan": saved["plan"]}
    return None
