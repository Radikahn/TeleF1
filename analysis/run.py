"""Check the data, run the statistical tests, draw their charts.

Outputs
  results/analysis.json            everything, for the web app
  results/tables/data_quality.md   the checks
  results/tables/statistics.md     the tests
  results/charts/s1..s3_*.png      one figure per test

Usage:  make analysis      (needs `make load telemetry`; reads results/raw/runs.csv from `make bench`)
"""

from __future__ import annotations

import sys

import numpy as np

from analysis import charts, quality, tests
from app.db import connect
from bench.results import RESULTS, write_json

SEED = 157


def p_text(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def markdown(header: list[str], rows: list[list]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in lines) + "\n"


def main() -> None:
    rng = np.random.default_rng(SEED)
    with connect() as conn:
        checks = quality.run(conn)
        grid = tests.grid_vs_finish(conn, rng)
        pits = tests.pit_stops_by_team(conn, rng)
    times = tests.query_times()

    tables = RESULTS / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    (tables / "data_quality.md").write_text(markdown(
        ["Check", "Rows", "What it means", "What we do"],
        [[c["name"], f"{c['found']:,}", c["meaning"], c["handling"]] for c in checks]))
    (tables / "statistics.md").write_text(
        markdown(["Question", "Test", "Sample", "Result", "p"], [
            ["Does starting place predict finishing place?", "Wilcoxon signed-rank on each race's Spearman rho",
             f"{grid['races']} races, 2014–2023",
             f"median rho {grid['median_rho']:.2f} (95% CI {grid['ci'][0]:.2f} to {grid['ci'][1]:.2f})", p_text(grid["p"])],
            ["Do teams differ in pit-lane time?", "Friedman, races as blocks",
             f"{pits['races']} races, {pits['teams']} teams, 2023",
             f"chi² = {pits['chi2']:.1f} (df {pits['df']}), Kendall's W {pits['kendall_w']:.2f}", p_text(pits["p"])]])
        + "\n" + markdown(["Comparison", "A", "B", "A median (ms)", "B median (ms)", "B / A", "p (Holm)", "Different?"], [
            [f"{r['experiment']}: {r['label']}", r["a"], r["b"], f"{r['a_ms']:.3f}", f"{r['b_ms']:.3f}",
             f"{r['ratio']:.2f}", p_text(r["p_holm"]), "yes" if r["differs"] else "can't tell"] for r in times]))
    write_json(RESULTS / "analysis.json", {"quality": checks, "grid": grid, "pits": pits, "times": times})
    charts.draw(grid, pits, times)

    print((tables / "data_quality.md").read_text())
    print((tables / "statistics.md").read_text())
    if changed := [c for c in checks if c["found"] != c["expected"]]:
        sys.exit("The data changed: " + "; ".join(f"{c['name']}: {c['found']}, expected {c['expected']}" for c in changed))


if __name__ == "__main__":
    main()
