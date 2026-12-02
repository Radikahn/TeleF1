-- X2: a hash index answers equality, but not ranges.
-- The index is created in a transaction and rolled back, so nothing is left behind.
BEGIN;

CREATE INDEX demo_hash ON laptimes USING hash (milliseconds);

-- Equality: uses the hash index
EXPLAIN ANALYZE SELECT * FROM laptimes WHERE milliseconds = 95000;

-- Range: can't use it, so the whole table is scanned
EXPLAIN ANALYZE SELECT * FROM laptimes WHERE milliseconds BETWEEN 95000 AND 95999;

ROLLBACK;
