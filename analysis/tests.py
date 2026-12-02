"""The statistical tests. docs/statistical-analysis.md explains why each one was chosen.

All three are rank-based: race results are ranks, and neither pit stops nor query times are close to
normally distributed. Telemetry is never tested, because it is generated, not measured.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from bench.results import RESULTS

ALPHA = 0.05
RESAMPLES = 10_000


def median_ci(values, rng) -> tuple[float, float]:
    """95% percentile-bootstrap interval for a median."""
    values = np.asarray(values)
    medians = np.median(rng.choice(values, size=(RESAMPLES, len(values))), axis=1)
    lo, hi = np.percentile(medians, [2.5, 97.5])
    return float(lo), float(hi)


def frame(conn, sql: str) -> pd.DataFrame:
    return pd.DataFrame(conn.execute(sql).fetchall())


def histogram(rhos: np.ndarray) -> list[dict]:
    """Races per 0.2-wide band of correlation."""
    counts, edges = np.histogram(rhos, bins=np.linspace(-0.4, 1, 8))
    assert counts.sum() == len(rhos), "a race falls outside the bands"
    return [{"from": round(float(a), 1), "to": round(float(b), 1), "races": int(n)}
            for a, b, n in zip(edges, edges[1:], counts)]


def grid_vs_finish(conn, rng) -> dict:
    """Is a better starting place linked to a better finish? One correlation per race, then one test."""
    df = frame(conn, """
        SELECT x.raceid, x.grid, x.position, rank() OVER (PARTITION BY x.raceid ORDER BY o.positionorder) AS finish
          FROM v_clean_results x
          JOIN results o USING (resultid)
          JOIN races r ON r.raceid = x.raceid
         WHERE r.year BETWEEN 2014 AND 2023 AND x.grid IS NOT NULL""")

    def per_race(d: pd.DataFrame, finish: str) -> np.ndarray:
        return np.array([stats.spearmanr(g["grid"], g[finish]).statistic for _, g in d.groupby("raceid")])

    rhos = per_race(df.dropna(subset=["position"]), "position")
    everyone = per_race(df, "finish")
    test = stats.wilcoxon(rhos, alternative="two-sided")
    lo, hi = median_ci(rhos, rng)
    return {"races": len(rhos), "median_rho": float(np.median(rhos)), "ci": [lo, hi],
            "p": float(test.pvalue), "positive": int((rhos > 0).sum()),
            "median_rho_all_starters": float(np.median(everyone)),
            "bins": histogram(rhos), "bins_all_starters": histogram(everyone)}


def pit_stops_by_team(conn, rng) -> dict:
    """Do teams differ in pit-lane time? Every pit lane has its own length, so races are the blocks."""
    df = frame(conn, """
        SELECT p.raceid, k.name AS team, p.milliseconds / 1000.0 AS seconds
          FROM v_clean_pitstops p
          JOIN v_clean_results x USING (raceid, driverid)
          JOIN constructors k USING (constructorid)
          JOIN races r ON r.raceid = p.raceid
         WHERE r.year = 2023""")
    table = df.pivot_table(index="raceid", columns="team", values="seconds", aggfunc="median")
    complete = table.dropna()                       # the Friedman test needs every team in every block
    test = stats.friedmanchisquare(*(complete[t] for t in complete))
    n, k = complete.shape
    delta = complete.sub(complete.median(axis=1), axis=0)
    teams = []
    for team in delta.median().sort_values().index:
        lo, hi = median_ci(delta[team], rng)
        teams.append({"team": team, "median": float(delta[team].median()), "lo": lo, "hi": hi})
    return {"races": n, "races_left_out": len(table) - n, "teams": k, "stops": len(df),
            "chi2": float(test.statistic), "df": k - 1, "p": float(test.pvalue),
            "kendall_w": float(test.statistic / (n * (k - 1))), "by_team": teams}


# The benchmark comparisons that look close enough for chance to matter.
COMPARISONS = [
    ("Hash or B+-tree, exact lap time", "X2", "equality (= 95000)", "B+-tree", "hash"),
    ("One or two columns, driver's career", "X1", "driver's career (driverid = 1)",
     "+ B+-tree (driverid)", "+ B+-tree (driverid, raceid)"),
    ("B+-tree or BRIN, 30 seconds", "X3", "30 s", "B+-tree (ts)", "BRIN (ts), 128 pages/range"),
    ("B+-tree or BRIN, whole race", "X3", "whole race", "B+-tree (ts)", "BRIN (ts), 128 pages/range"),
    ("Three or four columns, window query", "X5", "lap delta + 5-lap rolling avg, career",
     "+ B+-tree (driverid, raceid, lap)", "+ B+-tree (driverid, raceid, lap, milliseconds)"),
]


def holm(p: list[float]) -> list[float]:
    """Holm's step-down adjustment for testing several comparisons at once."""
    order = np.argsort(p)
    out, running = [0.0] * len(p), 0.0
    for i, j in enumerate(order):
        running = max(running, min(1.0, (len(p) - i) * p[j]))
        out[j] = running
    return out


def query_times() -> list[dict]:
    """Are small differences between two indexes larger than the run-to-run noise?"""
    runs = pd.read_csv(RESULTS / "raw" / "runs.csv")
    runs = runs[runs.kind == "server_exec"]

    def times(exp: str, query: str, config: str) -> np.ndarray:
        return runs[(runs.experiment == exp) & (runs["query"] == query) & (runs.config == config)]["ms"].to_numpy()

    rows = []
    for label, exp, query, a, b in COMPARISONS:
        x, y = times(exp, query, a), times(exp, query, b)
        # Times are rounded to 1 µs, so there are ties. 7 against 7 runs has only 3,432 arrangements,
        # so every one is checked and the p-value is exact.
        test = stats.mannwhitneyu(x, y, method=stats.PermutationMethod(n_resamples=RESAMPLES))
        rows.append({"label": label, "experiment": exp, "a": a, "b": b, "runs": len(x),
                     "a_ms": float(np.median(x)), "b_ms": float(np.median(y)),
                     "ratio": float(np.median(y) / np.median(x)), "p": float(test.pvalue),
                     "a_runs": x.tolist(), "b_runs": y.tolist()})
    for row, adjusted in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adjusted
        row["differs"] = adjusted < ALPHA
    return rows
