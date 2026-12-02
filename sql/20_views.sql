-- Reporting views over the Ergast tables. Idempotent (dropped and recreated).

-- One row per race: winner, fastest lap, pit stops, how many cars started and were classified.
-- Ergast records lap times from 1996 and pit stops from 2011; earlier races show NULL there.
DROP VIEW IF EXISTS v_race_summary;
CREATE VIEW v_race_summary AS
SELECT r.raceid,
       r.year,
       r.round,
       r.name                                                    AS race,
       r.date,
       c.name                                                    AS circuit,
       w.driver                                                  AS winner,
       w.constructor                                             AS winning_constructor,
       (SELECT count(*) FROM results x WHERE x.raceid = r.raceid) AS starters,
       (SELECT count(*) FROM results x
         WHERE x.raceid = r.raceid AND x.position IS NOT NULL)   AS classified,
       CASE WHEN r.year >= 2011
            THEN (SELECT count(*) FROM pitstops p WHERE p.raceid = r.raceid)
       END                                                       AS pit_stops,
       fl.driver                                                 AS fastest_lap_driver,
       fl.lap                                                    AS fastest_lap,
       fl.milliseconds                                           AS fastest_lap_ms
  FROM races r
  JOIN circuits c USING (circuitid)
  LEFT JOIN LATERAL (
        SELECT d.forename || ' ' || d.surname AS driver, k.name AS constructor
          FROM results x
          JOIN drivers d USING (driverid)
          JOIN constructors k USING (constructorid)
         WHERE x.raceid = r.raceid AND x.position = 1
         LIMIT 1) w ON true
  LEFT JOIN LATERAL (
        SELECT d.forename || ' ' || d.surname AS driver, l.lap, l.milliseconds
          FROM laptimes l
          JOIN drivers d USING (driverid)
         WHERE l.raceid = r.raceid
         ORDER BY l.milliseconds, l.driverid
         LIMIT 1) fl ON true;

-- One row per driver: career span and headline statistics from race results.
DROP VIEW IF EXISTS v_driver_career;
CREATE VIEW v_driver_career AS
SELECT d.driverid,
       d.code,
       d.forename || ' ' || d.surname                      AS driver,
       d.nationality,
       min(r.year)                                         AS first_season,
       max(r.year)                                         AS last_season,
       count(*)                                            AS races,
       count(*) FILTER (WHERE x.position = 1)              AS wins,
       count(*) FILTER (WHERE x.position <= 3)             AS podiums,
       count(*) FILTER (WHERE x.grid = 1)                  AS poles,
       count(*) FILTER (WHERE x.rank = 1)                  AS fastest_laps,
       sum(x.points)                                       AS points
  FROM drivers d
  JOIN results x USING (driverid)
  JOIN races r USING (raceid)
 GROUP BY d.driverid, d.code, d.forename, d.surname, d.nationality;

-- Cleaned copies of two Ergast tables, for analysis. The tables themselves stay as published.
-- docs/data-preparation.md explains each rule.

-- Pit stops without red flags. When a race is stopped, the cars wait in the pit lane and Ergast records
-- the whole wait as a pit stop. No stop lasts between 162 s and 387 s, so a 5-minute limit splits the two.
DROP VIEW IF EXISTS v_clean_pitstops;
CREATE VIEW v_clean_pitstops AS
SELECT raceid, driverid, stop, lap, milliseconds
  FROM pitstops
 WHERE milliseconds < 300000;

-- Results with two repairs:
--   position  filled from positiontext where only the text copy has it (2 rows)
--   grid      NULL instead of 0, which means a pit-lane start or no start, not a place ahead of pole
DROP VIEW IF EXISTS v_clean_results;
CREATE VIEW v_clean_results AS
SELECT resultid, raceid, driverid, constructorid,
       nullif(grid, 0)                                                        AS grid,
       coalesce(position, CASE WHEN positiontext ~ '^\d+$' THEN positiontext::integer END) AS position,
       laps, points, milliseconds, statusid
  FROM results;
