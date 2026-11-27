# F1 Race Telemetry Analytics Database

CS 157B (Database Management Systems II), San José State University, Fall 2026: final project.

## Project objective

This project builds a PostgreSQL database of Formula 1 race history (1996–2023 lap times, results and pit stops) plus high-frequency car telemetry for the 2023 season. It then runs controlled experiments to show how index structure, physical data order and query design affect performance:

| ID | Experiment | Course topic |
|---|---|---|
| X1 | B+-tree indexes on lap times: no index vs single-column vs composite (column order) | B+-tree indexing |
| X2 | Hash vs B+-tree index for equality lookups and range queries | Hash indexing |
| X3 | Telemetry time-range queries: sequential scan vs B+-tree (dense) vs BRIN (sparse) | Dense vs sparse indexes |
| X4 | Sparse (BRIN) index on time-ordered vs shuffled data | Sparse indexes require sorted data |
| X5 | Window-function analytics: sort avoidance and index-only scans | Query optimization and execution plans |

## Software requirements

- Docker with Docker Compose (runs PostgreSQL 16.16; no local PostgreSQL install is needed)
- [uv](https://docs.astral.sh/uv/) for Python 3.13 and its dependencies (pinned in `uv.lock`)
- GNU Make, bash, curl, bzip2
- Node.js 20+ (for the demo app's frontend only)

Tested on macOS (Apple Silicon). Linux works as well; on Windows, use WSL2.

## Database setup

```bash
uv sync        # install Python dependencies
make up        # start PostgreSQL in Docker
make load      # download the Ergast dump (checksum-verified) and build the f1 database
```

`make load` is idempotent: it drops and rebuilds the `f1` database, applies the project SQL in `sql/`, and checks the row count of every Ergast table. Run `make psql` for an interactive shell, and `make help` to list every target.

Server settings (`shared_buffers`, `work_mem`, `jit`, …) are fixed in `docker-compose.yml`, so results are comparable across machines.

## How to execute the project

| Step | Command | Status |
|---|---|---|
| Load relational data | `make load` | done |
| Ingest 2023 telemetry (FastF1) | `make ingest` | planned |
| Synthetic telemetry (fallback) | `make synthetic` | planned |
| Run experiments | `make bench` → `results/*.csv` | planned |
| Generate charts and tables | `make charts` → `results/charts/*.png` | planned |
| Demo app | `make app` | planned |

## Data sources

- **Ergast F1 database**, through the end of the 2023 season: PostgreSQL dump from [svenvc/f1-mrd-database-psql](https://github.com/svenvc/f1-mrd-database-psql), pinned to a commit.
- **FastF1** ([docs](https://docs.fastf1.dev/)): 2023 race car telemetry, sampled at about 3.7 Hz.

Raw data is never committed. Scripts download or generate it into `data/` (gitignored).

## Repository layout

```
docker-compose.yml   PostgreSQL 16 with fixed benchmark settings
Makefile             entry points (make help)
scripts/             download, load and verification scripts
sql/                 schema extensions, constraints, views, functions (applied by make load)
bench/               benchmark harness and chart generation
results/             committed CSV summaries, charts, EXPLAIN plans
app/                 minimal FastAPI + React demo
report/              technical report (Markdown → PDF) and slides
```

## Team member responsibilities

Solo project: Radman Shahbazkhan. See [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

## Future enhancements

- Range partitioning of telemetry by session, with partition pruning
- Write-cost comparison (bulk load throughput and WAL volume per index type)
- Scalability curves as telemetry grows from 1 to 22 races
- Extending coverage to 2024–2026 seasons through the Jolpica API
