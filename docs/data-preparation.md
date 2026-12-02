# Data preparation

## Steps

1. **Download.** `scripts/download_ergast.sh` fetches the Ergast dump at a pinned commit and checks its SHA-256 checksum.
2. **Load.** `scripts/load_ergast.sh` rebuilds the database, adds keys and constraints, and checks the row count of all 14 tables. A wrong count stops the load.
3. **Generate telemetry.** `sp_generate_telemetry` builds one sample every 270 ms from each real 2023 lap time. It gives the same output on every computer.
4. **Check.** `make analysis` runs the 11 checks below and fails if any count changes.
5. **Clean.** Two views hold the repairs.

The Ergast tables are never edited. Every repair is in a view, so the original value is always there to compare with.

## What the checks found

| Problem | Rows | What was done |
|---|---|---|
| A pit stop of 5 minutes or more | 428 of 10,546 | Left out of `v_clean_pitstops` |
| Grid position recorded as 0 | 1,627 of 26,280 | NULL in `v_clean_results` |
| Finishing position missing, but present in the text copy | 2 | Filled in `v_clean_results` |
| Lap of 10 minutes or more | 576 of 562,507 | Kept |
| Race time differs from the sum of the laps by more than 1 second | 162 | Kept |
| Number of lap rows differs from the lap count in the result | 89 of 10,576 | Kept |
| Driver with two results in one race | 85 | Kept |
| Driver without a three-letter code | 757 of 858 | Kept |
| Lap time stored as text differs from its milliseconds | 0 | Nothing to do |
| Pit stop stored as text differs from its milliseconds | 0 | Nothing to do |
| 2023 lap without telemetry | 0 | Nothing to do |

The full table, with the reason for each row, is in [results/tables/data_quality.md](../results/tables/data_quality.md).

## Why these rules

**Pit stops under 5 minutes.** When a race is stopped, the cars wait in the pit lane and Ergast records the wait as a pit stop. The longest is 51 minutes. The longest stop under the limit is 162 seconds and the shortest above it is 387 seconds, so any limit between those two gives the same result. Slow stops of one to three minutes stay in, because they are real.

**Grid 0 becomes NULL.** Zero means the driver started from the pit lane or didn't start. As a number it would rank ahead of pole position, which is 1.

**Two repaired positions.** Button and Sato at the 2005 Australian Grand Prix have a place in `positiontext` and none in `position`.

**Long laps stay.** They are real laps, interrupted by a red flag. Deleting them would break the running order, which adds up lap times. Pace is summarized with medians, which a few long laps barely move.

**Missing laps stay missing.** Filling them in would mean inventing lap times.
