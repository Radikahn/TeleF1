-- Three ordinary (non-superuser) database users, and the small table the two stewards both write to
-- in the concurrency demo (demo/concurrency.py). Idempotent: safe to re-run.
--
-- Steward privileges belong to the group role f1_steward; the two login roles only inherit them.
-- f1_app is the web app's login (app/db.py): it can read the race data and nothing else.
-- The passwords are for this local demo database only.

DO $$
DECLARE
    r text;
BEGIN
    -- roles belong to the whole server, so they survive `make load` dropping the f1 database
    FOREACH r IN ARRAY ARRAY['f1_steward', 'alice', 'bob', 'f1_app'] LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('CREATE ROLE %I', r);
        END IF;
    END LOOP;
END
$$;

ALTER ROLE f1_steward NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER ROLE alice      LOGIN   NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD 'alice';
ALTER ROLE bob        LOGIN   NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD 'bob';
ALTER ROLE f1_app     LOGIN   NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD 'f1_app';
GRANT f1_steward TO alice, bob;

-- Penalty points per driver. The values are invented for the demo; they are not F1 records.
-- Kept in its own schema, apart from the race data.
CREATE SCHEMA IF NOT EXISTS demo;
CREATE TABLE IF NOT EXISTS demo.penalty_points (
    driverid integer  PRIMARY KEY REFERENCES public.drivers (driverid),
    points   smallint NOT NULL CHECK (points BETWEEN 0 AND 12)
);
INSERT INTO demo.penalty_points (driverid, points)
SELECT driverid, 3 FROM public.drivers WHERE driverref IN ('max_verstappen', 'perez')
ON CONFLICT (driverid) DO NOTHING;

-- Race data is read-only for stewards; penalty points can be read and updated.
GRANT USAGE ON SCHEMA public, demo TO f1_steward;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO f1_steward;
GRANT SELECT, UPDATE ON demo.penalty_points TO f1_steward;

-- Lets stewards see each other's sessions in pg_stat_activity, so the demo can show both users
-- running at once without connecting as the superuser.
GRANT pg_read_all_stats TO f1_steward;

-- The web app: read-only access to the race data.
GRANT USAGE ON SCHEMA public TO f1_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO f1_app;
