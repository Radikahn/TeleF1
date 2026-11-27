#!/usr/bin/env bash
# (Re)create the f1 database from the Ergast dump, add its foreign keys, then apply this
# project's SQL files (sql/NN_*.sql, in order). Idempotent: drops and rebuilds the database.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

DUMP="data/raw/ergast/f1db_dump.sql.bz2"
CONSTRAINTS="data/raw/ergast/f1db_constraints.sql"
[[ -f "$DUMP" ]] || { echo "missing $DUMP; run 'make download' first" >&2; exit 1; }

wait_for_db

echo "==> recreating database f1"
psql_admin -c "DROP DATABASE IF EXISTS f1 WITH (FORCE);"
psql_admin -c "CREATE DATABASE f1;"

echo "==> loading Ergast dump"
# The dump assigns ownership to a role named 'scott' that doesn't exist here; drop those lines.
bzcat "$DUMP" | grep -v 'OWNER TO scott' | psql_db >/dev/null

echo "==> adding Ergast foreign keys"
psql_db <"$CONSTRAINTS" >/dev/null

shopt -s nullglob
for f in sql/[0-9][0-9]_*.sql; do
  echo "==> applying $f"
  psql_db <"$f" >/dev/null
done

echo "==> ANALYZE"
psql_db -c "ANALYZE;"

echo "==> verifying row counts"
psql_db <scripts/verify_ergast.sql
