"""Data-quality checks. Each one counts the rows with a known problem, and says what we do about it.

The source is pinned (scripts/download_ergast.sh), so every count should be the same on every machine.
A count that differs from `expected` means the data changed, and the run fails.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Check:
    name: str
    sql: str            # returns one number: the rows affected
    expected: int
    meaning: str
    handling: str


def copy_disagrees(table: str, text: str) -> str:
    """Rows where a time stored as text ('1:17.212') differs from its milliseconds column."""
    part = "coalesce(a[array_length(a, 1) - {}], 0)"
    total = " + ".join(f"{scale} * {part.format(i)}" for i, scale in enumerate((1, 1000, 60000, 3600000)))
    return (f"SELECT count(*) FROM (SELECT milliseconds, regexp_split_to_array({text}, '[:.]')::int[] AS a "
            f"FROM {table}) t WHERE milliseconds <> {total}")


CHECKS = [
    Check("Lap times whose text and milliseconds disagree", copy_disagrees("laptimes", "time"), 0,
          "The table stores every lap time twice.",
          "None needed. Only milliseconds is used."),
    Check("Pit stops whose text and milliseconds disagree", copy_disagrees("pitstops", "duration"), 0,
          "The table stores every duration twice.",
          "None needed. Only milliseconds is used."),
    Check("Finishing positions missing from one copy",
          "SELECT count(*) FROM results WHERE position IS NULL AND positiontext ~ '^\\d+$'", 2,
          "Button and Sato, 2005 Australian Grand Prix. positiontext has a place and position is empty.",
          "Repaired in v_clean_results."),
    Check("Grid position recorded as 0", "SELECT count(*) FROM results WHERE grid = 0", 1627,
          "Zero means a pit-lane start or no start. Read as a number, it would rank ahead of pole.",
          "NULL in v_clean_results."),
    Check("Pit stops of 5 minutes or more", "SELECT count(*) FROM pitstops WHERE milliseconds >= 300000", 428,
          "Cars waiting in the pit lane during a red flag. The longest is 51 minutes.",
          "Left out of v_clean_pitstops."),
    Check("Laps of 10 minutes or more", "SELECT count(*) FROM laptimes WHERE milliseconds >= 600000", 576,
          "Laps interrupted by a red flag.",
          "Kept. Pace uses medians."),
    Check("Race times that differ from the sum of the laps by over 1 s",
          "SELECT count(*) FROM (SELECT 1 FROM results x JOIN laptimes l USING (raceid, driverid) "
          "WHERE x.milliseconds IS NOT NULL GROUP BY x.resultid, x.milliseconds "
          "HAVING abs(x.milliseconds - sum(l.milliseconds)) > 1000) t", 162,
          "101 of them differ by a multiple of 5 seconds, which fits time penalties. "
          "Most of the rest are in races that were stopped. fn_gap_to_leader leaves penalties out.",
          "Kept."),
    Check("Drivers whose lap rows don't match their lap count",
          "SELECT count(*) FROM (SELECT 1 FROM results x JOIN laptimes l USING (raceid, driverid) "
          "GROUP BY x.resultid, x.laps HAVING x.laps <> count(*)) t", 89,
          "Out of 10,576 driver and race pairs with lap times.",
          "Kept. No laps are invented."),
    Check("Drivers with two results in one race",
          "SELECT count(*) FROM (SELECT 1 FROM results GROUP BY raceid, driverid HAVING count(*) > 1) t", 85,
          "Early races let drivers share cars, so (raceid, driverid) is not a key of results.",
          "Kept. resultid is the key."),
    Check("Drivers without a three-letter code", "SELECT count(*) FROM drivers WHERE code IS NULL", 757,
          "Most drivers raced before codes existed.",
          "Not used as a key."),
    Check("2023 laps without telemetry samples",
          "SELECT (SELECT count(*) FROM laptimes JOIN races USING (raceid) WHERE year = 2023) - "
          "(SELECT count(*) FROM (SELECT DISTINCT session_id, driverid, lap FROM telemetry_sample) t)", 0,
          "Samples are generated from each lap, so every lap should have some.",
          "None needed."),
]


def run(conn) -> list[dict]:
    return [{"name": c.name, "found": int(next(iter(conn.execute(c.sql).fetchone().values()))),
             "expected": c.expected, "meaning": c.meaning, "handling": c.handling} for c in CHECKS]
