"""Draw the ER diagram for the report → report/figures/er_diagram.png.

The source of truth is the database itself (sql/00_schema_extensions.sql and the Ergast schema);
this script only draws the tables and keys the report discusses. The three standings tables,
constructorresults and sprintresults are left out to keep the figure readable.

Usage: uv run python report/er_diagram.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent / "figures" / "er_diagram.png"

SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_2 = "#52514e"
LINE = "#8a8984"
ERGAST = "#2a78d6"   # tables from the Ergast dump
NEW = "#eb6834"      # tables added by this project

W = 2.95             # box width
HEAD = 0.42          # header height
ROW = 0.27           # height of one column row

# name: (x, top y, added by this project?, [(column, type, key)])
TABLES = {
    "seasons": (0.2, 11.0, False, [("year", "int", "PK")]),
    "circuits": (3.25, 11.0, False, [("circuitid", "int", "PK"), ("name", "varchar", ""),
                                    ("country", "varchar", "")]),
    "constructors": (10.7, 11.0, False, [("constructorid", "int", "PK"), ("name", "varchar", "")]),
    "status": (14.0, 11.0, False, [("statusid", "int", "PK"), ("status", "varchar", "")]),
    "session": (0.0, 8.35, True, [("session_id", "int", "PK"), ("raceid", "int", "FK"),
                                  ("session_type", "varchar(3)", ""),
                                  ("start_time", "timestamptz", ""), ("source", "varchar", "")]),
    "races": (3.5, 8.35, False, [("raceid", "int", "PK"), ("year", "int", "FK"),
                                 ("round", "int", ""), ("circuitid", "int", "FK"),
                                 ("date", "date", ""), ("time", "time", "")]),
    "drivers": (8.6, 8.35, False, [("driverid", "int", "PK"), ("code", "varchar(3)", ""),
                                   ("forename", "varchar", ""), ("surname", "varchar", ""),
                                   ("nationality", "varchar", "")]),
    "telemetry_sample": (0.0, 4.6, True, [("session_id", "int", "PK, FK"),
                                          ("driverid", "int", "PK, FK"),
                                          ("ts", "timestamptz", "PK"), ("lap", "smallint", ""),
                                          ("session_time", "interval", ""),
                                          ("speed", "smallint", ""), ("rpm", "smallint", ""),
                                          ("gear", "smallint", ""), ("throttle", "smallint", ""),
                                          ("brake", "boolean", ""), ("drs", "smallint", "")]),
    "laptimes": (3.05, 4.6, False, [("raceid", "int", "PK, FK"), ("driverid", "int", "PK, FK"),
                                   ("lap", "int", "PK"), ("position", "int", ""),
                                   ("time", "varchar", ""), ("milliseconds", "int", "")]),
    "pitstops": (6.1, 4.6, False, [("raceid", "int", "PK, FK"), ("driverid", "int", "PK, FK"),
                                   ("stop", "int", "PK"), ("lap", "int", ""),
                                   ("duration", "varchar", ""), ("milliseconds", "int", "")]),
    "qualifying": (9.15, 4.6, False, [("qualifyid", "int", "PK"), ("raceid", "int", "FK"),
                                     ("driverid", "int", "FK"), ("position", "int", "")]),
    "results": (12.2, 4.6, False, [("resultid", "int", "PK"), ("raceid", "int", "FK"),
                                   ("driverid", "int", "FK"), ("constructorid", "int", "FK"),
                                   ("grid", "int", ""), ("position", "int", ""),
                                   ("positiontext", "varchar", ""), ("points", "float", ""),
                                   ("statusid", "int", "FK")]),
}

# A line's end aims at the other box's centre, except here: the drivers line enters
# telemetry_sample from the top, so it passes above laptimes instead of through it;
# the races line enters results from the top, above qualifying.
AIM = {("drivers", "telemetry_sample"): lambda b: (b[2] - 0.35, b[3]),
       ("races", "results"): lambda b: (b[0] + 0.3, b[3])}

# (one side, many side): every foreign key in the figure
LINKS = [
    ("seasons", "races"), ("circuits", "races"), ("races", "session"),
    ("session", "telemetry_sample"), ("drivers", "telemetry_sample"),
    ("races", "laptimes"), ("drivers", "laptimes"),
    ("races", "pitstops"), ("drivers", "pitstops"),
    ("races", "qualifying"), ("drivers", "qualifying"),
    ("races", "results"), ("drivers", "results"),
    ("constructors", "results"), ("status", "results"),
]


def box(name: str) -> tuple[float, float, float, float]:
    """x0, y0 (bottom), x1, y1 (top) of a table's box."""
    x, top, _, cols = TABLES[name]
    return x, top - HEAD - ROW * len(cols) - 0.08, x + W, top


