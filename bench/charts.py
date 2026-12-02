"""Turn results/*.csv into report figures and tables.

Outputs
  results/charts/*.png   one figure per experiment, plus index sizes
  results/tables/*.png   every experiment's results table as an image
  results/tables/*.md    the same tables as Markdown, for the report

Usage: uv run python -m bench.charts   (after python -m bench.run)
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
CHARTS = RESULTS / "charts"
TABLES = RESULTS / "tables"

# Palette (validated: blue/orange pass every light-mode check, CVD ΔE 24.7)
SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_2 = "#52514e"
GRID = "#e4e3df"
BLUE = "#2a78d6"     # series 1: natural planner choice / time-ordered table
ORANGE = "#eb6834"   # series 2: shuffled table
NEUTRAL = "#a9a8a2"  # a configuration whose plan was forced, not chosen by the planner

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.size": 9.5, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "text.color": TEXT,
    "xtick.color": TEXT_2, "ytick.color": TEXT, "axes.titlecolor": TEXT,
    "axes.spines.top": False, "axes.spines.right": False,
})


def fmt_ms(v: float) -> str:
    if v < 0.1:
        return f"{v:.3f} ms"
    if v < 10:
        return f"{v:.2f} ms"
    return f"{v:.1f} ms"


def fmt_bytes(v: float) -> str:
    for unit, div in (("GB", 2**30), ("MB", 2**20), ("kB", 2**10)):
        if v >= div:
            return f"{v / div:.1f} {unit}" if v / div < 100 else f"{v / div:.0f} {unit}"
    return f"{v:.0f} B"


def style_axis(ax, xlabel: str) -> None:
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(xlabel)


def hbar_panel(ax, labels, values, colors, value_fmt, title, xlabel) -> None:
    """Horizontal bars (first item on top), each with its value printed at the bar's end."""
    ys = list(range(len(labels)))[::-1]
    ax.barh(ys, values, height=0.62, color=colors, edgecolor=SURFACE, linewidth=1.5)
    ax.set_yticks(ys, labels)
    top = max(values) if len(values) else 1
    for y, v in zip(ys, values):
        ax.text(v + top * 0.015, y, value_fmt(v), va="center", fontsize=8.5, color=TEXT)
    ax.set_xlim(0, top * 1.28)
    ax.set_title(title, loc="left")
    style_axis(ax, xlabel)


def save(fig, name: str, title: str, subtitle: str, legend_handles=None) -> None:
    """Title, subtitle and optional legend in a fixed-height header band above the panels."""
    h = fig.get_figheight()
    header = 0.95 if legend_handles else 0.72               # inches reserved at the top
    fig.text(0.01, 1 - 0.10 / h, title, ha="left", va="top", fontsize=12, fontweight="bold")
    fig.text(0.01, 1 - 0.38 / h, subtitle, ha="left", va="top", fontsize=9, color=TEXT_2)
    if legend_handles:
        fig.legend(handles=legend_handles, loc="upper left", bbox_to_anchor=(0.005, 1 - 0.58 / h),
                   ncol=len(legend_handles), frameon=False, fontsize=8.5, handlelength=1.2)
    fig.tight_layout(rect=(0, 0, 1, 1 - header / h))
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", dpi=200)
    plt.close(fig)
    print(f"   results/charts/{name}.png")


def per_query_figure(df: pd.DataFrame, exp: str, name: str, title: str, subtitle: str) -> None:
    """One panel per query; one bar per index configuration (execution-time medians)."""
    d = df[df.experiment == exp]
    queries = list(dict.fromkeys(d["query"]))
    configs = list(dict.fromkeys(d["config"]))
    fig, axes = plt.subplots(1, len(queries), figsize=(4.1 * len(queries), 0.55 * len(configs) + 2.2),
                             sharey=True)
    axes = [axes] if len(queries) == 1 else axes
    for ax, q in zip(axes, queries):
        rows = d[d["query"] == q].set_index("config").loc[configs]
        colors = [NEUTRAL if "forced" in c else BLUE for c in configs]
        hbar_panel(ax, configs, rows["exec_median_ms"].tolist(), colors, fmt_ms, q,
                   "median execution time (ms)")
    save(fig, name, title, subtitle)


