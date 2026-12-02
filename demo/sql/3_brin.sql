-- X3: ten minutes out of 8.9M telemetry rows, before and after a sparse (BRIN) index on ts.
-- The index is created in a transaction and rolled back, so nothing is left behind.
BEGIN;

-- Before: no index starts with ts
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*), avg(speed) FROM telemetry_sample
 WHERE ts >= '2023-05-28 13:30+00' AND ts < '2023-05-28 13:40+00';

CREATE INDEX demo_brin ON telemetry_sample USING brin (ts);

-- After: reads only the page ranges that can hold those ten minutes
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*), avg(speed) FROM telemetry_sample
 WHERE ts >= '2023-05-28 13:30+00' AND ts < '2023-05-28 13:40+00';

-- Small, because it stores one entry per 128 pages instead of one per row
SELECT pg_size_pretty(pg_relation_size('demo_brin')) AS brin_size,
       pg_size_pretty(pg_relation_size('telemetry_sample')) AS table_size;

ROLLBACK;
