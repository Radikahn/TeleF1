-- Fails (non-zero exit under ON_ERROR_STOP) if the Ergast tables don't hold the expected rows.
\pset footer off
CREATE TEMP TABLE expected(tbl text PRIMARY KEY, n bigint);
INSERT INTO expected VALUES
  ('laptimes', 562507), ('driverstandings', 34344), ('results', 26280),
  ('constructorstandings', 13151), ('constructorresults', 12385), ('pitstops', 10546),
  ('qualifying', 10015), ('races', 1101), ('drivers', 858), ('sprintresults', 240),
  ('constructors', 211), ('status', 139), ('circuits', 77), ('seasons', 74);

CREATE TEMP TABLE actual AS
SELECT tbl, (xpath('/row/c/text()',
        query_to_xml(format('SELECT count(*) AS c FROM public.%I', tbl), false, true, '')))[1]::text::bigint AS n
FROM expected;

SELECT e.tbl AS "table", e.n AS expected, a.n AS actual,
       CASE WHEN e.n = a.n THEN 'ok' ELSE 'MISMATCH' END AS status
FROM expected e JOIN actual a USING (tbl)
ORDER BY e.n DESC;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM expected e JOIN actual a USING (tbl) WHERE e.n <> a.n) THEN
    RAISE EXCEPTION 'Ergast row counts do not match the expected values';
  END IF;
END $$;