def edge_point(b: tuple[float, float, float, float], toward: tuple[float, float]):
    """Where the line from the box's centre toward a point leaves the box."""
    x0, y0, x1, y1 = b
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    tx = (x1 - x0) / 2 / abs(dx) if dx else float("inf")
    ty = (y1 - y0) / 2 / abs(dy) if dy else float("inf")
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def draw() -> None:
    fig, ax = plt.subplots(figsize=(11.5, 7.6), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_xlim(-0.2, 17.0)
    ax.set_ylim(0.9, 11.3)
    ax.axis("off")

    for one, many in LINKS:
        a, b = box(one), box(many)
        ca = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2)
        cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        if (one, many) in AIM:
            pb = AIM[(one, many)](b)
            pa = edge_point(a, pb)
        else:
            pa, pb = edge_point(a, cb), edge_point(b, ca)
        ax.plot([pa[0], pb[0]], [pa[1], pb[1]], color=LINE, lw=0.8, zorder=1)
        for p, q, label in ((pa, pb, "1"), (pb, pa, "N")):
            lx = p[0] + (q[0] - p[0]) * 0.07
            ly = p[1] + (q[1] - p[1]) * 0.07
            ax.text(lx, ly, label, fontsize=6.5, color=TEXT_2, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.12", fc=SURFACE, ec="none"), zorder=2)

    for name, (x, top, new, cols) in TABLES.items():
        x0, y0, x1, y1 = box(name)
        colour = NEW if new else ERGAST
        ax.add_patch(FancyBboxPatch((x0, y0), W, y1 - y0, boxstyle="round,pad=0,rounding_size=0.06",
                                    fc="white", ec=colour, lw=1.1, zorder=3))
        ax.add_patch(FancyBboxPatch((x0, y1 - HEAD), W, HEAD, boxstyle="round,pad=0,rounding_size=0.06",
                                    fc=colour, ec=colour, lw=1.1, zorder=4))
        ax.text(x0 + 0.1, y1 - HEAD / 2, name, color="white", fontsize=8, fontweight="bold",
                va="center", zorder=5)
        for i, (col, typ, key) in enumerate(cols):
            y = y1 - HEAD - ROW * (i + 0.5) - 0.04
            ax.text(x0 + 0.1, y, col, fontsize=6.6, color=TEXT, va="center", zorder=5,
                    fontweight="bold" if "PK" in key else "normal")
            ax.text(x0 + 1.5, y, typ, fontsize=6.0, color=TEXT_2, va="center", zorder=5)
            if key:
                ax.text(x1 - 0.06, y, key, fontsize=5.8, color=colour, va="center", ha="right",
                        fontweight="bold", zorder=5)

    ax.text(17.0, 1.25, "blue: Ergast tables    orange: added by this project    1 / N: cardinality",
            fontsize=7, color=TEXT_2, ha="right")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, bbox_inches="tight", pad_inches=0.1)
    print(f"wrote {OUT.relative_to(OUT.parents[2])}")


if __name__ == "__main__":
    draw()
