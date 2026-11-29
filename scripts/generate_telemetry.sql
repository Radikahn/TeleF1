-- Generate telemetry for every race of a season, in calendar order, so the table's physical
-- order follows time
-- Each CALL commits on its own (psql autocommit).
\if :{?season}
\else
  \set season 2023
\endif

\timing on
SELECT format('CALL sp_generate_telemetry(%s)', raceid)
  FROM races
 WHERE year = :season
 ORDER BY date
\gexec
\timing off

VACUUM (ANALYZE) telemetry_sample;

\pset footer off
SELECT count(*)                                            AS samples,
       count(DISTINCT session_id)                          AS races,
       pg_size_pretty(pg_relation_size('telemetry_sample')) AS heap,
       pg_size_pretty(pg_indexes_size('telemetry_sample'))  AS indexes
  FROM telemetry_sample;

SELECT round(correlation::numeric, 4) AS ts_physical_correlation
  FROM pg_stats WHERE tablename = 'telemetry_sample' AND attname = 'ts';
