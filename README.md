# F1 Race Telemetry Analytics Database

CS157B, SJSU, Final Project

## Project objective

This project builds a PostgreSQL database of Formula 1 race history (1996–2023 lap times, results and pit stops) plus high frequency car telemetry for the 2023 season (8.9M samples).
It then runs controlled experiments to show how index structure, physical data order, and query design affect performance

| ID | Experiment | Course topic |
|---|---|---|
| X1 | B+ tree indexes on lap times: no index vs single-column vs column order | B+ tree indexing |
| X2 | Hash vs B+ tree index for equality lookups and range queries | Hash indexing |
| X3 | Telemetry time range queries: sequential scan vs B+ tree (dense) vs BRIN (postgres version of sparse index) | Dense vs sparse indexes |
| X4 | Sparse (BRIN) index on time ordered vs shuffled data | Sparse indexes require sorted data |
| X5 | Window function analytics: sort avoidance and index only scans | Query optimization and execution plans |

## Report

The technical report is [report/report.pdf](report/report.pdf). Its source is `report/report.md`; rebuild it with `make report`.

## Software requirements

- Docker
- [uv](https://docs.astral.sh/uv/)
- [Bun](https://bun.sh/) 1.4 or newer (web app only)


## Database setup

```bash
uv sync      
make up          
make load       
make telemetry 
```

`make load` wipes the telemetry, so run `make telemetry` after every `make load`. 
Benchmarks need a fresh `make load telemetry`, because the experiments depend on the table's physical time order.


## Data preparation and statistical analysis

```bash
make analysis    # checks the data, runs the tests, draws their charts
```

The tests use the timings saved in `results/raw/runs.csv`, so this works without running `make bench` first.

| Part | Where |
|---|---|
| Data preparation | [docs/data-preparation.md](docs/data-preparation.md), `analysis/quality.py`, `v_clean_results` and `v_clean_pitstops` in `sql/20_views.sql` |
| Statistical analysis | [docs/statistical-analysis.md](docs/statistical-analysis.md), `analysis/tests.py` |
| Static charts | `results/charts/` |
| Interactive dashboard | the web app, below |
| Bias, ethics and limitations | [docs/ethics.md](docs/ethics.md) |

## Web app

```bash
make demo    # starts the database, frontend and backend, then opens http://localhost:8000
```

Ctrl+C stops the app, and `make down` stops the database. `make app` does the same without opening the browser.

If the database was loaded before the app existed, run `make sql` once first: it creates `f1_app`, the read-only user the app logs in as.

| Page | What it shows |
|---|---|
| Overview | The data and the main result of each experiment |
| Races | Lap times, stints, gaps and speed for two drivers, with the SQL and plan behind each card |
| Query lab | Six kinds of query, run live under different indexes. Each index is built in a transaction that is rolled back |
| Experiments | The recorded results of X1–X5, with their saved plans |
| Analysis | Three statistical tests, the data checks, and the limits of both |
| Concurrency | Two non-superusers at once: parallel queries, MVCC, lost update and deadlock |
| Schema | ER diagram, keys, constraints and indexes, read from the PostgreSQL catalogs |

The backend is FastAPI (`app/`). The frontend (`app/frontend/`) is React with TanStack Router, Query and Table.
To work on the frontend, keep `make app` running and start `bun --bun run dev` in `app/frontend`.

## Terminal demo

The same material without the web app. Start the database with `make up` first.

```bash
make example N=2               # run one SQL example, printing each statement and its plan
make concurrency ARGS=--pause  # two users at once, waiting for Enter before each scene
make psql                      # type your own SQL
```

| N | File in `demo/sql/` | What it shows |
|---|---|---|
| 1 | `1_views.sql` | Views and functions |
| 2 | `2_btree.sql` | Lap times before and after a B+ tree (X1) |
| 3 | `3_brin.sql` | Telemetry time range before and after a sparse index (X3) |
| 4 | `4_hash.sql` | A hash index on equality and on a range (X2) |
| 5 | `5_permissions.sql` | A non-superuser is refused a `DELETE` |

Examples 2–4 create their index in a transaction and roll it back, so they can be repeated.

## Data sources

- **Ergast F1 database**, through the end of the 2023 season: PostgreSQL dump from [svenvc/f1-mrd-database-psql](https://github.com/svenvc/f1-mrd-database-psql), pinned to a commit.
- **Car telemetry (generated from Ergast):** real F1 telemetry is no longer publicly downloadable. F1's live timing service now requires an F1 TV subscription, and libraries such as FastF1 must sign in to use it. 

## Team member responsibilities
Solo project: Radman Shahbazkhan. See [CONTRIBUTIONS.md](CONTRIBUTIONS.md).
