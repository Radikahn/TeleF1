Radman Shahbazkhan

CS157B

Professor Frank Zho

December 7th, 2026

# TeleF1: Indexing a Formula 1 Race and Telemetry Database


## 1. Project overview

TeleF1 is a PostgreSQL 16 database of Formula 1 race history, plus high frequency car telemetry. It contains 562,507 lap times, 26,280 race results and 10,546 pit stops from the Ergast archive (1996–2023), and 8,865,803 telemetry samples for the 22 races of the 2023 season. On top of the data sit views, stored functions, a stored procedure, three non-superuser roles, a benchmark harness, a statistical analysis and a web dashboard.

The project's primary track is **indexing**. Five controlled experiments (X1–X5) change one variable at a time, the index configuration, and measure what the database does differently: the plan it chooses, the pages it reads and the time it takes. The supporting topics are hash indexing, query optimization and execution plans, and concurrency control. All of them come from the course lectures.

| ID | Experiment | Course topic |
|---|---|---|
| X1 | B+-tree indexes on lap times: none, single column, column order | B+-tree indexing (lecture 4) |
| X2 | Hash vs B+-tree for equality, range and ORDER BY | Hashing (lecture 5) |
| X3 | Telemetry time ranges: no index vs B+-tree (dense) vs BRIN (sparse) | Dense vs sparse indexes (lecture 4) |
| X4 | The same indexes on a shuffled copy of the telemetry | Sparse indexes need sorted data (lecture 4) |
| X5 | A window-function query: sort avoidance and index-only scan | Query optimizer and execution engine (lectures 6–7) |

## 2. Problem statement

Motor-racing data comes in two shapes. Race history is a medium-sized relational dataset with natural multi-column keys: a lap is identified by its race, its driver and its number. Telemetry is a large, append-only time series: every car reports its speed, RPM, gear, throttle, brake and DRS several times a second. A 2023 race produces about 400,000 samples, and the season about 8.9 million.

Typical questions are "all laps of one driver's career", "the gap to the leader after lap 30", or "the average speed in this 30-second window". A plain table answers each of them, but by reading every page. The project asks three questions:

1. **Which index serves which query?** A B+-tree, a hash index and a block-range index each organize keys differently. Which queries can each one serve, and at what cost in size?
2. **When does an index stop helping?** An index can be ignored because of column order, or made useless because of the table's physical order.
3. **Can the plan itself be improved?** Can an index remove a Sort operator, or let the executor skip the table entirely?

Every answer has to be measurable and explained by how the DBMS works: pages read, selectivity, index structure and pipelining.

## 3. Database design

### 3.1 Entity-relationship diagram

The design keeps the Ergast schema as published and adds two tables for telemetry. Figure 1 shows the tables the report uses. The standings tables, `constructorresults` and `sprintresults` exist too, but are left out of the figure.

![ER diagram. Blue tables come from the Ergast dump, orange tables were added by this project.](figures/er_diagram.png)

### 3.2 Relational schema and keys

| Table | Rows | Primary key | Foreign keys |
|---|---|---|---|
| `races` | 1,101 | `raceid` | `year` → seasons, `circuitid` → circuits |
| `drivers` | 858 | `driverid` | none |
| `results` | 26,280 | `resultid` | `raceid`, `driverid`, `constructorid`, `statusid` |
| `laptimes` | 562,507 | `(raceid, driverid, lap)` | `raceid` → races, `driverid` → drivers |
| `pitstops` | 10,546 | `(raceid, driverid, stop)` | `raceid`, `driverid` |
| `qualifying` | 10,015 | `qualifyid` | `raceid`, `driverid`, `constructorid` |
| `session` (new) | 22 | `session_id` (identity), unique `(raceid, session_type)` | `raceid` → races |
| `telemetry_sample` (new) | 8,865,803 | `(session_id, driverid, ts)` | `session_id` → session (cascade), `driverid` → drivers |

