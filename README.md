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

- Docker
- [uv](https://docs.astral.sh/uv/)


## Database setup

```bash
uv sync      
make up          
make load       
make telemetry 
```

`make load` wipes the telemetry, so run `make telemetry` after every `make load`. 
Benchmarks need a fresh `make load telemetry`, because the experiments depend on the table's physical time order.


## Data sources

- **Ergast F1 database**, through the end of the 2023 season: PostgreSQL dump from [svenvc/f1-mrd-database-psql](https://github.com/svenvc/f1-mrd-database-psql), pinned to a commit.
- **Car telemetry (generated from Ergast):** real F1 telemetry is no longer publicly downloadable. F1's live timing service now requires an F1 TV subscription, and libraries such as FastF1 must sign in to use it. 

## Team member responsibilities
Solo project: Radman Shahbazkhan. See [CONTRIBUTIONS.md](CONTRIBUTIONS.md).
