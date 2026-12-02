-- Alice is an ordinary user: she can read the race data but not change it.
\connect - alice

SELECT current_user, rolsuper FROM pg_roles WHERE rolname = current_user;

SELECT count(*) FROM laptimes WHERE raceid = 1100;

-- The next statement is meant to fail
\set ON_ERROR_STOP off
BEGIN;
DELETE FROM laptimes WHERE raceid = 1100;
ROLLBACK;
