"""The race explorer's SQL. Each query is one card on the page."""

# name -> (SQL, the integer parameters it needs)
QUERIES: dict[str, tuple[str, tuple[str, ...]]] = {
    "seasons": ("""
SELECT r.year, count(*) AS races, bool_or(s.session_id IS NOT NULL) AS has_telemetry
  FROM races r
  LEFT JOIN session s USING (raceid)
 WHERE EXISTS (SELECT FROM laptimes l WHERE l.raceid = r.raceid)
 GROUP BY r.year
 ORDER BY r.year DESC""", ()),

    "races": ("""
SELECT *
  FROM v_race_summary v
 WHERE v.year = %(year)s
   AND EXISTS (SELECT FROM laptimes l WHERE l.raceid = v.raceid)
 ORDER BY v.round""", ("year",)),

    "results": ("""
SELECT x.positionorder AS place, x.position, d.driverid,
       d.forename || ' ' || d.surname AS driver, k.name AS constructor,
       x.grid, x.laps, x.points, s.status
  FROM results x
  JOIN drivers d USING (driverid)
  JOIN constructors k USING (constructorid)
  JOIN status s USING (statusid)
 WHERE x.raceid = %(raceid)s
 ORDER BY x.positionorder""", ("raceid",)),

    "laps": ("""
SELECT l.driverid, l.lap, l.milliseconds AS ms, l.position,
       EXISTS (SELECT FROM pitstops p
                WHERE (p.raceid, p.driverid, p.lap) = (l.raceid, l.driverid, l.lap)) AS pitted
  FROM laptimes l
 WHERE l.raceid = %(raceid)s
   AND l.driverid IN (%(a)s, %(b)s)
 ORDER BY l.driverid, l.lap""", ("raceid", "a", "b")),

    "stints": ("""
SELECT d.driverid, d.surname AS driver, s.*
  FROM drivers d
 CROSS JOIN LATERAL fn_stint_pace(%(raceid)s, d.driverid) s
 WHERE d.driverid IN (%(a)s, %(b)s)
 ORDER BY d.driverid, s.stint""", ("raceid", "a", "b")),

    "gaps": ("""
SELECT g.pos, g.driverid, d.surname AS driver, g.gap_ms, g.interval_ms
  FROM fn_gap_to_leader(%(raceid)s, %(lap)s) g
  JOIN drivers d USING (driverid)
 ORDER BY g.pos""", ("raceid", "lap")),

    "speed": ("""
SELECT t.driverid,
       round(extract(epoch FROM t.ts - min(t.ts) OVER (PARTITION BY t.driverid)), 2) AS seconds,
       t.speed, t.gear, t.throttle, t.brake
  FROM session s
  JOIN telemetry_sample t USING (session_id)
 WHERE s.raceid = %(raceid)s
   AND t.driverid IN (%(a)s, %(b)s)
   AND t.lap = %(lap)s
 ORDER BY t.driverid, t.ts""", ("raceid", "a", "b", "lap")),
}
