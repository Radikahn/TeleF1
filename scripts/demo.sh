#!/usr/bin/env bash
# Start everything the live demo needs: the database, the frontend build and the backend, which serves both.
# Opens the browser when the app answers. Ctrl+C stops the app; `make down` stops the database.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

URL="http://localhost:8000"

if (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null; then
  echo "Port 8000 is in use, probably by another copy of the app. Stop that one first." >&2
  exit 1
fi

docker compose up -d --wait

# never rebuilds the data by itself: `make load` drops the database
if [[ "$(psql_db -tAc 'SELECT count(*) FROM (SELECT 1 FROM telemetry_sample LIMIT 1) t' 2>/dev/null </dev/null)" != 1 ]]; then
  echo "The database has no telemetry. Run 'make load telemetry' (about 2 minutes), then 'make demo' again." >&2
  exit 1
fi
psql_db -c "VACUUM laptimes" </dev/null      # keeps the index-only scan in X5 off the table

(
  for _ in $(seq 1 120); do
    if curl -sf "$URL/api/schema" >/dev/null; then
      echo "==> ready: $URL"
      if command -v open >/dev/null; then open "$URL"; elif command -v xdg-open >/dev/null; then xdg-open "$URL"; fi
      exit 0
    fi
    sleep 1
  done
) &
trap 'kill $! 2>/dev/null || true' EXIT

make app
