-- X1: one driver's laps, before and after a B+ tree on driverid.
-- The index is created in a transaction and rolled back, so nothing is left behind.
BEGIN;

-- Before: the primary key starts with raceid, so it doesn't help
EXPLAIN (ANALYZE, BUFFERS)
SELECT raceid, lap, milliseconds FROM laptimes WHERE driverid = 1;

CREATE INDEX demo_btree ON laptimes (driverid);

-- After
EXPLAIN (ANALYZE, BUFFERS)
SELECT raceid, lap, milliseconds FROM laptimes WHERE driverid = 1;

ROLLBACK;