`session` holds one row per timed session of a race weekend, though only races (`'R'`) are loaded. `telemetry_sample` stores one row per car every 270 ms (about 3.7 Hz, the rate of F1's public car data), with `lap`, `ts`, `session_time`, `speed`, `rpm`, `gear`, `throttle`, `brake` and `drs`. Small integer types keep each row narrow, and the table still takes 714 MB on disk.

### 3.3 Normalization

The functional dependencies of the main tables, with the key on the left:

- `races`: `raceid → year, round, circuitid, name, date, time`, and `(year, round) → raceid`. Both determinants are candidate keys, so the table is in **BCNF**.
- `session`: `session_id → raceid, session_type, start_time, source`, and `(raceid, session_type) → session_id`. **BCNF.**
- `laptimes`: `(raceid, driverid, lap) → position, time, milliseconds`, and also `milliseconds → time`, because `time` is the same duration formatted as text. That is a transitive dependency through a non-key column, so `laptimes` is in **2NF but not 3NF**. The same holds for `pitstops.duration` (`milliseconds → duration`) and, for classified finishers, for `results.positiontext`.
- `results`: `(raceid, driverid)` is *not* a key. In early seasons two drivers could share one car, and 85 drivers have two results in one race. Ergast's surrogate `resultid` is the correct key.
- `telemetry_sample`: the key `(session_id, driverid, ts)` determines every measurement. But `session_time = ts − session.start_time`, so `(session_id, ts) → session_time` is a partial dependency on part of the key. It is a deliberate denormalization: it stores the elapsed time that the dashboard needs, in the shape F1's own telemetry uses.

**Decision.** The Ergast tables are kept exactly as published, so anyone can compare them with the source. Instead of refactoring them, the project checked the redundant copies: all 562,507 lap times and all 10,546 pit-stop durations agree with their millisecond values. Only two `results` rows disagree, and they are repaired in a view (Section 5). A 3NF refactor would drop `time`, `duration` and `positiontext`, and would compute `session_time` in a view.

### 3.4 Constraints

The Ergast dump ships only keys and unique constraints. `sql/10_constraints.sql` adds domain constraints, each checked against the data first: `NOT NULL` on lap times and positions, `CHECK (lap > 0)`, `CHECK (milliseconds > 0)`, `CHECK (position > 0)`, `CHECK (points >= 0)`, `CHECK (grid >= 0)` and `CHECK (round > 0)`. The telemetry table checks every measurement: `speed BETWEEN 0 AND 400`, `rpm BETWEEN 0 AND 20000`, `gear BETWEEN 0 AND 8`, `throttle BETWEEN 0 AND 100` and `drs IN (0, 12)`. `session_type` and `source` are limited to known values.

## 4. System architecture

| Layer | What it does | Where |
|---|---|---|
| Database | PostgreSQL 16.16 in Docker, with server settings fixed in the compose file so every machine benchmarks the same configuration | `docker-compose.yml` |
| Load | Downloads the Ergast dump at a pinned commit and checks its SHA-256, loads it, applies the project SQL and verifies all 14 row counts | `scripts/`, `make load` |
| SQL layer | New tables, constraints, views, functions, a procedure and roles. Every script can be re-run safely | `sql/00`–`40_*.sql` |
| Telemetry | `sp_generate_telemetry(raceid)` builds samples from real lap times, inserted in time order | `make telemetry` |
| Benchmark | A Python harness (psycopg 3) that runs X1–X5, saves every run and plan, and draws charts | `bench/`, `make bench charts` |
| Analysis | Data-quality checks and three statistical tests | `analysis/`, `make analysis` |
| Application | FastAPI backend and React frontend (TanStack Router, Query, Table), served on port 8000 | `app/`, `make demo` |

The web app logs in as `f1_app`, which can only `SELECT`. Its pages are Overview, Races (lap times, stints, gaps and speed traces for two drivers, with the SQL and plan behind each card), Query lab, Experiments, Analysis, Concurrency and Schema. The Query lab runs six kinds of query under different indexes, live. It builds each index inside a transaction and rolls it back, so the demo never changes the database.

![The Races page: lap times of two drivers, with the SQL and execution plan behind the card.](figures/app_races.png)

![The Query lab: the same query before and after an index is built, with both plans.](figures/app_query_lab.png)

## 5. Implementation

**Views.** `v_race_summary` returns one row per race: winner, starters, classified finishers, pit stops and fastest lap, using `LATERAL` subqueries. `v_driver_career` returns one row per driver with seasons, wins, podiums, poles and points. `v_clean_results` and `v_clean_pitstops` hold every data repair, so the source tables are never edited.

**Functions and procedure.**

- `fn_stint_pace(raceid, driverid)` splits a race into stints at the driver's pit stops. It returns each stint's median and best lap, without the first lap, in-laps or out-laps.
- `fn_gap_to_leader(raceid, lap)` uses a window `SUM` over lap times to rebuild the running order, the gap to the leader and the interval to the car ahead. Its output matches the real 2023 Bahrain result (Pérez +11.987 s).
- `sp_generate_telemetry(raceid)` is a PL/pgSQL procedure that generates telemetry deterministically. The noise comes from `hashint8`, so every machine gets the same 8.9 million rows.

**Why the telemetry is generated.** F1's live-timing service now requires a paid F1 TV login, so real telemetry can't be downloaded freely and reproducibly. The procedure creates one sample every 270 ms of every real 2023 lap, starting at that lap's real start time. Speed follows a per-circuit corner profile scaled by the lap's pace, so safety-car and red-flag laps are slow. The final samples land within 0.5 s of the official race times. The experiments depend on the number of rows, their width and their order in time, and all three are realistic. The values are not measurements, so no statistical test uses them, and `session.source = 'synthetic'` marks them.

**Roles.** `sql/40_roles.sql` creates a group role `f1_steward` with two logins, `alice` and `bob`, and the app's read-only `f1_app`. None of them is a superuser. Stewards can read the race data but only update a separate demo table of invented penalty points.

**Data preparation.** Eleven checks run on every load. They found, among other things:

- 428 "pit stops" of five minutes or more: cars waiting in the pit lane during a red flag, the longest 51 minutes. They are excluded by a 5-minute cut-off, and no real stop falls between 162 s and 387 s.
- 1,627 results with a grid position of 0 (a pit-lane start), turned into NULL.
- 2 finishing positions missing from `position` but present in `positiontext`, filled in.

Full details are in `docs/data-preparation.md`.

## 6. Advanced database techniques

1. **B+-tree indexing (primary).** Secondary B+-trees on `laptimes` and `telemetry_sample`, single-column and composite. X1 shows that column order decides which predicates an index can serve. X5 shows that a composite index can also supply sorted input and every column the query needs.
2. **Dense vs sparse indexes.** PostgreSQL's BRIN (block range index) is the sparse index from lecture 4. It stores one entry, the minimum and maximum `ts`, per range of 128 heap pages, instead of one entry per row. X3 measures its size and speed against a dense B+-tree. X4 tests the lecture's rule that a sparse index only works on a file sorted by its key.
3. **Hash indexing.** `USING hash` is compared with a B+-tree on the same column (X2). The lecture's claim that hashing serves equality but not ranges or ordering is checked against real plans.
4. **Query optimization and execution plans.** Every experiment saves `EXPLAIN (ANALYZE, BUFFERS)` plans and explains them in the optimizer's terms: Seq Scan, Index Scan, Bitmap Heap Scan and Index Only Scan. X5 removes a blocking Sort operator (lecture 7) from a window query.
5. **Concurrency control.** `demo/concurrency.py` (also a page in the app) runs two non-superusers at once, each on its own connection, through four scenes from lecture 9:
   - parallel scans of the telemetry;
   - MVCC: a reader is neither blocked by an uncommitted update nor sees it;
   - a lost update, then the same transactions corrected with `SELECT … FOR UPDATE`;
   - a deadlock, where PostgreSQL aborts one transaction and the client retries it.

These techniques improve the system in measurable ways. A driver's career is read 5.7× faster from 8.5× fewer pages. A telemetry window reads 33 pages instead of 34,721. The time-series index shrinks from 186 MB to 40 kB. The window query reads 76 pages instead of 4,209 and needs no sort. Section 8 gives the evidence.

## 7. Experimental method

| Item | Value |
|---|---|
| Machine | Apple M5, 10 cores, 32 GB RAM, internal SSD, macOS 27.2 |
| DBMS | PostgreSQL 16.16 (aarch64) in Docker, 10 CPUs and 7.7 GB available to Docker |
| Settings | `shared_buffers` 1 GB, `work_mem` 64 MB, `effective_cache_size` 4 GB, `random_page_cost` 1.1, `max_parallel_workers_per_gather` 2, `jit` off, `TimeZone` UTC |
| Repetitions | 1 warm-up, then 7 timed runs per query and configuration; median and p95 reported |
| Metric | Server execution time from `EXPLAIN (ANALYZE, TIMING OFF, BUFFERS)`, plus client wall-clock time |
| Work done | Shared buffers touched, lossy heap blocks, rows removed by recheck, heap fetches, read from each saved JSON plan |

For each configuration the harness drops its own indexes, builds the new ones (recording size and build time), runs `ANALYZE`, and then times the queries. The planner picks plans freely, except in the two configurations labelled **"forced"**, which use `enable_*` settings to show a plan the planner would not choose. Every query runs warm (the data fits in memory), so times measure CPU and buffer work, not disk. For that reason pages touched is reported next to time: it carries over to other machines better than milliseconds do. All raw runs are in `results/raw/runs.csv` and all plans in `results/plans/`.

## 8. Experimental results

### X1: B+-tree on lap times

**Hypothesis.** The primary key `(raceid, driverid, lap)` can't serve `WHERE driverid = 1`, because a B+-tree is ordered by its leading column. A secondary index on `driverid` can.

![X1: median execution time per index configuration and query.](../results/charts/x1_btree_laptimes.png)

| Index configuration | Query | Median (ms) | Pages | Plan |
|---|---|---:|---:|---|
| PK only | driver's career (18,951 rows) | 5.713 | 4,137 | Gather → Seq Scan |
| + B+-tree `(driverid)` | driver's career | 1.003 | 486 | Index Scan |
| + B+-tree `(driverid, raceid)` | driver's career | 0.951 | 487 | Bitmap Heap Scan |
| any | one race (`raceid = 1100`) | 0.055–0.065 | 29 | Index Scan on the PK |

The plan before and after the index (from the saved JSON plans):

```
Before:  Gather (2 workers)                               rows 18,951   4,137 pages
           -> Seq Scan on laptimes  Filter: driverid = 1  rows removed 543,555
After:   Index Scan using bx_lt_driver on laptimes        rows 18,951     486 pages
           Index Cond: driverid = 1
```

**Why.** Without an index on `driverid`, PostgreSQL reads all 4,137 pages of the table and throws away 543,555 of 562,507 rows. The index finds the matching entries in a few page reads and fetches only the heap pages that hold them, 8.5× fewer. The query is 5.7× faster. Queries on `raceid` were already fast, because `raceid` leads the primary key. Adding `raceid` as a second column doesn't help the driver query: the medians differ by 5%, which the statistical test can't tell apart from noise (p = 0.41). The composite index still matters, because it serves "driver in one race" from the index alone.

### X2: Hash vs B+-tree

**Hypothesis.** A hash index serves equality as well as a B+-tree, but can't serve a range or an ORDER BY, because hashing destroys key order (lecture 5).

![X2: hash and B+-tree indexes on laptimes.milliseconds.](../results/charts/x2_hash_vs_btree.png)

| Index | Size | Equality (ms) | Range 95.0–96.0 s (ms) | ORDER BY … LIMIT 10 (ms) |
|---|---:|---:|---:|---:|
| none | none | 5.928 (Seq Scan) | 6.279 (Seq Scan) | 8.809 (Seq Scan + Sort) |
| B+-tree | 5.3 MB | 0.007 (Index Scan) | 0.936 (Bitmap Scan) | 0.005 (Index Scan, 4 pages) |
| hash | 16.3 MB | 0.009 (Index Scan) | 6.253 (**Seq Scan**) | 8.818 (**Seq Scan + Sort**) |

**Why.** For equality both indexes turn a full scan into a lookup of about 20 pages, and the 2 µs difference is not significant (p = 0.52). For the range and the ORDER BY, the planner can't use the hash index at all. The saved plan is the same parallel Seq Scan over 4,137 pages as with no index. The B+-tree walks its sorted leaves: it collects the 12,595 laps in the range through a bitmap (0.94 ms), and returns the 10 fastest laps from the first leaf without sorting anything (4 pages). The hash index is also 3.1× larger. PostgreSQL's B+-tree stores repeated keys once (deduplication), and lap times repeat a lot, while the hash index keeps an entry for every row and allocates whole buckets. On this data the hash index has no advantage, and the B+-tree is the better choice.

### X3: Dense B+-tree vs sparse BRIN on telemetry

**Hypothesis.** On a heap written in time order, a sparse index of a few kilobytes finds a time window almost as well as a dense B+-tree thousands of times larger.

![X3: time windows of the 2023 Monaco Grand Prix on the 8.9M-row telemetry table.](../results/charts/x3_telemetry_ranges.png)

| Index on `ts` | Size | 30 s (ms / pages) | 10 min (ms / pages) | Whole race (ms / pages) |
|---|---:|---:|---:|---:|
| PK only | (269 MB PK) | 56.9 / 34,721 | 60.6 / 43,401 | 91.2 / 91,401 |
| B+-tree | 186 MB | **0.150** / 33 | 2.785 / 582 | 13.4 / 7,444 |
| BRIN, 128 pages/range | **40 kB** | 0.489 / 132 | **2.517** / 516 | **11.6** / 4,996 |
| BRIN, 16 pages/range | 208 kB | 0.411 / 65 | 2.566 / 513 | 11.9 / 4,961 |

**Why.** `ts` is the third column of the primary key, so the PK can't narrow the search. For short windows the planner scans the *whole* PK index (34,721 pages), which is still smaller than the heap, and for the whole race it scans the heap.

The B+-tree is dense: one entry for each of the 8.9 million rows, 186 MB. For a 30-second window (2,217 rows) it reads exactly the pages it needs (33) and is the fastest.

BRIN is sparse: one min/max pair per 128-page block range, about 715 entries in 40 kB, **about 4,800× smaller**. It can only say which block ranges *might* match. It returns them as lossy blocks, and every row in them is rechecked: 128 pages and 10,199 rechecked rows for a window that needs 23 pages. That makes it 3× slower than the B+-tree for 30 seconds (p = 0.003). Smaller ranges (16 pages) cut the waste to 32 blocks and 887 rows, for an index of 208 kB.

As the window grows, the waste shrinks relative to the result. For the whole race BRIN is **faster** than the B+-tree (11.6 vs 13.4 ms, p = 0.003). It reads 4,996 heap pages in order, while the B+-tree must also walk thousands of leaf pages. For an append-only time series, BRIN gives B+-tree performance at almost no storage or maintenance cost.

### X4: Physical order (shuffled telemetry)

**Hypothesis.** Lecture 4 says a sparse index requires a file sorted by its key. Shuffle the rows, and BRIN should become useless.

![X4: the same queries on a copy of the telemetry in random physical order.](../results/charts/x4_physical_order.png)

Shuffling (`ORDER BY random()` with a fixed seed) drops the `pg_stats` correlation of `ts` from **1.0000 to 0.0060**. Every block range now spans almost the whole season.

| Index on shuffled `ts` | 30 s (ms / pages) | 10 min (ms / pages) | Whole race (ms / pages) |
|---|---:|---:|---:|
| none (Seq Scan) | 95.2 / 91,456 | 89.3 / 91,456 | 100.2 / 91,456 |
| BRIN, planner's choice | 83.9 / 91,456 (Seq Scan) | 86.6 (Seq Scan) | 92.0 (Seq Scan) |
| BRIN, **forced** | 134.4 / all 91,456 lossy | 133.0 | 138.1 |
| B+-tree | 0.391 / 2,226 | 20.2 / 35,371 | 86.0 / 92,266 |

**Why.** With correlation near 0, the planner correctly ignores BRIN and scans the table. (In some runs it does pick BRIN for the 30-second window, and then pays the forced cost.) Forcing BRIN shows the reason: all 91,456 heap blocks come back lossy, and about 8.8 million rows are rechecked. That is **40% slower than a plain sequential scan**, because the bitmap adds work without excluding a single page.

The dense B+-tree still finds the right rows, but physical order hurts it too. The 30-second window's 2,217 rows now lie on 2,226 different pages, one page per row, instead of 33. The 10-minute window reads 35,371 pages instead of 582, and runs 7× slower. This is the clustered vs unclustered index cost from lecture: an index can only save I/O if matching rows are stored together.

### X5: Sort avoidance and index-only scan

**Query.** For every lap of Hamilton's career: the change from the previous lap (`lag`) and a 5-lap rolling average, using `WINDOW w AS (PARTITION BY raceid ORDER BY lap)` and `WHERE driverid = 1`.

![X5: the same window query under four index configurations.](../results/charts/x5_window_query.png)

| Configuration | Median (ms) | Pages | Plan | Sort? |
|---|---:|---:|---|---|
| **forced** Seq Scan + Sort | 12.3 | 4,209 | WindowAgg → Gather Merge → Sort → Seq Scan | yes |
| PK only | 9.9 | 2,628 | WindowAgg → Index Scan (PK) | no |
| + B+-tree `(driverid, raceid, lap)` | 7.5 | 545 | WindowAgg → Index Scan | no |
| + B+-tree `(driverid, raceid, lap, milliseconds)` | 7.4 | **76** | WindowAgg → **Index Only Scan**, 0 heap fetches | no |

```
Forced:  WindowAgg -> Gather Merge -> Sort (raceid, lap) -> Seq Scan    4,209 pages
Best:    WindowAgg -> Index Only Scan using bx_lt_drlm (driverid = 1)     76 pages
```

**Why.** A window function needs its input sorted by the partition and order keys. Sort is a **blocking** operator (lecture 7): it must read and sort all of its input before it can emit the first row. An index whose key order matches `(raceid, lap)` produces rows already sorted, so the optimizer drops the Sort and the plan pipelines.

With `driverid` leading the index, the scan also reads only Hamilton's entries: 545 pages instead of 2,628. Adding `milliseconds` makes the index **covering**. Every column the query uses is in the index, and after `VACUUM` the visibility map lets the executor skip the heap entirely: 76 pages, 0 heap fetches. Time barely changes between the last two configurations (p = 0.52), because the data is already in memory. The 7× drop in pages is what would matter on a cold cache or a busier server.

### Index sizes and build cost

![Size of every index the experiments build.](../results/charts/index_sizes.png)

Every index builds in about a second or less: the lap-time indexes in 0.06–0.2 s, the telemetry B+-tree in 0.68 s and BRIN in 0.47 s. Size is where they differ: from 40 kB (BRIN) to 186 MB (B+-tree on `ts`) for the same column.

## 9. Performance evaluation

**Summary of the improvements.**

| Query | Before | After | Gain |
|---|---|---|---|
| A driver's career laps (X1) | 5.71 ms, 4,137 pages | 1.00 ms, 486 pages | 5.7× time, 8.5× pages |
| Exact lap time (X2) | 5.93 ms | 0.007 ms | ~800× |
| Fastest 10 laps ever (X2) | 8.81 ms | 0.005 ms | ~1,700× |
| 30 s of telemetry (X3) | 56.9 ms, 34,721 pages | 0.150 ms, 33 pages | 380× |
| Whole race of telemetry (X3) | 91.2 ms | 11.6 ms with a 40 kB index | 7.9× |
| Career window query (X5) | 12.3 ms, 4,209 pages, Sort | 7.4 ms, 76 pages, no Sort | 1.7× time, 55× pages |

**Statistical check.** Large differences are obvious, but five comparisons were close. Each got an exact Mann–Whitney test on 7 runs against 7, with Holm's correction for multiple tests. Two are significant: B+-tree vs BRIN at 30 seconds, and at the whole race (both p = 0.003, in opposite directions). Three are not: hash vs B+-tree for equality, one vs two columns in X1, and three vs four columns in X5. For those, time is no reason to choose either index. Size and pages read still are.

The same analysis applies two tests to the race data:

- **Starting vs finishing place.** The median per-race Spearman correlation between grid and finishing place is 0.79 (Wilcoxon, 204 races, p < 0.001).
- **Pit-lane time.** The ten 2023 teams differ in pit-lane time (Friedman, 20 races, χ² = 42.4, p < 0.001, Kendall's W = 0.24).

See `docs/statistical-analysis.md`.

**Limits.**

- All times come from one machine with warm caches. Pages touched should carry over to other machines better than milliseconds do.
- Two plans flip between runs (X4 BRIN at 30 s, X5 PK only), so the report never says "the planner always refuses BRIN".
- The telemetry is generated: its size and order are realistic, its values are not.
- Bias and ethics are covered in `docs/ethics.md`. Lap times exist only from 1996, so only 140 of 858 drivers appear in them. Points systems changed across eras, and real drivers' names appear in the data.

## 10. Lessons learned

1. **Column order decides what a B+-tree can serve.** The 269 MB primary key on telemetry was useless for a `ts` range, because `ts` is its third column. The 562k-row lap table's PK couldn't find one driver's laps.
2. **Physical order matters to every index, not only BRIN.** Shuffling the table destroyed BRIN, and it also made the B+-tree read up to 60× more pages. Re-running the telemetry generator for a single race appends its rows to the end of the heap and silently breaks the order, so benchmarks always start from a fresh load.
3. **Small and sparse can beat big and dense.** For large ranges on time-ordered data, a 40 kB BRIN outperformed a 186 MB B+-tree.
4. **The hash index earned nothing here.** It was as fast for equality, 3× bigger, and blind to ranges and ordering.
5. **The optimizer was right almost every time.** The only bad plans in the project came from forcing it. Reading `EXPLAIN (ANALYZE, BUFFERS)` explained every result: pages read are the clearest evidence.
6. **Measure work, not only time.** Sub-millisecond differences are noise until a test says otherwise, and three of five "wins" were not significant.
7. **Real data needs checking before indexing.** Red-flag "pit stops" of 51 minutes and grid 0 meaning pit-lane start would have distorted every analysis. Real telemetry turned out to require a paid login, which forced a reproducible generator.

## 11. Future improvements

- **Write cost and WAL.** Measure insert throughput and WAL bytes per row with no index, a B+-tree, BRIN and both. BRIN's tiny size should show up as cheaper writes (lecture 8).
- **Scalability.** Repeat X3 at 1, 5, 10 and 22 races to chart time and index size against table size.
- **Partitioning.** Range-partition telemetry by session, and compare partition pruning with BRIN.
- **Real telemetry and entity resolution.** With licensed F1 data, map car numbers to Ergast drivers per season. For example, Verstappen is #33 in Ergast but raced as #1 in 2023, so the join must use the season and the three-letter code.
- **Newer seasons.** Add 2024 onward through the Jolpica API, which keeps Ergast's IDs.
- **Cold-cache runs**, and `CLUSTER` on the shuffled table to show the B+-tree recovering.
- **Normalization refactor.** Drop the derived text columns, or turn them into generated columns.

## 12. Reproducing the results

```bash
uv sync && make load telemetry   # Ergast dump + project SQL + 8.9M telemetry rows
make bench charts                # X1–X5 → results/ (about 35 s)
make analysis                    # data checks and statistical tests
make demo                        # web app on http://localhost:8000
```

The repository holds the SQL, all source code, the scripts that download the data, saved plans, raw runs, charts, this report and the contribution statement (`CONTRIBUTIONS.md`).
