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

## Software requirements

- Docker with Docker Compose (runs PostgreSQL 16.16; no local PostgreSQL install is needed)
- [uv](https://docs.astral.sh/uv/) for Python 3.13 and its dependencies (pinned in `uv.lock`)


## Database setup

```bash
uv sync      
make up          
make load       
make telemetry 
```

`make load` wipes the telemetry, so run `make telemetry` after every `make load`. Benchmarks need a fresh `make load telemetry`, because the experiments depend on the table's physical time order.


## How to execute the project

| Step | Command | Status |
|---|---|---|
| Load relational data | `make load` | done |
| Generate 2023 telemetry (~85 s) | `make telemetry` | done |
| Run experiments | `make bench` → `results/*.csv` | planned |
| Generate charts and tables | `make charts` → `results/charts/*.png` | planned |
| Demo app | `make app` | planned |

## Data sources

- **Ergast F1 database**, through the end of the 2023 season: PostgreSQL dump from [svenvc/f1-mrd-database-psql](https://github.com/svenvc/f1-mrd-database-psql), pinned to a commit.
- **Car telemetry (generated from Ergast):** real F1 telemetry is no longer publicly downloadable. F1's live-timing service now requires an F1 TV subscription, and libraries such as FastF1 must sign in to use it. So that anyone can reproduce the results, the stored procedure `sp_generate_telemetry` builds telemetry from the real 2023 lap times. Every lap each driver completed becomes samples every 270 ms (about 3.7 Hz, the rate of real F1 car data), starting at that lap's real start time. Speed follows a per-circuit corner profile, scaled by lap pace, so safety-car and red-flag laps are slow. Gear, RPM, throttle, brake and DRS are derived from speed. Output is deterministic, so every machine gets identical data. Each driver's last sample lands within a second of their official race time.


## Team member responsibilities
Solo project: Radman Shahbazkhan. See [CONTRIBUTIONS.md](CONTRIBUTIONS.md).