def x4_figure(df: pd.DataFrame) -> None:
    """Ordered (X3) vs shuffled (X4) heap, same index types, side by side."""
    pairs = [("no ts index", "PK only (no index starting with ts)", "no ts index"),
             ("B+-tree (ts)", "B+-tree (ts)", "B+-tree (ts)"),
             ("BRIN (ts)", "BRIN (ts), 128 pages/range", "BRIN (ts), forced")]
    queries = list(dict.fromkeys(df[df.experiment == "X4"]["query"]))
    fig, axes = plt.subplots(1, len(queries), figsize=(12.3, 4.0), sharey=True)
    for ax, q in zip(axes, queries):
        ordered, shuffled = [], []
        for _, x3_cfg, x4_cfg in pairs:
            ordered.append(df.query("experiment == 'X3' and config == @x3_cfg and query == @q")
                           ["exec_median_ms"].iloc[0])
            shuffled.append(df.query("experiment == 'X4' and config == @x4_cfg and query == @q")
                            ["exec_median_ms"].iloc[0])
        ys = range(len(pairs))[::-1]
        h = 0.36
        ax.barh([y + h / 2 for y in ys], ordered, height=h, color=BLUE, edgecolor=SURFACE,
                linewidth=1.5, label="time-ordered heap (correlation 1.00)")
        ax.barh([y - h / 2 for y in ys], shuffled, height=h, color=ORANGE, edgecolor=SURFACE,
                linewidth=1.5, label="shuffled heap (correlation 0.006)")
        top = max(ordered + shuffled)
        for y, a, b in zip(ys, ordered, shuffled):
            ax.text(a + top * 0.015, y + h / 2, fmt_ms(a), va="center", fontsize=8)
            ax.text(b + top * 0.015, y - h / 2, fmt_ms(b), va="center", fontsize=8)
        ax.set_yticks(list(ys), [p[0] for p in pairs])
        ax.set_xlim(0, top * 1.3)
        ax.set_title(q, loc="left")
        style_axis(ax, "median execution time (ms)")
    handles = axes[0].get_legend_handles_labels()[0]
    save(fig, "x4_physical_order",
         "X4 · A sparse index needs sorted data",
         "Same 8.9M telemetry rows, same queries. On the shuffled copy BRIN was forced on and has to "
         "read every page of the table; the B+-tree still works but reads scattered pages.",
         legend_handles=handles)


def x5_figure(df: pd.DataFrame) -> None:
    d = df[df.experiment == "X5"]
    configs = d["config"].tolist()
    colors = [NEUTRAL if "forced" in c else BLUE for c in configs]
    pages = (d["shared_hit_blocks"] + d["shared_read_blocks"]).tolist()
    fig, axes = plt.subplots(1, 2, figsize=(12.3, 3.2), sharey=True)
    hbar_panel(axes[0], configs, d["exec_median_ms"].tolist(), colors, fmt_ms,
               "Execution time", "median execution time (ms)")
    hbar_panel(axes[1], configs, pages, colors, lambda v: f"{v:,.0f} pages",
               "Buffer pages touched", "8 kB pages read from the buffer pool")
    save(fig, "x5_window_query",
         "X5 · Window query over a driver's career (18,951 laps)",
         "Index order feeds WindowAgg directly (no blocking Sort); the 4-column index answers "
         "from the index alone (Index Only Scan, 0 heap fetches).")


def index_size_figure(idx: pd.DataFrame) -> None:
    ts = idx[(idx.experiment == "X3")]
    ms = idx[(idx.experiment == "X2")]
    label = {"bx_ts_btree": "B+-tree (ts)", "bx_ts_brin128": "BRIN, 128 pages/range",
             "bx_ts_brin16": "BRIN, 16 pages/range", "bx_lt_ms_btree": "B+-tree (milliseconds)",
             "bx_lt_ms_hash": "hash (milliseconds)"}
    fig, axes = plt.subplots(1, 2, figsize=(12.3, 2.9))
    hbar_panel(axes[0], [label[i] for i in ts["index"]], ts["size_bytes"].tolist(), [BLUE] * len(ts),
               fmt_bytes, "Telemetry, 8.9M rows (X3)", "index size")
    hbar_panel(axes[1], [label[i] for i in ms["index"]], ms["size_bytes"].tolist(), [BLUE] * len(ms),
               fmt_bytes, "Lap times, 562k rows (X2)", "index size")
    for ax in axes:
        ax.set_xticklabels([])
    save(fig, "index_sizes", "Index size by structure",
         "A dense index stores an entry per row; BRIN stores one min/max summary per block range.")


# --------------------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------------------

