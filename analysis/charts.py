"""Figures for the statistical tests, in the same style as the benchmark charts."""

from __future__ import annotations

from bench.charts import BLUE, GRID, ORANGE, SURFACE, TEXT, TEXT_2, plt, save, style_axis


def grid_figure(g: dict) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    ax.bar([(b["from"] + b["to"]) / 2 for b in g["bins"]], [b["races"] for b in g["bins"]], width=0.19, color=BLUE)
    for b in g["bins"]:
        if b["races"]:
            ax.text((b["from"] + b["to"]) / 2, b["races"] + 1, b["races"], ha="center", fontsize=8.5, color=TEXT)
    ax.axvline(g["median_rho"], color=TEXT, linewidth=1.2)
    ax.text(g["median_rho"] - 0.015, ax.get_ylim()[1] * 0.99, f"median {g['median_rho']:.2f}", ha="right", va="top", fontsize=8.5)
    ax.set_xlabel("Spearman correlation between starting and finishing place, one value per race")
    ax.set_ylabel("races")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    save(fig, "s1_grid_vs_finish", "S1 · Drivers who start near the front usually finish near the front",
         f"{g['races']} races, 2014 to 2023, classified finishers only. Zero would mean no link.")


def pit_figure(p: dict) -> None:
    teams = p["by_team"]
    fig, ax = plt.subplots(figsize=(8.5, 4.3))
    ys = list(range(len(teams)))[::-1]
    ax.axvline(0, color=TEXT_2, linewidth=1)
    ax.hlines(ys, [t["lo"] for t in teams], [t["hi"] for t in teams], color=BLUE, linewidth=2)
    ax.plot([t["median"] for t in teams], ys, "o", color=BLUE, markersize=8, markeredgecolor=SURFACE, markeredgewidth=1.5)
    for y, t in zip(ys, teams):
        ax.text(t["hi"] + 0.04, y, f"{t['median']:+.2f} s", va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks(ys, [t["team"] for t in teams])
    ax.set_xlim(right=max(t["hi"] for t in teams) + 0.2)
    style_axis(ax, "seconds in the pit lane, compared with the race's median team (left is faster)")
    save(fig, "s2_pit_stops_by_team", "S2 · Teams differ in pit-lane time",
         f"{p['races']} races of 2023, red-flag stops left out. Dot: median. Line: 95% bootstrap interval.")


def times_figure(rows: list[dict]) -> None:
    fig, axes = plt.subplots(1, len(rows), figsize=(13, 3.5))
    for ax, r in zip(axes, rows):
        for x, (runs, color) in enumerate(((r["a_runs"], BLUE), (r["b_runs"], ORANGE))):
            spread = [x + (i - 3) * 0.06 for i in range(len(runs))]
            ax.plot(spread, runs, "o", color=color, markersize=6, markeredgecolor=SURFACE)
        short = [s.replace("+ B+-tree ", "").replace("BRIN (ts), 128 pages/range", "BRIN").replace("B+-tree (ts)", "B+-tree")
                  .replace("(driverid, raceid, lap, milliseconds)", "4 columns").replace("(driverid, raceid, lap)", "3 columns")
                  .replace("(driverid, raceid)", "2 columns").replace("(driverid)", "1 column") for s in (r["a"], r["b"])]
        ax.set_xticks([0, 1], short)
        ax.set_xlim(-0.5, 1.5)
        ax.set_ylim(0, max(r["a_runs"] + r["b_runs"]) * 1.15)
        ax.set_title(r["label"].replace(", ", ",\n"), loc="left", fontsize=9)
        ax.set_xlabel("different" if r["differs"] else "can't tell apart")
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("execution time (ms)")
    save(fig, "s3_query_times", "S3 · Which small differences are real?",
         "Every recorded run, seven per index. Exact Mann–Whitney tests with Holm's correction.")


def draw(grid: dict, pits: dict, times: list[dict]) -> None:
    grid_figure(grid)
    pit_figure(pits)
    times_figure(times)