TABLE_COLUMNS = {
    "config": "Index configuration", "query": "Query", "exec_median_ms": "Median (ms)",
    "exec_p95_ms": "p95 (ms)", "pages": "Pages", "plan": "Plan",
    "lossy_heap_blocks": "Lossy blocks", "rows_removed_by_recheck": "Rechecked rows",
    "heap_fetches": "Heap fetches", "has_sort": "Sort?",
}
EXTRA = {"X3": ["lossy_heap_blocks", "rows_removed_by_recheck"],
         "X4": ["lossy_heap_blocks", "rows_removed_by_recheck"],
         "X5": ["heap_fetches", "has_sort"]}


def experiment_table(df: pd.DataFrame, exp: str) -> pd.DataFrame:
    d = df[df.experiment == exp].copy()
    d["pages"] = d["shared_hit_blocks"] + d["shared_read_blocks"]
    d["plan"] = d["plan"].str.replace("Aggregate > ", "").str.replace(" > ", " → ")
    cols = ["config", "query", "exec_median_ms", "exec_p95_ms", "pages", "plan"] + EXTRA.get(exp, [])
    t = d[cols].rename(columns=TABLE_COLUMNS)
    for c in ("Median (ms)", "p95 (ms)"):
        t[c] = t[c].map(lambda v: f"{v:.3f}" if v < 10 else f"{v:.1f}")
    for c in ("Pages", "Lossy blocks", "Rechecked rows", "Heap fetches"):
        if c in t:
            t[c] = t[c].map(lambda v: f"{int(v):,}")
    if "Sort?" in t:
        t["Sort?"] = t["Sort?"].map({True: "yes", False: "no"})
    return t


def table_png(t: pd.DataFrame, name: str, title: str) -> None:
    n_rows = len(t)
    fig, ax = plt.subplots(figsize=(13, 0.32 * n_rows + 0.9))
    ax.axis("off")
    tbl = ax.table(cellText=t.values, colLabels=t.columns, loc="upper left", cellLoc="left")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.3)
    tbl.auto_set_column_width(list(range(len(t.columns))))
    for (r, _), cell in tbl.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_height(0.9 / (n_rows + 1.4))
        if r == 0:
            cell.set_text_props(fontweight="bold", color=TEXT)
            cell.set_facecolor("#f0efec")
        else:
            cell.set_facecolor(SURFACE)
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold", pad=6)
    fig.tight_layout()
    TABLES.mkdir(parents=True, exist_ok=True)
    fig.savefig(TABLES / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    (TABLES / f"{name}.md").write_text(t.to_markdown(index=False) + "\n")
    print(f"   results/tables/{name}.png (+ .md)")


def main() -> None:
    df = pd.read_csv(RESULTS / "summary.csv")
    idx = pd.read_csv(RESULTS / "indexes.csv")

    per_query_figure(df, "X1", "x1_btree_laptimes", "X1 · B+-tree indexes on lap times (562k rows)",
                     "The primary key (raceid, driverid, lap) serves queries that start with raceid, "
                     "but not a lookup by driver alone.")
    per_query_figure(df, "X2", "x2_hash_vs_btree", "X2 · Hash vs B+-tree on laptimes.milliseconds",
                     "Both serve equality; only the B+-tree serves ranges and ORDER BY "
                     "(the hash configuration falls back to a sequential scan).")
    per_query_figure(df, "X3", "x3_telemetry_ranges",
                     "X3 · Time-range queries on 8.9M telemetry rows (time-ordered heap)",
                     "Dense B+-tree vs sparse BRIN on ts, against the primary key alone. "
                     "Windows of the 2023 Monaco Grand Prix.")
    x4_figure(df)
    x5_figure(df)
    index_size_figure(idx)

    titles = {"X1": "X1 · B+-tree indexes on lap times", "X2": "X2 · Hash vs B+-tree",
              "X3": "X3 · Telemetry time ranges (time-ordered heap)",
              "X4": "X4 · Telemetry time ranges (shuffled heap)",
              "X5": "X5 · Window-function query"}
    for exp, title in titles.items():
        table_png(experiment_table(df, exp), f"{exp.lower()}_results", title)

    sizes = idx.assign(**{"Build (s)": (idx.build_ms / 1000).round(2),
                          "Size": idx.size_bytes.map(fmt_bytes)})
    sizes = sizes.rename(columns={"experiment": "Experiment", "index": "Index", "method": "Method"})
    table_png(sizes[["Experiment", "Index", "Method", "Size", "Build (s)"]]
              .drop_duplicates(["Index"]), "index_sizes", "Index sizes and build times")


if __name__ == "__main__":
    main()
